"""Tests validating the QueryMind semantic layer (metrics, glossary, and schema alignment)."""

import os
import pytest
from pydantic import ValidationError
import sqlglot
from sqlglot import exp

from app.semantic.loader import (
    load_metrics,
    load_glossary,
    load_semantic_layer,
    ColumnGlossaryModel,
    TableGlossaryModel,
    GlossaryConfig,
)


def get_schema_tables_and_columns() -> dict[str, list[str]]:
    """Parse db/demo/schema.sql using sqlglot to extract all tables and their column names."""
    # WHY: Dynamically parses schema.sql using locked sqlglot to guarantee zero drift between DDL and glossary
    root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    schema_path = os.path.join(root_dir, "db", "demo", "schema.sql")

    with open(schema_path, "r", encoding="utf-8") as f:
        sql = f.read()

    schema_tables: dict[str, list[str]] = {}
    for expression in sqlglot.parse(sql, read="postgres"):
        if isinstance(expression, exp.Create) and expression.kind == "TABLE":
            table_name = expression.this.this.name.lower()
            columns: list[str] = []
            for col_def in expression.this.expressions:
                if isinstance(col_def, exp.ColumnDef):
                    columns.append(col_def.this.name.lower())
            schema_tables[table_name] = columns

    return schema_tables


def test_metrics_definition() -> None:
    """Verify that all 6 required business metrics are defined and validated."""
    metrics_cfg = load_metrics()
    expected_metrics = [
        "revenue",
        "net_revenue",
        "aov",
        "return_rate",
        "cancellation_rate",
        "active_customer",
    ]

    metric_names = [m.name for m in metrics_cfg.metrics]
    assert len(metric_names) == 6, f"Expected exactly 6 metrics, found {len(metric_names)}"
    for expected in expected_metrics:
        assert expected in metric_names, f"Missing required metric: {expected}"
        metric = metrics_cfg.get_metric(expected)
        assert metric is not None
        assert len(metric.description) > 0
        assert len(metric.sql_expression) > 0
        assert len(metric.synonyms) > 0


def test_schema_alignment_every_column_has_glossary_entry() -> None:
    """Prove that EVERY column of EVERY table in schema.sql has a complete glossary entry."""
    schema_tables = get_schema_tables_and_columns()
    glossary_cfg = load_glossary()

    missing_columns: list[str] = []

    for table_name, cols in schema_tables.items():
        assert table_name in glossary_cfg.tables, f"Table '{table_name}' from schema.sql missing in glossary"
        tbl_glossary = glossary_cfg.tables[table_name]

        for col in cols:
            if col not in tbl_glossary.columns:
                missing_columns.append(f"{table_name}.{col}")
            else:
                col_meta = tbl_glossary.columns[col]
                assert col_meta.description.strip(), f"Description for {table_name}.{col} cannot be empty"
                assert len(col_meta.sample_values) >= 3, f"Expected at least 3 sample values for {table_name}.{col}"
                assert len(col_meta.synonyms) >= 1, f"Expected at least 1 synonym for {table_name}.{col}"

    assert not missing_columns, f"Columns in schema.sql missing from glossary: {missing_columns}"


def test_glossary_fails_loudly_on_missing_column_description() -> None:
    """Verify that a missing or blank column description raises a validation error."""
    # Blank description
    with pytest.raises(ValidationError):
        ColumnGlossaryModel(
            description="",
            sample_values=[1, 2, 3],
            synonyms=["id"],
        )

    # Whitespace only description
    with pytest.raises(ValidationError):
        ColumnGlossaryModel(
            description="   ",
            sample_values=[1, 2, 3],
            synonyms=["id"],
        )


def test_load_semantic_layer_simultaneous() -> None:
    """Test convenience loader returning both configurations together."""
    metrics_cfg, glossary_cfg = load_semantic_layer()
    assert len(metrics_cfg.metrics) == 6
    assert len(glossary_cfg.tables) == 8
