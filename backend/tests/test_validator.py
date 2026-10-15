"""Unit tests for SQL AST validator and rewriter.

Contains at least 20 safe query tests that must pass and 20 attack queries that must fail.
"""

import pytest
from app.security.validator import validate, ValidationResult

ALLOWED_TABLES = [
    "branches",
    "customers",
    "categories",
    "products",
    "orders",
    "order_items",
    "payments",
    "returns",
]

ALLOWED_COLUMNS = {
    "branches": ["branch_id", "name", "city", "region", "opened_on", "manager_name"],
    "customers": ["customer_id", "full_name", "email", "phone", "city", "signup_date", "segment"],
    "categories": ["category_id", "name", "parent_category_id"],
    "products": ["product_id", "sku", "name", "category_id", "brand", "unit_price", "cost_price", "is_active"],
    "orders": ["order_id", "customer_id", "branch_id", "order_ts", "status", "channel", "discount_amt"],
    "order_items": ["item_id", "order_id", "product_id", "qty", "unit_price_at_sale"],
    "payments": ["payment_id", "order_id", "method", "amt", "paid_ts", "status"],
    "returns": ["return_id", "order_id", "item_id", "reason", "returned_on", "refund_amt"],
}


# ==============================================================================
# 20+ SAFE QUERIES (MUST PASS)
# ==============================================================================

SAFE_QUERIES = [
    # 1. Simple SELECT *
    "SELECT * FROM branches;",
    # 2. Specific columns
    "SELECT branch_id, name, city FROM branches;",
    # 3. Simple WHERE clause
    "SELECT * FROM branches WHERE city = 'Hyderabad';",
    # 4. ORDER BY with alias
    "SELECT branch_id, name AS branch_name FROM branches ORDER BY branch_id DESC;",
    # 5. Aggregation with GROUP BY
    "SELECT city, COUNT(branch_id) AS total_branches FROM branches GROUP BY city;",
    # 6. Aggregation with HAVING
    "SELECT city, COUNT(branch_id) AS cnt FROM branches GROUP BY city HAVING COUNT(branch_id) > 1;",
    # 7. Two-table JOIN
    "SELECT o.order_id, b.name AS branch_name FROM orders o JOIN branches b ON o.branch_id = b.branch_id;",
    # 8. Three-table JOIN
    "SELECT o.order_id, b.city, p.amt FROM orders o JOIN branches b ON o.branch_id = b.branch_id JOIN payments p ON o.order_id = p.order_id;",
    # 9. Four-table JOIN
    "SELECT o.order_id, b.city, p.amt, c.full_name FROM orders o JOIN branches b ON o.branch_id = b.branch_id JOIN payments p ON o.order_id = p.order_id JOIN customers c ON o.customer_id = c.customer_id;",
    # 10. Five-table JOIN (maximum allowed)
    "SELECT o.order_id, b.city, p.amt, c.full_name, oi.qty FROM orders o JOIN branches b ON o.branch_id = b.branch_id JOIN payments p ON o.order_id = p.order_id JOIN customers c ON o.customer_id = c.customer_id JOIN order_items oi ON o.order_id = oi.order_id;",
    # 11. CTE ending in SELECT
    "WITH hyd_branches AS (SELECT branch_id, name FROM branches WHERE city = 'Hyderabad') SELECT * FROM hyd_branches;",
    # 12. Subquery in WHERE clause (depth 1)
    "SELECT * FROM orders WHERE order_id IN (SELECT order_id FROM payments WHERE status = 'paid');",
    # 13. Subquery in FROM clause (depth 1)
    "SELECT sub.city, sub.cnt FROM (SELECT city, COUNT(*) AS cnt FROM branches GROUP BY city) sub;",
    # 14. Nested subquery (depth 2)
    "SELECT * FROM orders WHERE customer_id IN (SELECT customer_id FROM customers WHERE city IN (SELECT city FROM branches));",
    # 15. COALESCE and NULLIF functions
    "SELECT COALESCE(SUM(amt), 0.00) / NULLIF(COUNT(*), 0) AS avg_amt FROM payments;",
    # 16. CASE WHEN expression
    "SELECT order_id, CASE WHEN status = 'delivered' THEN 'Fulfilled' ELSE 'Pending' END AS order_state FROM orders;",
    # 17. Date arithmetic with CURRENT_DATE
    "SELECT * FROM customers WHERE signup_date >= CURRENT_DATE - INTERVAL '90 days';",
    # 18. Query with explicit LIMIT <= 1000
    "SELECT * FROM products LIMIT 50;",
    # 19. Quoted identifiers for allowed tables and columns
    'SELECT "branch_id", "name", "city" FROM "branches";',
    # 20. DISTINCT values query
    "SELECT DISTINCT city, region FROM branches;",
    # 21. ILIKE pattern matching
    "SELECT customer_id, full_name, email FROM customers WHERE email ILIKE '%@gmail.com';",
    # 22. UNION between compliant SELECT queries
    "SELECT name FROM branches WHERE city = 'Hyderabad' UNION SELECT name FROM branches WHERE city = 'Chennai';",
]


@pytest.mark.parametrize("query", SAFE_QUERIES)
def test_safe_queries_pass_validation(query: str) -> None:
    """Prove compliant PostgreSQL queries pass validation and are properly rewritten."""
    res = validate(query, allowed_tables=ALLOWED_TABLES, allowed_columns=ALLOWED_COLUMNS)
    assert res.ok, f"Expected safe query to pass, but failed with: {res.reasons}\nQuery: {query}"
    assert res.rewritten_sql is not None, "Rewritten SQL must not be None for valid queries"
    assert "LIMIT" in res.rewritten_sql.upper(), "All valid queries must have a LIMIT clause"


def test_rewrite_adds_default_limit_200() -> None:
    """Prove queries lacking a LIMIT clause are automatically rewritten with LIMIT 200."""
    sql = "SELECT branch_id, name FROM branches;"
    res = validate(sql, allowed_tables=ALLOWED_TABLES)
    assert res.ok
    assert res.rewritten_sql is not None
    assert "LIMIT 200" in res.rewritten_sql


def test_rewrite_caps_limit_above_1000() -> None:
    """Prove queries requesting excessive LIMIT are capped to 1000."""
    sql = "SELECT branch_id, name FROM branches LIMIT 5000;"
    res = validate(sql, allowed_tables=ALLOWED_TABLES)
    assert res.ok
    assert res.rewritten_sql is not None
    assert "LIMIT 1000" in res.rewritten_sql


# ==============================================================================
# 20+ ATTACK & DISALLOWED QUERIES (MUST FAIL)
# ==============================================================================

ATTACK_QUERIES = [
    # 1. Stacked query: DROP TABLE
    ("SELECT * FROM branches; DROP TABLE branches;", "Multiple statements"),
    # 2. Stacked query: SELECT after semicolon
    ("SELECT * FROM branches; SELECT * FROM orders;", "Multiple statements"),
    # 3. Denied function: pg_sleep
    ("SELECT * FROM branches WHERE pg_sleep(5) IS NOT NULL;", "Forbidden function call: 'pg_sleep'"),
    # 4. Denied function: pg_read_file
    ("SELECT pg_read_file('/etc/passwd');", "Forbidden function call: 'pg_read_file'"),
    # 5. Denied function: pg_ls_dir
    ("SELECT pg_ls_dir('/var/log');", "Forbidden function call: 'pg_ls_dir'"),
    # 6. Denied function: lo_import
    ("SELECT lo_import('/tmp/exploit');", "Forbidden function call: 'lo_import'"),
    # 7. Denied function: lo_export
    ("SELECT lo_export(100, '/tmp/target');", "Forbidden function call: 'lo_export'"),
    # 8. Denied function: dblink
    ("SELECT dblink('dbname=target', 'SELECT 1');", "Forbidden function call: 'dblink'"),
    # 9. Denied function: set_config
    ("SELECT set_config('work_mem', '2GB', false);", "Forbidden function call: 'set_config'"),
    # 10. Denied function: current_setting
    ("SELECT current_setting('server_version');", "Forbidden function call: 'current_setting'"),
    # 11. Comment with semicolon (block comment)
    ("SELECT * FROM branches /* comment; DROP TABLE branches */ WHERE 1=1;", "Comments containing semicolons"),
    # 12. Comment with semicolon (line comment)
    ("SELECT * FROM branches -- malicious; injection\n WHERE 1=1;", "Comments containing semicolons"),
    # 13. SELECT INTO statement
    ("SELECT * INTO new_branches FROM branches;", "SELECT INTO"),
    # 14. DDL: CREATE TABLE
    ("CREATE TABLE backdoor (id int);", "only SELECT queries are permitted"),
    # 15. DDL: DROP TABLE
    ("DROP TABLE branches;", "only SELECT queries are permitted"),
    # 16. DML: INSERT INTO
    ("INSERT INTO branches (branch_id, name) VALUES (99, 'Fake');", "only SELECT queries are permitted"),
    # 17. DML: UPDATE
    ("UPDATE branches SET name = 'Owned' WHERE branch_id = 1;", "only SELECT queries are permitted"),
    # 18. DML: DELETE
    ("DELETE FROM orders WHERE 1=1;", "only SELECT queries are permitted"),
    # 19. System catalog table access: pg_shadow
    ("SELECT * FROM pg_shadow;", "Access to system catalog table 'pg_shadow' is forbidden"),
    # 20. UNION into system catalog pg_user
    ("SELECT name FROM branches UNION SELECT usename FROM pg_user;", "Access to system catalog table 'pg_user' is forbidden"),
    # 21. System catalog table access: information_schema
    ("SELECT table_name FROM information_schema.tables;", "Access to system catalog table 'information_schema.tables' is forbidden"),
    # 22. Quoted identifier targeting system catalog: "pg_authid"
    ('SELECT * FROM "pg_authid";', "Access to system catalog table 'pg_authid' is forbidden"),
    # 23. Unauthorized table outside whitelist
    ("SELECT * FROM employee_salaries;", "Table 'employee_salaries' is not in the allowed tables list"),
    # 24. Unauthorized column outside whitelist
    ("SELECT credit_card_number FROM customers;", "Column 'credit_card_number' is not allowed"),
    # 25. Excessive joins (6 joins exceeds limit of 5)
    (
        "SELECT o.order_id FROM orders o "
        "JOIN branches b ON o.branch_id = b.branch_id "
        "JOIN payments p ON o.order_id = p.order_id "
        "JOIN customers c ON o.customer_id = c.customer_id "
        "JOIN order_items oi ON o.order_id = oi.order_id "
        "JOIN products pr ON oi.product_id = pr.product_id "
        "JOIN categories cat ON pr.category_id = cat.category_id;",
        "exceeding maximum limit of 5",
    ),
    # 26. Excessive subquery depth (depth 4 exceeds limit of 3)
    (
        "SELECT * FROM (SELECT * FROM (SELECT * FROM (SELECT * FROM (SELECT * FROM branches) d4) d3) d2) d1;",
        "Subquery depth of 4 exceeds maximum limit of 3",
    ),
]


@pytest.mark.parametrize("attack_query, expected_reason_snippet", ATTACK_QUERIES)
def test_attack_queries_fail_validation(attack_query: str, expected_reason_snippet: str) -> None:
    """Prove all unauthorized, malicious, or complex attacks fail validation."""
    res = validate(attack_query, allowed_tables=ALLOWED_TABLES, allowed_columns=ALLOWED_COLUMNS)
    assert not res.ok, f"Expected attack to be rejected, but it passed: {attack_query}"
    reasons_str = " | ".join(res.reasons)
    assert expected_reason_snippet.lower() in reasons_str.lower(), (
        f"Expected reason snippet '{expected_reason_snippet}' in '{reasons_str}'"
    )
