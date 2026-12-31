"""AI 底座 ORM：模型调用留痕。"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


def _now() -> datetime:
    return datetime.now(timezone.utc)


class ModelRun(Base):
    """一次模型调用记录（模型、Prompt、工具版本、耗时、尝试次数、输入输出快照）。"""

    __tablename__ = "model_runs"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    task: Mapped[str] = mapped_column(String(64), default="")
    provider: Mapped[str] = mapped_column(String(64), default="")
    model: Mapped[str] = mapped_column(String(128), default="")
    prompt_version: Mapped[str] = mapped_column(String(64), default="")
    tool_version: Mapped[str] = mapped_column(String(64), default="")
    status: Mapped[str] = mapped_column(String(32), default="success")
    attempts: Mapped[int] = mapped_column(Integer, default=1)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str] = mapped_column(Text, default="")
    input_snapshot: Mapped[str] = mapped_column(Text, default="")
    output_snapshot: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class ModerationLog(Base):
    """内容安全闸门命中记录（输入与模型输出双向）。"""

    __tablename__ = "moderation_logs"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    direction: Mapped[str] = mapped_column(String(16), default="input")  # input | output
    target_type: Mapped[str] = mapped_column(String(32), default="")
    target_id: Mapped[str] = mapped_column(String(64), default="")
    task: Mapped[str] = mapped_column(String(64), default="")
    hits: Mapped[str] = mapped_column(Text, default="")  # 命中的模式（JSON 数组）
    excerpt: Mapped[str] = mapped_column(Text, default="")  # 命中内容片段（截断）
    tool_version: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class UsageQuota(Base):
    """用户当日用量与限额（period = YYYY-MM-DD，自然日按 UTC 计）。"""

    __tablename__ = "usage_quotas"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)  # user_id:period
    user_id: Mapped[str] = mapped_column(String(64), index=True)
    period: Mapped[str] = mapped_column(String(16), index=True)
    limit_calls: Mapped[int] = mapped_column(Integer, default=0)  # 0 = 不限
    limit_tokens: Mapped[int] = mapped_column(Integer, default=0)  # 0 = 不限
    used_calls: Mapped[int] = mapped_column(Integer, default=0)
    used_tokens: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class PromptTemplateRow(Base):
    """提示词模板（集中管理，按版本留痕）。"""

    __tablename__ = "prompt_templates"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(64), index=True)
    version: Mapped[str] = mapped_column(String(64), default="v1")
    system_prompt: Mapped[str] = mapped_column(Text, default="")
    user_prompt: Mapped[str] = mapped_column(Text, default="")
    owner: Mapped[str] = mapped_column(String(32), default="A")
    tool_version: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
