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


class VoiceProfile(Base):
    """克隆音色档案（学生上传样本 → 语音服务克隆 → 可选音色）。

    未成年人保护：
    - 只允许克隆**本人声音或已获授权**的素材（`consent` 必须为真并留痕）；
    - 克隆音色**只属于本人**，不随班级共享；
    - 样本可随时删除（删除即删样本文件）。
    """

    __tablename__ = "voice_profiles"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(64), index=True)
    name: Mapped[str] = mapped_column(String(64), default="我的音色")
    voice_id: Mapped[str] = mapped_column(String(64), default="", index=True)
    source_ref: Mapped[str] = mapped_column(String(512), default="")  # 样本音频本地路径
    prompt_text: Mapped[str] = mapped_column(Text, default="")  # 样本转写文本（有它克隆相似度更好）
    sample_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    status: Mapped[str] = mapped_column(String(32), default="pending", index=True)
    provider: Mapped[str] = mapped_column(String(64), default="")
    consent: Mapped[int] = mapped_column(Integer, default=0)  # 是否已获授权
    consent_note: Mapped[str] = mapped_column(String(255), default="")
    error: Mapped[str] = mapped_column(String(255), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
