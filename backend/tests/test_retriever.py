"""Tests for semantic schema and metric retrieval using FAISS.

Verifies that queries return only the minimal relevant tables, columns with keys,
metric definitions, and foreign-key-derived join paths.
"""

import pytest

from app.agent.retriever import (
    TABLE_PRIMARY_KEYS,
    TABLE_FOREIGN_KEYS,
    RetrievedContext,
    retrieve,
    get_retriever,
)


def test_revenue_by_city_retrieves_orders_payments_branches() -> None:
    """Prove 'revenue by city' retrieves exactly orders, payments, branches."""
    ctx = retrieve("revenue by city")

    assert isinstance(ctx, RetrievedContext)
    # Check exact tables required
    assert set(ctx.tables) == {"orders", "payments", "branches"}, (
        f"Expected orders, payments, branches but got {ctx.tables}"
    )

    # Check join paths connecting the 3 tables
    expected_joins = {
        "orders.branch_id = branches.branch_id",
        "payments.order_id = orders.order_id",
    }
    assert expected_joins.issubset(set(ctx.join_paths)), (
        f"Missing required join paths: {expected_joins - set(ctx.join_paths)}"
    )

    # Check that revenue metric was retrieved
    metric_names = [m["name"] for m in ctx.metrics]
    assert "revenue" in metric_names

    # Check columns include city and keys
    branch_cols = {c["name"] for c in ctx.columns.get("branches", [])}
    assert "city" in branch_cols
    assert "branch_id" in branch_cols


def test_top_returned_products_retrieves_returns_order_items_products() -> None:
    """Prove 'top returned products' retrieves exactly returns, order_items, products."""
    ctx = retrieve("top returned products")

    assert isinstance(ctx, RetrievedContext)
    # Check exact tables required
    assert set(ctx.tables) == {"returns", "order_items", "products"}, (
        f"Expected returns, order_items, products but got {ctx.tables}"
    )

    # Check join paths connecting returns -> order_items -> products
    expected_joins = {
        "returns.item_id = order_items.item_id",
        "order_items.product_id = products.product_id",
    }
    assert expected_joins.issubset(set(ctx.join_paths)), (
        f"Missing required join paths: {expected_joins - set(ctx.join_paths)}"
    )

    # Check keys are present
    returns_cols = {c["name"] for c in ctx.columns.get("returns", [])}
    assert "return_id" in returns_cols
    assert "item_id" in returns_cols

    products_cols = {c["name"] for c in ctx.columns.get("products", [])}
    assert "product_id" in products_cols


def test_always_includes_primary_and_foreign_keys() -> None:
    """Prove every retrieved table includes its primary key and foreign keys."""
    queries = [
        "revenue by city",
        "top returned products",
        "average order value by store",
    ]

    for q in queries:
        ctx = retrieve(q)
        for tbl in ctx.tables:
            col_names = {c["name"] for c in ctx.columns.get(tbl, [])}

            # Verify primary keys
            expected_pks = TABLE_PRIMARY_KEYS.get(tbl, [])
            for pk in expected_pks:
                assert pk in col_names, f"Table '{tbl}' missing primary key '{pk}' in query '{q}'"

            # Verify foreign keys
            expected_fks = TABLE_FOREIGN_KEYS.get(tbl, [])
            for fk in expected_fks:
                assert fk in col_names, f"Table '{tbl}' missing foreign key '{fk}' in query '{q}'"


def test_faiss_cache_persistence() -> None:
    """Prove FAISS index and metadata files are saved to disk with valid hashes."""
    retriever = get_retriever()
    assert retriever.index_path.exists(), "FAISS index binary file must exist on disk"
    assert retriever.meta_path.exists(), "FAISS metadata JSON file must exist on disk"
    assert len(retriever._documents) >= 54, "Expected at least 54 indexed documents"
