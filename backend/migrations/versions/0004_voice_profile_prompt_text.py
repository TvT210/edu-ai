"""voice profile prompt text

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-31 10:51:57.141118
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '0004'
down_revision: Union[str, None] = '0003'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 已有档案时加非空列必须给默认值，否则旧库会失败
    with op.batch_alter_table('voice_profiles', schema=None) as batch_op:
        batch_op.add_column(
            sa.Column('prompt_text', sa.Text(), nullable=False, server_default='')
        )


def downgrade() -> None:
    with op.batch_alter_table('voice_profiles', schema=None) as batch_op:
        batch_op.drop_column('prompt_text')
