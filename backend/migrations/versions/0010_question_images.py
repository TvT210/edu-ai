"""question images and question dedup/image paths

Revision ID: 0010
Revises: 0009
Create Date: 2027-01-02 10:00:00.000000
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '0010'
down_revision: Union[str, None] = '0009'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('questions', schema=None) as batch_op:
        batch_op.add_column(sa.Column('source_hash', sa.String(length=64), nullable=False, server_default=''))
        batch_op.add_column(sa.Column('image_paths', sa.Text(), nullable=False, server_default=''))
        batch_op.create_index(batch_op.f('ix_questions_source_hash'), ['source_hash'], unique=False)

    op.create_table('question_images',
    sa.Column('id', sa.String(length=32), nullable=False),
    sa.Column('question_id', sa.String(length=32), nullable=False),
    sa.Column('material_id', sa.String(length=32), nullable=False),
    sa.Column('page_no', sa.Integer(), nullable=False),
    sa.Column('xref', sa.Integer(), nullable=False),
    sa.Column('sha256', sa.String(length=64), nullable=False),
    sa.Column('ext', sa.String(length=16), nullable=False),
    sa.Column('width', sa.Integer(), nullable=False),
    sa.Column('height', sa.Integer(), nullable=False),
    sa.Column('size', sa.Integer(), nullable=False),
    sa.Column('rel_path', sa.String(length=255), nullable=False),
    sa.Column('bbox', sa.Text(), nullable=False),
    sa.Column('question_number', sa.String(length=16), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('question_images', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_question_images_question'), ['question_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_question_images_material'), ['material_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_question_images_sha256'), ['sha256'], unique=False)


def downgrade() -> None:
    with op.batch_alter_table('question_images', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_question_images_sha256'))
        batch_op.drop_index(batch_op.f('ix_question_images_material'))
        batch_op.drop_index(batch_op.f('ix_question_images_question'))
    op.drop_table('question_images')
    with op.batch_alter_table('questions', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_questions_source_hash'))
        batch_op.drop_column('image_paths')
        batch_op.drop_column('source_hash')
