"""grading result ai provider and model

Revision ID: 0008
Revises: 0007
Create Date: 2027-01-01 15:20:00.000000
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '0008'
down_revision: Union[str, None] = '0007'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 参考分出自哪个 provider / 模型（留痕用）
    with op.batch_alter_table('grading_results', schema=None) as batch_op:
        batch_op.add_column(
            sa.Column('ai_provider', sa.String(length=32), nullable=False, server_default='')
        )
        batch_op.add_column(
            sa.Column('ai_model', sa.String(length=64), nullable=False, server_default='')
        )


def downgrade() -> None:
    with op.batch_alter_table('grading_results', schema=None) as batch_op:
        batch_op.drop_column('ai_model')
        batch_op.drop_column('ai_provider')
