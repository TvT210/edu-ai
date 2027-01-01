"""image gradings table

Revision ID: 0009
Revises: 0008
Create Date: 2027-01-01 15:45:00.000000
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '0009'
down_revision: Union[str, None] = '0008'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('image_gradings',
    sa.Column('id', sa.String(length=32), nullable=False),
    sa.Column('student_id', sa.String(length=64), nullable=False),
    sa.Column('subject', sa.String(length=64), nullable=False),
    sa.Column('grade', sa.String(length=32), nullable=False),
    sa.Column('image_path', sa.String(length=255), nullable=False),
    sa.Column('status', sa.String(length=16), nullable=False),
    sa.Column('result', sa.Text(), nullable=False),
    sa.Column('ai_provider', sa.String(length=32), nullable=False),
    sa.Column('ai_model', sa.String(length=64), nullable=False),
    sa.Column('error', sa.Text(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('finished_at', sa.DateTime(timezone=True), nullable=True),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('image_gradings', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_image_gradings_status'), ['status'], unique=False)
        batch_op.create_index(batch_op.f('ix_image_gradings_student'), ['student_id'], unique=False)


def downgrade() -> None:
    with op.batch_alter_table('image_gradings', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_image_gradings_student'))
        batch_op.drop_index(batch_op.f('ix_image_gradings_status'))
    op.drop_table('image_gradings')
