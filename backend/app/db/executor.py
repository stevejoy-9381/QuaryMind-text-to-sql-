"""Database query executor enforcing read-only transactions, timeouts, and result limits.

All queries execute against the Charminar Mart demo database using the restricted
qm_readonly user with hard timeout limits and guaranteed ROLLBACK.
"""

from dataclasses import dataclass, field
import os
import time
from typing import Any, Optional, Union

import psycopg
from psycopg import errors

# Error code mapping as required by QueryMind specification
ERROR_CODE_UNDEFINED_COLUMN = "UNDEFINED_COLUMN"
ERROR_CODE_UNDEFINED_TABLE = "UNDEFINED_TABLE"
ERROR_CODE_SYNTAX = "SYNTAX"
ERROR_CODE_TIMEOUT = "TIMEOUT"
ERROR_CODE_PERMISSION = "PERMISSION"
ERROR_CODE_OTHER = "OTHER"

# Map common PostgreSQL type OIDs to human-readable names
POSTGRES_TYPE_MAP: dict[int, str] = {
    16: "bool",
    20: "int8",
    21: "int2",
    23: "int4",
    25: "text",
    700: "float4",
    701: "float8",
    1042: "bpchar",
    1043: "varchar",
    1082: "date",
    1083: "time",
    1114: "timestamp",
    1184: "timestamptz",
    1186: "interval",
    1700: "numeric",
    2950: "uuid",
    3802: "jsonb",
}


@dataclass
class ExecutionResult:
    """Successful structured query result.
    
    Attributes:
        columns: List of dictionaries with column name and data type, e.g. [{"name": "id", "type": "int4"}].
        rows: Result dataset rows as lists of values.
        row_count: Number of rows returned (capped at 1000).
        truncated: True if total result set exceeded 1000 rows, False otherwise.
        duration_ms: Query execution duration in milliseconds.
    """
    columns: list[dict[str, str]]
    rows: list[list[Any]]
    row_count: int
    truncated: bool
    duration_ms: float

    def __getitem__(self, item: str) -> Any:
        return getattr(self, item)


@dataclass
class ExecutionError:
    """Structured query execution failure.
    
    Attributes:
        code: Normalized error category (UNDEFINED_COLUMN, UNDEFINED_TABLE, SYNTAX, TIMEOUT, PERMISSION, OTHER).
        message: Descriptive error message from PostgreSQL.
        sqlstate: 5-character SQLSTATE diagnostic code.
    """
    code: str
    message: str
    sqlstate: Optional[str] = None

    def __getitem__(self, item: str) -> Any:
        return getattr(self, item)


def map_error_to_code(exc: psycopg.Error) -> str:
    """Map PostgreSQL diagnostic SQLSTATE and error types to standardized short codes."""
    sqlstate = getattr(exc, "sqlstate", None) or ""

    if sqlstate == "42703":
        return ERROR_CODE_UNDEFINED_COLUMN
    elif sqlstate == "42P01":
        return ERROR_CODE_UNDEFINED_TABLE
    elif sqlstate == "42601":
        return ERROR_CODE_SYNTAX
    elif sqlstate == "57014" or isinstance(exc, errors.QueryCanceled):
        return ERROR_CODE_TIMEOUT
    elif (
        sqlstate in ("42501", "25006", "0A000")
        or isinstance(exc, (errors.InsufficientPrivilege, errors.ReadOnlySqlTransaction))
        or "permission" in str(exc).lower()
        or "read-only" in str(exc).lower()
        or "privilege" in str(exc).lower()
    ):
        return ERROR_CODE_PERMISSION
    else:
        return ERROR_CODE_OTHER


def get_readonly_connection_url(override_url: Optional[str] = None) -> str:
    """Retrieve and normalize database connection URL for the qm_readonly role."""
    url = override_url or os.getenv("DATABASE_URL_DEMO_READONLY", "")
    if not url:
        # Fallback to local default qm_readonly credentials
        url = "postgresql://qm_readonly:qm_readonly_secret@localhost:5433/retail_demo"

    # Normalize SQLAlchemy style dialect prefix if present
    if url.startswith("postgresql+psycopg://"):
        url = "postgresql://" + url[len("postgresql+psycopg://"):]

    return url


def execute_sql(
    sql: str,
    connection_url: Optional[str] = None,
    statement_timeout_ms: int = 5000,
    max_rows: int = 1000,
) -> Union[ExecutionResult, ExecutionError]:
    """Execute SQL query under strict read-only transaction constraints.
    
    Safety guarantees:
    - Sets transaction to READ ONLY mode.
    - Sets statement_timeout to 5000ms (or specified statement_timeout_ms).
    - Fetches at most max_rows (1000) and flags truncation.
    - Guaranteed ROLLBACK on completion or failure. Never commits.
    
    Args:
        sql: Query string to execute.
        connection_url: Connection string override.
        statement_timeout_ms: Per-statement timeout limit in ms (default 5000).
        max_rows: Maximum rows to return (default 1000).

    Returns:
        ExecutionResult on success, or ExecutionError on failure.
    """
    db_url = get_readonly_connection_url(connection_url)

    try:
        conn = psycopg.connect(db_url)
    except psycopg.Error as exc:
        return ExecutionError(
            code=map_error_to_code(exc),
            message=f"Database connection error: {str(exc)}",
            sqlstate=getattr(exc, "sqlstate", None),
        )

    try:
        # Enforce manual transaction management
        conn.autocommit = False

        with conn.cursor() as cur:
            # Enforce read-only transaction and statement timeout
            cur.execute("SET TRANSACTION READ ONLY;")
            cur.execute(f"SET LOCAL statement_timeout = {int(statement_timeout_ms)};")

            t0 = time.perf_counter()
            cur.execute(sql)
            duration_ms = (time.perf_counter() - t0) * 1000.0

            columns: list[dict[str, str]] = []
            rows: list[list[Any]] = []
            truncated = False

            if cur.description:
                for d in cur.description:
                    type_name = POSTGRES_TYPE_MAP.get(d.type_code, f"oid_{d.type_code}")
                    columns.append({"name": d.name, "type": type_name})

                # Fetch up to max_rows + 1 to detect whether dataset was truncated
                fetched = cur.fetchmany(max_rows + 1)
                if len(fetched) > max_rows:
                    rows = [list(r) for r in fetched[:max_rows]]
                    truncated = True
                else:
                    rows = [list(r) for r in fetched]
                    truncated = False

            return ExecutionResult(
                columns=columns,
                rows=rows,
                row_count=len(rows),
                truncated=truncated,
                duration_ms=round(duration_ms, 2),
            )

    except psycopg.Error as exc:
        return ExecutionError(
            code=map_error_to_code(exc),
            message=str(exc).strip(),
            sqlstate=getattr(exc, "sqlstate", None),
        )

    finally:
        # Non-negotiable: Always rollback transaction and close connection
        try:
            conn.rollback()
        except Exception:
            pass
        try:
            conn.close()
        except Exception:
            pass
