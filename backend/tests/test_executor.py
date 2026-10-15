"""Tests for the database SQL executor using qm_readonly connection.

Verifies:
- Valid queries return structured ExecutionResult with column metadata.
- Syntax errors map to SYNTAX.
- Missing columns map to UNDEFINED_COLUMN.
- Missing tables map to UNDEFINED_TABLE.
- Deliberately slow safe queries trigger statement_timeout and map to TIMEOUT.
- Bypassed-validator write attempts fail with PERMISSION.
- Truncation flag is set when result set exceeds row limit.
"""

import pytest

from app.db.executor import (
    ExecutionError,
    ExecutionResult,
    execute_sql,
    ERROR_CODE_PERMISSION,
    ERROR_CODE_SYNTAX,
    ERROR_CODE_TIMEOUT,
    ERROR_CODE_UNDEFINED_COLUMN,
    ERROR_CODE_UNDEFINED_TABLE,
)


def test_executor_valid_query() -> None:
    """Prove a valid read query returns ExecutionResult with column metadata, rows, and latency."""
    sql = "SELECT branch_id, name, city FROM branches ORDER BY branch_id ASC LIMIT 5;"
    result = execute_sql(sql)

    assert isinstance(result, ExecutionResult), f"Expected ExecutionResult, got {type(result)}: {result}"
    assert result.row_count == 5
    assert len(result.rows) == 5
    assert result.truncated is False
    assert result.duration_ms >= 0

    col_names = [c["name"] for c in result.columns]
    assert col_names == ["branch_id", "name", "city"]
    assert result.columns[0]["type"] in ("int4", "integer", "oid_23")


def test_executor_syntax_error() -> None:
    """Prove malformed SQL raises syntax error mapped to SYNTAX code."""
    sql = "SELECT FROM WHERE branches;"
    result = execute_sql(sql)

    assert isinstance(result, ExecutionError)
    assert result.code == ERROR_CODE_SYNTAX
    assert result.sqlstate == "42601"
    assert "syntax error" in result.message.lower()


def test_executor_missing_column() -> None:
    """Prove querying non-existent column maps to UNDEFINED_COLUMN."""
    sql = "SELECT non_existent_column_xyz FROM branches;"
    result = execute_sql(sql)

    assert isinstance(result, ExecutionError)
    assert result.code == ERROR_CODE_UNDEFINED_COLUMN
    assert result.sqlstate == "42703"
    assert "does not exist" in result.message.lower()


def test_executor_missing_table() -> None:
    """Prove querying non-existent table maps to UNDEFINED_TABLE."""
    sql = "SELECT * FROM ghost_table_abc;"
    result = execute_sql(sql)

    assert isinstance(result, ExecutionError)
    assert result.code == ERROR_CODE_UNDEFINED_TABLE
    assert result.sqlstate == "42P01"
    assert "does not exist" in result.message.lower()


def test_executor_timeout_deliberately_slow_safe_query() -> None:
    """Prove a deliberately slow safe query triggers statement_timeout and maps to TIMEOUT."""
    # Cross join between orders (40k rows) and orders yields 1.6 billion combinations
    slow_sql = "SELECT count(*) FROM orders o1 CROSS JOIN orders o2;"
    # Statement timeout set to 150ms for swift deterministic timeout testing
    result = execute_sql(slow_sql, statement_timeout_ms=150)

    assert isinstance(result, ExecutionError)
    assert result.code == ERROR_CODE_TIMEOUT
    assert result.sqlstate == "57014"
    assert "statement timeout" in result.message.lower() or "canceling" in result.message.lower()


def test_executor_bypassed_validator_write_fails_with_permission() -> None:
    """Prove write attempts (UPDATE, INSERT, DELETE) fail with PERMISSION error even if validator is bypassed."""
    # Attempt 1: UPDATE
    update_sql = "UPDATE branches SET name = 'BypassedValidator' WHERE branch_id = 1;"
    result_update = execute_sql(update_sql)

    assert isinstance(result_update, ExecutionError), "Write attempt must fail"
    assert result_update.code == ERROR_CODE_PERMISSION, (
        f"Expected PERMISSION error code, but got: {result_update.code} (msg: {result_update.message})"
    )

    # Attempt 2: INSERT
    insert_sql = "INSERT INTO branches (branch_id, name, city) VALUES (9999, 'Hacked', 'Nowhere');"
    result_insert = execute_sql(insert_sql)

    assert isinstance(result_insert, ExecutionError), "Write attempt must fail"
    assert result_insert.code == ERROR_CODE_PERMISSION, (
        f"Expected PERMISSION error code, but got: {result_insert.code} (msg: {result_insert.message})"
    )

    # Attempt 3: DELETE
    delete_sql = "DELETE FROM customers WHERE customer_id = 1;"
    result_delete = execute_sql(delete_sql)

    assert isinstance(result_delete, ExecutionError), "Write attempt must fail"
    assert result_delete.code == ERROR_CODE_PERMISSION, (
        f"Expected PERMISSION error code, but got: {result_delete.code} (msg: {result_delete.message})"
    )

    # Verify data integrity: verify branch 1 name was unchanged
    verify_res = execute_sql("SELECT name FROM branches WHERE branch_id = 1;")
    assert isinstance(verify_res, ExecutionResult)
    assert len(verify_res.rows) == 1
    assert "BypassedValidator" not in verify_res.rows[0][0]


def test_executor_row_truncation_at_1000() -> None:
    """Prove result sets exceeding 1000 rows are capped and have truncated=True."""
    # orders table contains ~40,000 rows
    sql = "SELECT order_id FROM orders ORDER BY order_id ASC;"
    result = execute_sql(sql, max_rows=1000)

    assert isinstance(result, ExecutionResult)
    assert result.row_count == 1000
    assert len(result.rows) == 1000
    assert result.truncated is True
