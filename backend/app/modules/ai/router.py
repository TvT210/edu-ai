"""AI 底座路由：通用流式对话（SSE）、调用留痕、内容安全命中记录。"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import CurrentUser, current_user
from app.core.db import get_session, get_session_factory
from app.core.errors import AppError, ErrorCode, ok
from app.modules.ai import moderation, prompts as prompts_mod, service
from app.modules.ai import usage as usage_mod
from pydantic import BaseModel, Field


class QuotaRequest(BaseModel):
    """单个用户的当日限额（0 = 该维度不限）。"""

    limit_calls: int | None = Field(default=None, ge=0)
    limit_tokens: int | None = Field(default=None, ge=0)

router = APIRouter(prefix="/ai", tags=["AI 底座"])


class ChatMessage(BaseModel):
    role: str = Field(default="user", pattern="^(system|user|assistant)$")
    content: str = Field(min_length=1, max_length=8000)


class ChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(min_length=1, max_length=20)
    provider: str | None = None
    prompt_version: str = "ai-chat@v1"


def sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@router.post("/chat/stream")
async def chat_stream(req: ChatRequest, user: CurrentUser = Depends(current_user)):
    """流式对话：SSE 事件 progress / delta / done / error。"""

    messages = [m.model_dump() for m in req.messages]

    async def event_stream() -> AsyncIterator[str]:
        yield sse("progress", {"stage": "start"})
        # 流式响应开始后请求级依赖已不可靠，这里自己开一个会话写留痕
        async with get_session_factory()() as session:
            try:
                await moderation.screen_input(
                    session,
                    text="\n".join(m["content"] for m in messages),
                    target_type="chat",
                    task="chat",
                )
            except AppError as exc:
                yield sse("error", {"code": exc.code, "message": exc.message})
                return

            orchestrator = service.make_orchestrator(session, user_id=user.user_id)
            try:
                async with service.ai_call(
                    session, task="chat", target_type="chat", user_id=user.user_id
                ):
                    async for piece in orchestrator.stream_text(
                        task="chat",
                        messages=messages,
                        prompt_version=req.prompt_version,
                        provider_name=req.provider,
                    ):
                        yield sse("delta", {"text": piece})
                yield sse("done", {"ok": True})
            except AppError as exc:
                yield sse("error", {"code": exc.code, "message": exc.message})
            except Exception as exc:  # noqa: BLE001
                yield sse("error", {"code": 90001, "message": str(exc)})

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/runs")
async def runs(
    limit: int = 50,
    task: str | None = None,
    session: AsyncSession = Depends(get_session),
):
    """模型调用留痕（管理端/排障用）。"""

    rows = await service.list_runs(session, limit=limit, task=task)
    return ok([service.run_payload(r) for r in rows])


@router.get("/moderation")
async def moderation_logs(
    limit: int = 50,
    direction: str | None = None,
    session: AsyncSession = Depends(get_session),
):
    """内容安全闸门命中记录（输入与模型输出双向）。"""

    rows = await service.list_moderation(session, limit=limit, direction=direction)
    return ok([moderation.moderation_payload(r) for r in rows])


@router.get("/prompts")
async def prompts(session: AsyncSession = Depends(get_session)):
    """提示词模板库（名称、版本、归属、工具版本、正文）。"""

    return ok(await prompts_mod.list_prompts(session))


@router.get("/usage/{user_id}")
async def usage_snapshot(user_id: str, session: AsyncSession = Depends(get_session)):
    """当日用量：调用次数（精确）与估算 token。"""

    return ok(await usage_mod.usage_snapshot(session, user_id))


@router.put("/quotas/{user_id}")
async def set_quota(
    user_id: str,
    req: QuotaRequest,
    session: AsyncSession = Depends(get_session),
    user: CurrentUser = Depends(current_user),
):
    """给单个用户设置当日限额（教师权限）。"""

    if not user.can_manage:
        raise AppError(ErrorCode.FORBIDDEN, "只有教师可以设置配额", http_status=403)
    row = await usage_mod.set_limits(
        session,
        user_id,
        limit_calls=req.limit_calls,
        limit_tokens=req.limit_tokens,
    )
    return ok(await usage_mod.usage_snapshot(session, row.user_id))
