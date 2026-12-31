"""learning events idempotency key

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-31 09:20:46.479078
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '0002'
down_revision: Union[str, None] = '0001'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('learning_events', schema=None) as batch_op:
        batch_op.add_column(sa.Column('idempotency_key', sa.String(length=64), nullable=True))
        batch_op.create_unique_constraint('ux_learning_events_idem', ['idempotency_key'])


def downgrade() -> None:
    with op.batch_alter_table('learning_events', schema=None) as batch_op:
        batch_op.drop_constraint('ux_learning_events_idem', type_='unique')
        batch_op.drop_column('idempotency_key')
