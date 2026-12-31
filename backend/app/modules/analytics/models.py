"""学情域 ORM 模型。

学情域**只读**批改域（B）的产出：批改结果与错题记录由 B 产出，
A 只负责采集学习事件、算掌握度、给画像与干预建议。

红线：**不做排名**——掌握度与画像只面向学生本人与任课教师，
不做班级之间的公开排名，也不对外暴露个体分数。
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import DateTime, Float, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


def _now() -> datetime:
    return datetime.now(timezone.utc)


class LearningEvent(Base):
    """一条学习事件（作答 / 复习 / 作业提交）。"""

    __tablename__ = "learning_events"
    __table_args__ = (
        UniqueConstraint("idempotency_key", name="ux_learning_events_idem"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[str] = mapped_column(String(64), index=True)
    class_id: Mapped[str] = mapped_column(String(64), default="", index=True)
    subject: Mapped[str] = mapped_column(String(64), default="数学", index=True)
    knowledge_point: Mapped[str] = mapped_column(String(128), default="", index=True)
    question_id: Mapped[str] = mapped_column(String(64), default="")
    event_type: Mapped[str] = mapped_column(String(32), default="answer")  # answer | review | homework
    idempotency_key: Mapped[str | None] = mapped_column(
        String(64), nullable=True
    )  # 上报幂等键：重复上报同一条不重复计入样本量（唯一约束 ux_learning_events_idem）
    correct: Mapped[int] = mapped_column(Integer, default=0)  # 1 对 / 0 错
    difficulty: Mapped[str] = mapped_column(String(16), default="基础")
    dimension: Mapped[str] = mapped_column(String(64), default="")  # 错因维度
    duration_sec: Mapped[int] = mapped_column(Integer, default=0)
    score: Mapped[float] = mapped_column(Float, default=0.0)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class Intervention(Base):
    """干预建议（教师确认后下发）。"""

    __tablename__ = "interventions"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    class_id: Mapped[str] = mapped_column(String(64), default="", index=True)
    student_id: Mapped[str] = mapped_column(String(64), default="")
    knowledge_point: Mapped[str] = mapped_column(String(128), default="")
    suggestion: Mapped[str] = mapped_column(Text, default="")
    source: Mapped[str] = mapped_column(String(32), default="rule")  # rule | ai
    status: Mapped[str] = mapped_column(String(32), default="proposed", index=True)
    confirmed_by: Mapped[str] = mapped_column(String(64), default="")
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
