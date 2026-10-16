"""create_datasources

Revision ID: c4e5108f921a
Revises: b1dc81e8fbc6
Create Date: 2026-10-16 11:54:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c4e5108f921a'
down_revision: Union[str, Sequence[str], None] = 'b1dc81e8fbc6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create datasources and conversation_datasources tables."""
    op.create_table(
        'datasources',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('connection_url_encrypted', sa.Text(), nullable=False),
        sa.Column('host', sa.String(length=255), nullable=False),
        sa.Column('port', sa.Integer(), server_default='5432', nullable=False),
        sa.Column('database_name', sa.String(length=255), nullable=False),
        sa.Column('is_demo', sa.Boolean(), server_default='false', nullable=False),
        sa.Column('status', sa.String(length=50), server_default='draft', nullable=False),
        sa.Column('draft_glossary', sa.JSON(), nullable=True),
        sa.Column('schema_metadata', sa.JSON(), nullable=True),
        sa.Column('created_by_user_id', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(['created_by_user_id'], ['users.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_datasources_name'), 'datasources', ['name'], unique=False)
    op.create_index(op.f('ix_datasources_is_demo'), 'datasources', ['is_demo'], unique=False)

    op.create_table(
        'conversation_datasources',
        sa.Column('conversation_id', sa.String(length=36), nullable=False),
        sa.Column('datasource_id', sa.Integer(), nullable=False),
        sa.Column('set_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(['conversation_id'], ['conversations.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['datasource_id'], ['datasources.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('conversation_id'),
    )


def downgrade() -> None:
    """Drop datasources and conversation_datasources tables."""
    op.drop_table('conversation_datasources')
    op.drop_index(op.f('ix_datasources_is_demo'), table_name='datasources')
    op.drop_index(op.f('ix_datasources_name'), table_name='datasources')
    op.drop_table('datasources')
