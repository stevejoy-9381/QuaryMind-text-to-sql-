"""SQL security validator and rewriter using sqlglot PostgreSQL dialect AST.

Ensures that no unsafe, destructive, overly complex, or unauthorized SQL queries
ever reach the underlying Charminar Mart PostgreSQL database.
"""

from dataclasses import dataclass, field
import re
from typing import Any, Optional, Set, Union

import sqlglot
from sqlglot import exp

# Functions explicitly forbidden to prevent timing attacks, filesystem access, and RCE
DENY_FUNCTIONS: set[str] = {
    "pg_sleep",
    "pg_read_file",
    "pg_ls_dir",
    "lo_import",
    "lo_export",
    "dblink",
    "copy",
    "set_config",
    "current_setting",
}

# Regex to detect SQL comments
COMMENT_REGEX = re.compile(r"(/\*[\s\S]*?\*/|--[^\r\n]*)")

# Disallowed DDL and DML node types
DISALLOWED_NODE_TYPES = tuple(
    getattr(exp, name)
    for name in (
        "Insert",
        "Update",
        "Delete",
        "Drop",
        "Create",
        "Alter",
        "TruncateTable",
        "Merge",
        "Command",
        "Set",
        "Transaction",
        "Commit",
        "Rollback",
        "Into",
    )
    if hasattr(exp, name)
)


@dataclass
class ValidationResult:
    """Result of SQL security validation and optional limit rewriting.
    
    Attributes:
        ok: True if query satisfies all security constraints, False otherwise.
        reasons: List of human-readable rejection reasons if invalid.
        rewritten_sql: Normalized, limit-capped PostgreSQL query if valid, else None.
    """
    ok: bool
    reasons: list[str] = field(default_factory=list)
    rewritten_sql: Optional[str] = None

    def __bool__(self) -> bool:
        return self.ok


def _check_comments_for_semicolons(raw_sql: str) -> list[str]:
    """Flag any SQL comment blocks or line comments that contain semicolons."""
    reasons: list[str] = []
    comments = COMMENT_REGEX.findall(raw_sql)
    for c in comments:
        if ";" in c:
            reasons.append("Comments containing semicolons are forbidden")
            break
    return reasons


def _compute_subquery_depth(node: exp.Expression, current_depth: int = 0) -> int:
    """Calculate maximum nesting depth of subqueries within the AST."""
    max_d = current_depth
    for child in node.iter_expressions():
        if isinstance(child, (exp.Select, exp.Union)):
            # Child query introduces new nesting level
            max_d = max(max_d, _compute_subquery_depth(child, current_depth + 1))
        else:
            max_d = max(max_d, _compute_subquery_depth(child, current_depth))
    return max_d


def validate(
    sql: str,
    allowed_tables: Optional[Union[set[str], list[str]]] = None,
    allowed_columns: Optional[Union[dict[str, Any], set[str], list[str]]] = None,
) -> ValidationResult:
    """Validate and rewrite a PostgreSQL query against security rules and schema whitelists.
    
    Args:
        sql: Raw SQL query string to inspect.
        allowed_tables: Optional whitelist of permitted database table names.
        allowed_columns: Optional whitelist of permitted columns (dict of table->cols or set).

    Returns:
        ValidationResult indicating whether query is safe and containing rewritten SQL.
    """
    reasons: list[str] = []

    if not sql or not sql.strip():
        return ValidationResult(ok=False, reasons=["SQL query cannot be empty"])

    # 1. Check for comments containing semicolons
    comment_violations = _check_comments_for_semicolons(sql)
    if comment_violations:
        reasons.extend(comment_violations)

    # 2. Parse statements using sqlglot (PostgreSQL dialect)
    try:
        statements = sqlglot.parse(sql, read="postgres")
    except Exception as exc:
        return ValidationResult(ok=False, reasons=[f"SQL syntax error: {str(exc)}"])

    # Filter out empty or None statements
    statements = [stmt for stmt in statements if stmt is not None]

    if len(statements) == 0:
        return ValidationResult(ok=False, reasons=["SQL query contains no valid statements"])
    if len(statements) > 1:
        reasons.append(f"Multiple statements are not allowed (found {len(statements)})")
        return ValidationResult(ok=False, reasons=reasons)

    root = statements[0]

    # 3. Check statement type: SELECT or WITH ending in SELECT
    # In sqlglot, a WITH query ending in SELECT parses as an exp.Select with a 'with' arg
    is_select = isinstance(root, (exp.Select, exp.Union))
    if not is_select:
        reasons.append(f"Statement type '{root.key.upper()}' is not allowed; only SELECT queries are permitted")

    # 4. Check for forbidden DDL / DML / INTO nodes anywhere in AST
    for node in root.walk():
        if isinstance(node, DISALLOWED_NODE_TYPES):
            node_name = type(node).__name__.upper().replace("EXP", "")
            reasons.append(f"Disallowed DDL/DML operation detected: {node_name}")
            break

    # 5. Check for SELECT INTO specifically
    if root.find(exp.Into) is not None:
        reasons.append("SELECT INTO statements are forbidden")

    # 6. Check for functions on the deny list
    for func in root.find_all(exp.Func, exp.Anonymous):
        func_name = func.name.lower().strip()
        if func_name in DENY_FUNCTIONS:
            reasons.append(f"Forbidden function call: '{func_name}'")

    # 7. Check join count (maximum 5 joins allowed)
    join_count = len(list(root.find_all(exp.Join)))
    if join_count > 5:
        reasons.append(f"Query contains {join_count} joins, exceeding maximum limit of 5")

    # 8. Check subquery depth (maximum depth of 3 allowed)
    # The top-level query is level 0; nested queries inside FROM, WHERE, CTEs are depth >= 1
    subquery_depth = 0
    for child in root.iter_expressions():
        if isinstance(child, (exp.Select, exp.Union)):
            subquery_depth = max(subquery_depth, _compute_subquery_depth(child, 1))
        else:
            subquery_depth = max(subquery_depth, _compute_subquery_depth(child, 0))

    if subquery_depth > 3:
        reasons.append(f"Subquery depth of {subquery_depth} exceeds maximum limit of 3")

    # 9. Table and Column Whitelisting
    # Collect CTE and subquery names/aliases so projections are not rejected
    cte_names: set[str] = set()
    for cte in root.find_all(exp.CTE):
        cte_alias = cte.alias_or_name.lower().strip('"')
        cte_names.add(cte_alias)

    subquery_aliases: set[str] = set()
    for sub in root.find_all(exp.Subquery, exp.TableAlias):
        if hasattr(sub, "alias") and sub.alias:
            subquery_aliases.add(sub.alias.lower().strip('"'))
        elif hasattr(sub, "alias_or_name"):
            subquery_aliases.add(sub.alias_or_name.lower().strip('"'))

    # Projected column aliases defined anywhere in the query
    projected_aliases: set[str] = {
        a.alias_or_name.lower().strip('"') for a in root.find_all(exp.Alias)
    }

    # Convert allowed_tables to lowercase set if provided
    normalized_allowed_tables: Optional[set[str]] = None
    if allowed_tables is not None:
        normalized_allowed_tables = {t.lower().strip('"') for t in allowed_tables}

    # Inspect all referenced tables
    for table_node in root.find_all(exp.Table):
        tbl_name = table_node.name.lower().strip('"')
        tbl_db = table_node.db.lower().strip('"') if table_node.db else None
        full_tbl = f"{tbl_db}.{tbl_name}" if tbl_db else tbl_name

        # Check for system catalog access (e.g. pg_shadow, pg_class, information_schema)
        if (
            full_tbl.startswith("pg_")
            or full_tbl.startswith("information_schema")
            or (tbl_db and tbl_db in ("pg_catalog", "information_schema"))
        ):
            reasons.append(f"Access to system catalog table '{full_tbl}' is forbidden")
            continue

        if tbl_name in cte_names:
            continue

        if normalized_allowed_tables is not None and tbl_name not in normalized_allowed_tables:
            reasons.append(f"Table '{tbl_name}' is not in the allowed tables list")

    # Inspect columns if allowed_columns is provided
    if allowed_columns is not None:
        if isinstance(allowed_columns, dict):
            # Mapping of table -> allowed columns (supports list of strings or list of column dicts)
            dict_allowed: dict[str, set[str]] = {}
            for t, cols in allowed_columns.items():
                col_set: set[str] = set()
                for c in cols:
                    if isinstance(c, dict) and "name" in c:
                        col_set.add(str(c["name"]).lower().strip('"'))
                    else:
                        col_set.add(str(c).lower().strip('"'))
                dict_allowed[t.lower().strip('"')] = col_set

            # Flattened set for unqualified column lookups
            flat_allowed: set[str] = set()
            for cols in dict_allowed.values():
                flat_allowed.update(cols)

            for col_node in root.find_all(exp.Column):
                col_name = col_node.name.lower().strip('"')
                col_table = col_node.table.lower().strip('"') if col_node.table else None

                if col_name == "*":
                    continue

                # Skip checking if it's an alias defined in subquery, CTE, or projection
                if col_name in projected_aliases or col_table in subquery_aliases or col_table in cte_names:
                    continue

                if col_table and col_table in dict_allowed:
                    if col_name not in dict_allowed[col_table]:
                        reasons.append(f"Column '{col_table}.{col_name}' is not allowed")
                elif col_name not in flat_allowed:
                    reasons.append(f"Column '{col_name}' is not allowed")

        elif isinstance(allowed_columns, (set, list)):
            set_allowed = {c.lower().strip('"') for c in allowed_columns}
            for col_node in root.find_all(exp.Column):
                col_name = col_node.name.lower().strip('"')
                col_table = col_node.table.lower().strip('"') if col_node.table else None
                if col_name == "*":
                    continue
                if col_name in projected_aliases or col_table in subquery_aliases or col_table in cte_names:
                    continue
                if col_name not in set_allowed:
                    reasons.append(f"Column '{col_name}' is not allowed")

    if reasons:
        return ValidationResult(ok=False, reasons=reasons, rewritten_sql=None)

    # 10. Query Rewrite: Add LIMIT 200 if missing, cap any LIMIT > 1000 to 1000
    rewritten = root.copy()

    # Determine if query has a top-level LIMIT
    limit_node = rewritten.args.get("limit")

    if limit_node is None:
        # Add default LIMIT 200
        rewritten = rewritten.limit(200)
    else:
        # Check limit value and cap to 1000 if above
        limit_expr = limit_node.expression
        if isinstance(limit_expr, exp.Literal) and limit_expr.is_int:
            val = int(limit_expr.this)
            if val > 1000:
                limit_node.set("expression", exp.Literal.number(1000))

    rewritten_sql_str = rewritten.sql(dialect="postgres")
    return ValidationResult(ok=True, reasons=[], rewritten_sql=rewritten_sql_str)
