"""AI 底座服务：把编排层的 run 记录落到 model_runs。"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.ai.models import ModelRun


def make_recorder(session: AsyncSession):
    """返回一个异步 recorder，供 Orchestrator 写入留痕。"""

    async def record(data: dict[str, Any]) -> None:
        session.add(ModelRun(**data))
        await session.commit()

    return record


async def list_runs(session: AsyncSession, *, limit: int = 50, task: str | None = None) -> list[ModelRun]:
    stmt = select(ModelRun).order_by(ModelRun.created_at.desc()).limit(limit)
    if task:
        stmt = stmt.where(ModelRun.task == task)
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
