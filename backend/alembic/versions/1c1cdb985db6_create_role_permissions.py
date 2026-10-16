"""create_role_permissions

Revision ID: 1c1cdb985db6
Revises: db17485787e7
Create Date: 2026-10-16 10:49:12.788178

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '1c1cdb985db6'
down_revision: Union[str, Sequence[str], None] = 'db17485787e7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# WHY: Canonical schema definitions for Charminar Mart demo tables to seed default RBAC permissions
TABLE_SCHEMAS: dict[str, list[str]] = {
    "branches": ["branch_id", "name", "city", "region", "opened_on", "manager_name"],
    "customers": ["customer_id", "full_name", "email", "phone", "city", "signup_date", "segment"],
    "categories": ["category_id", "name", "parent_category_id"],
    "products": ["product_id", "sku", "name", "category_id", "brand", "unit_price", "cost_price", "is_active"],
    "orders": ["order_id", "customer_id", "branch_id", "order_ts", "status", "channel", "discount_amt"],
    "order_items": ["item_id", "order_id", "product_id", "qty", "unit_price_at_sale"],
    "payments": ["payment_id", "order_id", "method", "amt", "paid_ts", "status"],
    "returns": ["return_id", "order_id", "item_id", "reason", "returned_on", "refund_amt"],
}


def upgrade() -> None:
    """Create role_permissions table and seed default RBAC permission rules."""
    role_permissions = op.create_table(
        'role_permissions',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('role_id', sa.Integer(), nullable=False),
        sa.Column('table_name', sa.String(length=100), nullable=False),
        sa.Column('allowed_columns', sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(['role_id'], ['roles.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('role_id', 'table_name', name='uq_role_permission_role_table'),
    )
    op.create_index(op.f('ix_role_permissions_role_id'), 'role_permissions', ['role_id'], unique=False)

    # 1. Admin sees everything (all 8 tables and all columns)
    admin_perms = [
        {"role_id": 1, "table_name": tbl, "allowed_columns": cols}
        for tbl, cols in TABLE_SCHEMAS.items()
    ]

    # 2. Analyst sees all except customers.email and customers.phone
    analyst_perms = []
    for tbl, cols in TABLE_SCHEMAS.items():
        if tbl == "customers":
            allowed = [c for c in cols if c not in ("email", "phone")]
        else:
            allowed = list(cols)
        analyst_perms.append({"role_id": 2, "table_name": tbl, "allowed_columns": allowed})

    # 3. Viewer sees only branches, products, categories, orders, order_items and no customer columns
    viewer_tables = ["branches", "products", "categories", "orders", "order_items"]
    viewer_perms = [
        {"role_id": 3, "table_name": tbl, "allowed_columns": list(TABLE_SCHEMAS[tbl])}
        for tbl in viewer_tables
    ]

    op.bulk_insert(role_permissions, admin_perms + analyst_perms + viewer_perms)


def downgrade() -> None:
    """Drop role_permissions table."""
    op.drop_index(op.f('ix_role_permissions_role_id'), table_name='role_permissions')
    op.drop_table('role_permissions')
