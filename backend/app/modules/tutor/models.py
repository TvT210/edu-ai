"""虚拟外教域 ORM 模型。"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


def _now() -> datetime:
    return datetime.now(timezone.utc)


class TutorSession(Base):
    """一次外教会话（难度、音色、话题进度）。"""

    __tablename__ = "tutor_sessions"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    student_id: Mapped[str] = mapped_column(String(64), default="dev")
    subject: Mapped[str] = mapped_column(String(32), default="english")
    level: Mapped[str] = mapped_column(String(32), default="basic")
    voice_id: Mapped[str] = mapped_column(String(64), default="v-neutral")
    topic_index: Mapped[int] = mapped_column(Integer, default=0)
    turns_count: Mapped[int] = mapped_column(Integer, default=0)
    clean_streak: Mapped[int] = mapped_column(Integer, default=0)
    error_streak: Mapped[int] = mapped_column(Integer, default=0)
    auto_level: Mapped[int] = mapped_column(Integer, default=1)  # 1=自动调难度，0=手动锁定
    status: Mapped[str] = mapped_column(String(32), default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class TutorTurn(Base):
    """一轮对话（学生输入或外教回复）。"""

    __tablename__ = "tutor_turns"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("tutor_sessions.id"), index=True
    )
    idx: Mapped[int] = mapped_column(Integer, default=0)
    role: Mapped[str] = mapped_column(String(16), default="user")
    text: Mapped[str] = mapped_column(Text, default="")
    audio_ref: Mapped[str] = mapped_column(String(255), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class TutorCorrection(Base):
    """一条纠错（原句、改写、错误类型、等级）。"""

    __tablename__ = "tutor_corrections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(String(32), index=True)
    turn_id: Mapped[int] = mapped_column(Integer, index=True)
    original: Mapped[str] = mapped_column(Text, default="")
    corrected: Mapped[str] = mapped_column(Text, default="")
    error_type: Mapped[str] = mapped_column(String(32), default="grammar")
    severity: Mapped[str] = mapped_column(String(16), default="suggest")
    note: Mapped[str] = mapped_column(Text, default="")


class TutorLevelStat(Base):
    """难度自适应的升降记录（便于复盘）。"""

    __tablename__ = "tutor_level_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(String(32), index=True)
    from_level: Mapped[str] = mapped_column(String(32), default="")
    to_level: Mapped[str] = mapped_column(String(32), default="")
    reason: Mapped[str] = mapped_column(String(64), default="")
    score: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
