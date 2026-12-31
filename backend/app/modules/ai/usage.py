"""配额与成本：按用户统计当日模型调用次数与估算 token。

口径说明：
- **次数**是精确的（每次模型调用记 1 次，含失败与降级）；
- **token 是估算值**（中文 1 字 ≈ 1 token、英文数字 4 字符 ≈ 1 token），接口里标注 `estimated=1`，
  不把它说成精确计费；
- 限额默认取 `config.yaml` 的 `quota.daily_calls_per_user` / `daily_tokens_per_user`（0 = 不限），
  教师可对单个用户单独设置（`PUT /ai/quotas/{user_id}`）；
- 自然日按 UTC 计，跨日自动开新的一行。
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_config
from app.core.errors import AppError, ErrorCode
from app.modules.ai.models import UsageQuota


def current_period() -> str:
    """当前自然日（UTC）。"""

    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


async def ensure_row(session: AsyncSession, user_id: str) -> UsageQuota:
    """取当日用量行；没有就按配置默认建一行。"""

    period = current_period()
    result = await session.execute(
        select(UsageQuota).where(
            UsageQuota.user_id == user_id, UsageQuota.period == period
        )
    )
    row = result.scalars().first()
    if row is not None:
        return row

    cfg = get_config().quota
    row = UsageQuota(
        id=f"{user_id}:{period}"[:64],
        user_id=user_id,
        period=period,
        limit_calls=cfg.daily_calls_per_user,
        limit_tokens=cfg.daily_tokens_per_user,
        used_calls=0,
        used_tokens=0,
    )
    session.add(row)
    await session.commit()
    await session.refresh(row)
    return row


async def check_quota(session: AsyncSession, user_id: str) -> UsageQuota:
    """调用模型前检查：超额直接抛 90005。"""

    row = await ensure_row(session, user_id)
    if row.limit_calls and row.used_calls >= row.limit_calls:
        raise AppError(
            ErrorCode.QUOTA_EXCEEDED,
            f"今日模型调用次数已达上限（{row.used_calls}/{row.limit_calls}），明天再试",
            http_status=429,
            data={
                "kind": "calls",
                "used": row.used_calls,
                "limit": row.limit_calls,
                "period": row.period,
            },
        )
    if row.limit_tokens and row.used_tokens >= row.limit_tokens:
        raise AppError(
            ErrorCode.QUOTA_EXCEEDED,
            f"今日模型用量已达上限（估算 {row.used_tokens}/{row.limit_tokens} token），明天再试",
            http_status=429,
            data={
                "kind": "tokens",
                "used": row.used_tokens,
                "limit": row.limit_tokens,
                "period": row.period,
            },
        )
    return row


async def record_usage(
    session: AsyncSession, user_id: str, *, calls: int = 1, tokens: int = 0
) -> UsageQuota:
    """调用后累加用量。"""

    row = await ensure_row(session, user_id)
    row.used_calls += calls
    row.used_tokens += tokens
    row.updated_at = datetime.now(timezone.utc)
    await session.commit()
    await session.refresh(row)
    return row


async def set_limits(
    session: AsyncSession,
    user_id: str,
    *,
    limit_calls: int | None = None,
    limit_tokens: int | None = None,
) -> UsageQuota:
    """给单个用户设置当日限额（0 表示取消该维度限制）。"""

    row = await ensure_row(session, user_id)
    if limit_calls is not None:
        row.limit_calls = max(0, limit_calls)
    if limit_tokens is not None:
        row.limit_tokens = max(0, limit_tokens)
    row.updated_at = datetime.now(timezone.utc)
    await session.commit()
    await session.refresh(row)
    return row


async def usage_snapshot(session: AsyncSession, user_id: str) -> dict[str, Any]:
    """当日用量快照（次数精确，token 为估算）。"""

    row = await ensure_row(session, user_id)
    return {
        "user_id": row.user_id,
        "period": row.period,
        "used_calls": row.used_calls,
        "used_tokens": row.used_tokens,
        "limit_calls": row.limit_calls,
        "limit_tokens": row.limit_tokens,
        "tokens_estimated": True,
        "updated_at": row.updated_at.isoformat() if row.updated_at else "",
    }
