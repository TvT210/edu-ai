"""作业与批改域 ORM 模型。

红线：
- **AI 判分需复核**：主观题参考分一律 `pending_review=true`，正式成绩以教师复核为准；
- **依据可回溯**：每一处得分落在 `grading_details`（要点 + 命中证据 + 规则编号）；
- **复核不覆盖**：教师复核以**新增**一条 `source=teacher` 记录留痕，原记录保留。

归属：本域原属 B 线（批改域后端）。2026-12-31 起由 A 代做，接口与字段仍按
`docs/api-contract.md` §3 与 `docs/structured/grading-details.example.json`。
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Assignment(Base):
    """一次作业（教师布置）。"""

    __tablename__ = "assignments"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    title: Mapped[str] = mapped_column(String(255), default="")
    subject: Mapped[str] = mapped_column(String(64), default="数学", index=True)
    class_id: Mapped[str] = mapped_column(String(64), default="", index=True)
    teacher_id: Mapped[str] = mapped_column(String(64), default="")
    status: Mapped[str] = mapped_column(String(32), default="published", index=True)
    full_score: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class AssignmentItem(Base):
    """作业里的一道题（题目快照，布置后不再随题库变动）。"""

    __tablename__ = "assignment_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    assignment_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("assignments.id"), index=True
    )
    item_no: Mapped[int] = mapped_column(Integer, default=0)
    question_id: Mapped[str] = mapped_column(String(64), default="")
    question_type: Mapped[str] = mapped_column(String(32), default="single_choice")
    stem: Mapped[str] = mapped_column(Text, default="")
    options: Mapped[str] = mapped_column(Text, default="")  # JSON 数组 [{"key","text"}]
    answer: Mapped[str] = mapped_column(Text, default="")
    knowledge_point: Mapped[str] = mapped_column(String(128), default="", index=True)
    difficulty: Mapped[str] = mapped_column(String(16), default="基础")
    full_score: Mapped[float] = mapped_column(Float, default=0.0)
    points: Mapped[str] = mapped_column(Text, default="")  # JSON 评分要点（主观题）
    aliases: Mapped[str] = mapped_column(Text, default="")  # JSON 别名（填空题）
    unit: Mapped[str] = mapped_column(String(32), default="")
    tol: Mapped[float] = mapped_column(Float, default=0.001)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class Submission(Base):
    """一次作答提交。"""

    __tablename__ = "submissions"
    __table_args__ = (UniqueConstraint("idempotency_key", name="ux_submissions_idem"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    assignment_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("assignments.id"), index=True
    )
    student_id: Mapped[str] = mapped_column(String(64), default="", index=True)
    answers: Mapped[str] = mapped_column(Text, default="")  # JSON {item_no: "作答"}
    idempotency_key: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="submitted", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class GradingTask(Base):
    """一次批改任务。"""

    __tablename__ = "grading_tasks"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    submission_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("submissions.id"), index=True
    )
    assignment_id: Mapped[str] = mapped_column(String(32), index=True)
    student_id: Mapped[str] = mapped_column(String(64), default="", index=True)
    status: Mapped[str] = mapped_column(String(32), default="running", index=True)
    progress: Mapped[int] = mapped_column(Integer, default=0)
    degraded: Mapped[int] = mapped_column(Integer, default=0)
    degrade_reason: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class GradingResult(Base):
    """批改结果（总分 + 复核信息）。"""

    __tablename__ = "grading_results"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    task_id: Mapped[str] = mapped_column(String(32), ForeignKey("grading_tasks.id"), index=True)
    assignment_id: Mapped[str] = mapped_column(String(32), index=True)
    submission_id: Mapped[str] = mapped_column(String(32), index=True)
    student_id: Mapped[str] = mapped_column(String(64), default="", index=True)
    subject: Mapped[str] = mapped_column(String(64), default="数学")
    total_score: Mapped[float] = mapped_column(Float, default=0.0)
    full_score: Mapped[float] = mapped_column(Float, default=0.0)
    degraded: Mapped[int] = mapped_column(Integer, default=0)
    degrade_reason: Mapped[str] = mapped_column(Text, default="")
    ai_provider: Mapped[str] = mapped_column(String(32), default="")  # 参考分出自哪个 provider
    ai_model: Mapped[str] = mapped_column(String(64), default="")  # 参考分出自哪个模型
    final_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    review_comment: Mapped[str] = mapped_column(Text, default="")
    reviewer: Mapped[str] = mapped_column(String(64), default="")
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class GradingDetail(Base):
    """逐步评分依据（一处得分一条）。"""

    __tablename__ = "grading_details"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    result_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("grading_results.id"), index=True
    )
    item_no: Mapped[int] = mapped_column(Integer, default=0, index=True)
    point: Mapped[str] = mapped_column(Text, default="")
    hit: Mapped[int] = mapped_column(Integer, default=0)
    evidence: Mapped[str] = mapped_column(Text, default="")
    score: Mapped[float] = mapped_column(Float, default=0.0)
    full_score: Mapped[float] = mapped_column(Float, default=0.0)
    rule_id: Mapped[str] = mapped_column(String(32), default="")
    source: Mapped[str] = mapped_column(String(32), default="rule")  # rule | ai | teacher
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class ErrorBookItem(Base):
    """错题本条目。"""

    __tablename__ = "error_book_items"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    student_id: Mapped[str] = mapped_column(String(64), default="", index=True)
    subject: Mapped[str] = mapped_column(String(64), default="数学", index=True)
    knowledge_point: Mapped[str] = mapped_column(String(128), default="", index=True)
    question: Mapped[str] = mapped_column(Text, default="")
    answer: Mapped[str] = mapped_column(Text, default="")
    source: Mapped[str] = mapped_column(String(64), default="")
    wrong_reason: Mapped[str] = mapped_column(Text, default="")
    difficulty: Mapped[str] = mapped_column(String(16), default="基础")
    status: Mapped[str] = mapped_column(String(32), default="待订正", index=True)
    redo_count: Mapped[int] = mapped_column(Integer, default=0)
    result_id: Mapped[str] = mapped_column(String(32), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class ErrorRedo(Base):
    """错题重做记录（只追加）。"""

    __tablename__ = "error_redos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    error_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("error_book_items.id"), index=True
    )
    student_id: Mapped[str] = mapped_column(String(64), default="", index=True)
    answer: Mapped[str] = mapped_column(Text, default="")
    correct: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class ImageGrading(Base):
    """图片批改任务（学生拍照上传作业 → 识别 → 判分 + 讲解）。

    隐私：图片只属于本人，列表与详情都按 student_id 过滤。
    图片本身不入模型留痕（留痕里以 `[图片]` 占位），避免 base64 把库撑爆。
    """

    __tablename__ = "image_gradings"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    student_id: Mapped[str] = mapped_column(String(64), default="", index=True)
    subject: Mapped[str] = mapped_column(String(64), default="数学", index=True)
    grade: Mapped[str] = mapped_column(String(32), default="")
    image_path: Mapped[str] = mapped_column(String(255), default="")
    status: Mapped[str] = mapped_column(String(16), default="pending", index=True)
    result: Mapped[str] = mapped_column(Text, default="")  # JSON：判分结果与讲解
    ai_provider: Mapped[str] = mapped_column(String(32), default="")
    ai_model: Mapped[str] = mapped_column(String(64), default="")
    error: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
