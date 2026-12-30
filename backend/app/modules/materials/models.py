"""资料域 ORM 模型。"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Material(Base):
    """资料原件主表（只增不改）。"""

    __tablename__ = "materials"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    title: Mapped[str] = mapped_column(String(255))
    subject: Mapped[str] = mapped_column(String(64), default="通用")
    filename: Mapped[str] = mapped_column(String(255))
    stored_path: Mapped[str] = mapped_column(String(512))
    sha256: Mapped[str] = mapped_column(String(64), index=True)
    size: Mapped[int] = mapped_column(Integer, default=0)
    visibility: Mapped[str] = mapped_column(String(32), default="private")
    created_by: Mapped[str] = mapped_column(String(64), default="dev")
    status: Mapped[str] = mapped_column(String(32), default="parsed")
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    deleted_by: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class MaterialShare(Base):
    """共享记录（谁、何时、共享给谁，只增不改）。"""

    __tablename__ = "material_shares"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    material_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("materials.id"), index=True
    )
    scope: Mapped[str] = mapped_column(String(32), default="private")  # private | class | subject
    target_id: Mapped[str] = mapped_column(String(64), default="")  # 班级 id 或学科名
    shared_by: Mapped[str] = mapped_column(String(64), default="dev")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class MaterialBlock(Base):
    """解析后的版面块（引用定位的最小单位）。"""

    __tablename__ = "material_blocks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    material_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("materials.id"), index=True
    )
    idx: Mapped[int] = mapped_column(Integer, default=0)
    page: Mapped[int] = mapped_column(Integer, default=1)
    text: Mapped[str] = mapped_column(Text)
    char_start: Mapped[int] = mapped_column(Integer, default=0)
    char_end: Mapped[int] = mapped_column(Integer, default=0)


class MaterialAnalysis(Base):
    """AI 整理/分析结果（带模型与 Prompt 版本留痕）。"""

    __tablename__ = "material_analyses"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    material_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("materials.id"), index=True
    )
    type: Mapped[str] = mapped_column(String(32), default="summarize")
    provider: Mapped[str] = mapped_column(String(64), default="")
    model: Mapped[str] = mapped_column(String(128), default="")
    prompt_version: Mapped[str] = mapped_column(String(64), default="v1")
    tool_version: Mapped[str] = mapped_column(String(64), default="")
    status: Mapped[str] = mapped_column(String(32), default="done")
    result: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
