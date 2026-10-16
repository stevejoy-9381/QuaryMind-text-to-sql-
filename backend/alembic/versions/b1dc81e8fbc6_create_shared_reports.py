"""create_shared_reports

Revision ID: b1dc81e8fbc6
Revises: 6c6f32b7ff29
Create Date: 2026-10-16 11:27:32.781259

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b1dc81e8fbc6'
down_revision: Union[str, Sequence[str], None] = '6c6f32b7ff29'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create shared_reports table."""
    op.create_table(
        'shared_reports',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('token', sa.String(length=32), nullable=False),
        sa.Column('message_id', sa.Integer(), nullable=False),
        sa.Column('created_by_user_id', sa.Integer(), nullable=False),
        sa.Column('owner_role', sa.String(length=50), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('revoked', sa.Boolean(), server_default='false', nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(['created_by_user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['message_id'], ['messages.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_shared_reports_token'), 'shared_reports', ['token'], unique=True)
    op.create_index(op.f('ix_shared_reports_message_id'), 'shared_reports', ['message_id'], unique=False)
    op.create_index(op.f('ix_shared_reports_created_by_user_id'), 'shared_reports', ['created_by_user_id'], unique=False)


def downgrade() -> None:
    """Drop shared_reports table."""
    op.drop_index(op.f('ix_shared_reports_created_by_user_id'), table_name='shared_reports')
    op.drop_index(op.f('ix_shared_reports_message_id'), table_name='messages')
    op.drop_index(op.f('ix_shared_reports_token'), table_name='shared_reports')
    op.drop_table('shared_reports')
