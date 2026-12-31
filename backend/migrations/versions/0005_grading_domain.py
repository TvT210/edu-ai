"""grading domain: assignments, submissions, grading tasks/results/details, error book

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-31 12:40:00.000000
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '0005'
down_revision: Union[str, None] = '0004'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('assignments',
    sa.Column('id', sa.String(length=32), nullable=False),
    sa.Column('title', sa.String(length=255), nullable=False),
    sa.Column('subject', sa.String(length=64), nullable=False),
    sa.Column('class_id', sa.String(length=64), nullable=False),
    sa.Column('teacher_id', sa.String(length=64), nullable=False),
    sa.Column('status', sa.String(length=32), nullable=False),
    sa.Column('full_score', sa.Float(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('assignments', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_assignments_class_id'), ['class_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_assignments_status'), ['status'], unique=False)

    op.create_table('assignment_items',
    sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('assignment_id', sa.String(length=32), nullable=False),
    sa.Column('item_no', sa.Integer(), nullable=False),
    sa.Column('question_id', sa.String(length=64), nullable=False),
    sa.Column('question_type', sa.String(length=32), nullable=False),
    sa.Column('stem', sa.Text(), nullable=False),
    sa.Column('options', sa.Text(), nullable=False),
    sa.Column('answer', sa.Text(), nullable=False),
    sa.Column('knowledge_point', sa.String(length=128), nullable=False),
    sa.Column('difficulty', sa.String(length=16), nullable=False),
    sa.Column('full_score', sa.Float(), nullable=False),
    sa.Column('points', sa.Text(), nullable=False),
    sa.Column('aliases', sa.Text(), nullable=False),
    sa.Column('unit', sa.String(length=32), nullable=False),
    sa.Column('tol', sa.Float(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('assignment_items', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_assignment_items_assignment_id'), ['assignment_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_assignment_items_knowledge_point'), ['knowledge_point'], unique=False)

    op.create_table('submissions',
    sa.Column('id', sa.String(length=32), nullable=False),
    sa.Column('assignment_id', sa.String(length=32), nullable=False),
    sa.Column('student_id', sa.String(length=64), nullable=False),
    sa.Column('answers', sa.Text(), nullable=False),
    sa.Column('idempotency_key', sa.String(length=64), nullable=True),
    sa.Column('status', sa.String(length=32), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('idempotency_key', name='ux_submissions_idem')
    )
    with op.batch_alter_table('submissions', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_submissions_assignment_id'), ['assignment_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_submissions_student_id'), ['student_id'], unique=False)

    op.create_table('grading_tasks',
    sa.Column('id', sa.String(length=32), nullable=False),
    sa.Column('submission_id', sa.String(length=32), nullable=False),
    sa.Column('assignment_id', sa.String(length=32), nullable=False),
    sa.Column('student_id', sa.String(length=64), nullable=False),
    sa.Column('status', sa.String(length=32), nullable=False),
    sa.Column('progress', sa.Integer(), nullable=False),
    sa.Column('degraded', sa.Integer(), nullable=False),
    sa.Column('degrade_reason', sa.Text(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('finished_at', sa.DateTime(timezone=True), nullable=True),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('grading_tasks', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_grading_tasks_submission_id'), ['submission_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_grading_tasks_student_id'), ['student_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_grading_tasks_status'), ['status'], unique=False)

    op.create_table('grading_results',
    sa.Column('id', sa.String(length=32), nullable=False),
    sa.Column('task_id', sa.String(length=32), nullable=False),
    sa.Column('assignment_id', sa.String(length=32), nullable=False),
    sa.Column('submission_id', sa.String(length=32), nullable=False),
    sa.Column('student_id', sa.String(length=64), nullable=False),
    sa.Column('subject', sa.String(length=64), nullable=False),
    sa.Column('total_score', sa.Float(), nullable=False),
    sa.Column('full_score', sa.Float(), nullable=False),
    sa.Column('degraded', sa.Integer(), nullable=False),
    sa.Column('degrade_reason', sa.Text(), nullable=False),
    sa.Column('final_score', sa.Float(), nullable=True),
    sa.Column('review_comment', sa.Text(), nullable=False),
    sa.Column('reviewer', sa.String(length=64), nullable=False),
    sa.Column('reviewed_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('grading_results', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_grading_results_task_id'), ['task_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_grading_results_student_id'), ['student_id'], unique=False)

    op.create_table('grading_details',
    sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('result_id', sa.String(length=32), nullable=False),
    sa.Column('item_no', sa.Integer(), nullable=False),
    sa.Column('point', sa.Text(), nullable=False),
    sa.Column('hit', sa.Integer(), nullable=False),
    sa.Column('evidence', sa.Text(), nullable=False),
    sa.Column('score', sa.Float(), nullable=False),
    sa.Column('full_score', sa.Float(), nullable=False),
    sa.Column('rule_id', sa.String(length=32), nullable=False),
    sa.Column('source', sa.String(length=32), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('grading_details', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_grading_details_result_id'), ['result_id'], unique=False)

    op.create_table('error_book_items',
    sa.Column('id', sa.String(length=32), nullable=False),
    sa.Column('student_id', sa.String(length=64), nullable=False),
    sa.Column('subject', sa.String(length=64), nullable=False),
    sa.Column('knowledge_point', sa.String(length=128), nullable=False),
    sa.Column('question', sa.Text(), nullable=False),
    sa.Column('answer', sa.Text(), nullable=False),
    sa.Column('source', sa.String(length=64), nullable=False),
    sa.Column('wrong_reason', sa.Text(), nullable=False),
    sa.Column('difficulty', sa.String(length=16), nullable=False),
    sa.Column('status', sa.String(length=32), nullable=False),
    sa.Column('redo_count', sa.Integer(), nullable=False),
    sa.Column('result_id', sa.String(length=32), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('error_book_items', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_error_book_items_student_id'), ['student_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_error_book_items_knowledge_point'), ['knowledge_point'], unique=False)

    op.create_table('error_redos',
    sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('error_id', sa.String(length=32), nullable=False),
    sa.Column('student_id', sa.String(length=64), nullable=False),
    sa.Column('answer', sa.Text(), nullable=False),
    sa.Column('correct', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('error_redos', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_error_redos_error_id'), ['error_id'], unique=False)


def downgrade() -> None:
    with op.batch_alter_table('error_redos', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_error_redos_error_id'))
    op.drop_table('error_redos')

    with op.batch_alter_table('error_book_items', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_error_book_items_knowledge_point'))
        batch_op.drop_index(batch_op.f('ix_error_book_items_student_id'))
    op.drop_table('error_book_items')

    with op.batch_alter_table('grading_details', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_grading_details_result_id'))
    op.drop_table('grading_details')

    with op.batch_alter_table('grading_results', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_grading_results_student_id'))
        batch_op.drop_index(batch_op.f('ix_grading_results_task_id'))
    op.drop_table('grading_results')

    with op.batch_alter_table('grading_tasks', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_grading_tasks_status'))
        batch_op.drop_index(batch_op.f('ix_grading_tasks_student_id'))
        batch_op.drop_index(batch_op.f('ix_grading_tasks_submission_id'))
    op.drop_table('grading_tasks')

    with op.batch_alter_table('submissions', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_submissions_student_id'))
        batch_op.drop_index(batch_op.f('ix_submissions_assignment_id'))
    op.drop_table('submissions')

    with op.batch_alter_table('assignment_items', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_assignment_items_knowledge_point'))
        batch_op.drop_index(batch_op.f('ix_assignment_items_assignment_id'))
    op.drop_table('assignment_items')

    with op.batch_alter_table('assignments', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_assignments_status'))
        batch_op.drop_index(batch_op.f('ix_assignments_class_id'))
    op.drop_table('assignments')
