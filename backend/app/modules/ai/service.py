"""AI 底座服务：编排器装配、调用留痕、异常翻译。

各域**不要**自己 `Orchestrator(...)`：统一走 `make_orchestrator` + `ai_call`，
这样输出安全闸门、限流、超时、留痕与错误码只在一处生效。
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_config
from app.core.errors import AppError, ErrorCode
from app.core.limits import get_limiter, limit_error
from app.modules.ai import moderation, usage
from app.modules.ai.models import ModelRun, ModerationLog
from edagent.errors import ContentBlockedError, LimitError
from edagent.llm.base import ProviderError
from edagent.orchestrator import Orchestrator


def make_recorder(session: AsyncSession):
    """返回一个异步 recorder，供 Orchestrator 写入留痕。"""

    async def record(data: dict[str, Any]) -> None:
        session.add(ModelRun(**data))
        await session.commit()

    return record


def make_orchestrator(
    session: AsyncSession, *, call_timeout: float | None = None, user_id: str = "dev"
) -> Orchestrator:
    """装配编排器：留痕 + 输出安全闸门 + 并发/限流 + 单次调用超时 + 用量计量。"""

    cfg = get_config()

    async def usage_sink(payload: dict[str, Any]) -> None:
        """用量估算写配额表（次数精确，token 为估算）。"""

        await usage.record_usage(
            session, user_id, calls=1, tokens=int(payload.get("total_tokens", 0))
        )

    return Orchestrator(
        make_recorder(session),
        output_guard=moderation.make_output_guard(),
        limiter=get_limiter(),
        call_timeout=cfg.limits.call_timeout if call_timeout is None else call_timeout,
        usage_sink=usage_sink,
    )


@asynccontextmanager
async def ai_call(
    session: AsyncSession,
    *,
    task: str,
    target_type: str,
    target_id: str = "",
    user_id: str = "dev",
) -> AsyncIterator[None]:
    """把编排层异常翻译成统一业务错误，并补写输出拦截留痕。

    - 配额超额 → 90005（HTTP 429）；
    - 模型输出命中安全策略 → 写 `moderation_logs` + 90003（不降级）；
    - 触发限流/并发上限 → 90004（HTTP 429）；
    - 模型不可用（无 fallback 时）→ 90001（HTTP 503）。
    """

    await usage.check_quota(session, user_id)
    try:
        yield
    except ContentBlockedError as exc:
        await moderation.log_blocked_output(
            session, exc, target_type=target_type, target_id=target_id, task=task
        )
        raise AppError(
            ErrorCode.CONTENT_BLOCKED, "模型输出被安全策略拦截", data={"hits": exc.hits}
        ) from exc
    except LimitError as exc:
        raise limit_error(exc) from exc
    except ProviderError as exc:
        raise AppError(ErrorCode.MODEL_UNAVAILABLE, str(exc), http_status=503) from exc


async def list_runs(session: AsyncSession, *, limit: int = 50, task: str | None = None) -> list[ModelRun]:
    stmt = select(ModelRun).order_by(ModelRun.created_at.desc()).limit(limit)
    if task:
        stmt = stmt.where(ModelRun.task == task)
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def list_moderation(
    session: AsyncSession, *, limit: int = 50, direction: str | None = None
) -> list[ModerationLog]:
    stmt = select(ModerationLog).order_by(ModerationLog.created_at.desc()).limit(limit)
    if direction:
        stmt = stmt.where(ModerationLog.direction == direction)
    result = await session.execute(stmt)
    return list(result.scalars().all())


def run_payload(run: ModelRun) -> dict[str, Any]:
    return {
        "id": run.id,
        "task": run.task,
        "provider": run.provider,
        "model": run.model,
        "prompt_version": run.prompt_version,
        "tool_version": run.tool_version,
        "status": run.status,
        "attempts": run.attempts,
        "latency_ms": run.latency_ms,
        "error": run.error,
        "input_snapshot": run.input_snapshot,
        "output_snapshot": run.output_snapshot,
        "created_at": run.created_at.isoformat() if run.created_at else "",
    }
