"""question figure and plain stem

Revision ID: 0006
Revises: 0005
Create Date: 2027-01-01 11:10:00.000000
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '0006'
down_revision: Union[str, None] = '0005'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 已有表加列必须给默认值，否则旧库会失败
    with op.batch_alter_table('questions', schema=None) as batch_op:
        batch_op.add_column(
            sa.Column('stem_plain', sa.Text(), nullable=False, server_default='')
        )
        batch_op.add_column(
            sa.Column('figure', sa.Text(), nullable=False, server_default='')
        )


def downgrade() -> None:
    with op.batch_alter_table('questions', schema=None) as batch_op:
        batch_op.drop_column('figure')
        batch_op.drop_column('stem_plain')
