"""虚拟外教域路由：会话、对话（含流式）、音色、声音克隆。"""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import CurrentUser, current_user
from app.core.db import get_session, get_session_factory
from app.core.errors import AppError, ErrorCode, error_response, ok
from app.modules.tutor import service, voices as voice_service
from app.modules.tutor.schemas import (
    CreateSessionRequest,
    LevelRequest,
    TurnRequest,
    VoiceRequest,
)

router = APIRouter(prefix="/tutor", tags=["虚拟外教"])


def sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


# ---------- 音色与声音克隆 ----------

@router.get("/voices")
async def voices(
    session: AsyncSession = Depends(get_session),
    user: CurrentUser = Depends(current_user),
):
    """可用音色表：内置抽象音色 + 当前用户的克隆音色（克隆音色不共享）。"""

    return ok(await service.list_voices(session, user_id=user.user_id))


@router.post("/voices/clone")
async def clone_voice(
    sample: UploadFile = File(...),
    name: str = Form("我的音色"),
    consent: bool = Form(False),
    consent_note: str = Form(""),
    prompt_text: str = Form(""),
    session: AsyncSession = Depends(get_session),
    user: CurrentUser = Depends(current_user),
):
    """上传声音样本 → 克隆音色。

    `consent` 必须为真：只允许克隆**本人声音或已获授权**的素材（未成年人保护）。
    没接入克隆服务时不会假装成功，档案记为 failed 并写明原因。
    """

    payload = await voice_service.clone_voice(
        session,
        user_id=user.user_id,
        name=name or "我的音色",
        sample=await sample.read(),
        filename=sample.filename or "sample.wav",
        consent=consent,
        consent_note=consent_note,
        prompt_text=prompt_text,
    )
    return ok(payload)


@router.get("/voices/{voice_id}")
async def voice_detail(
    voice_id: str,
    session: AsyncSession = Depends(get_session),
    user: CurrentUser = Depends(current_user),
):
    """克隆音色状态（pending / ready / failed）。"""

    row = await voice_service.get_voice_profile(session, voice_id, user_id=user.user_id)
    return ok(voice_service.profile_payload(row))


@router.delete("/voices/{voice_id}")
async def delete_voice(
    voice_id: str,
    session: AsyncSession = Depends(get_session),
    user: CurrentUser = Depends(current_user),
):
    """删除克隆音色（连同样本文件）。"""

    return ok(await voice_service.delete_voice_profile(session, voice_id, user=user))


# ---------- 难度 ----------

@router.get("/levels")
async def levels():
    """难度档位定义（基础 / 中考 / 高考）。"""

    from app.modules.tutor.schemas import LEVELS

    return ok(
        [
            {
                "level": key,
                "name": value["name"],
                "description": value["description"],
                "max_sentence_words": value["max_sentence_words"],
                "strictness": value["strictness"],
                "topics": value["topics"],
            }
            for key, value in LEVELS.items()
        ]
    )


# ---------- 会话 ----------

@router.post("/sessions")
async def create_session(
    req: CreateSessionRequest,
    session: AsyncSession = Depends(get_session),
    user: CurrentUser = Depends(current_user),
):
    """新建外教会话（学科、难度、音色；音色可以是自己的克隆音色）。"""

    row = await service.create_session(
        session,
        subject=req.subject,
        level=req.level,
        voice_id=req.voice_id,
        user=user,
    )
    return ok(service.session_payload(row))


@router.get("/sessions/{session_id}")
async def session_detail(session_id: str, session: AsyncSession = Depends(get_session)):
    """会话状态（难度、音色、当前话题、轮数）。"""

    row = await service.get_session_row(session, session_id)
    return ok(service.session_payload(row))


@router.post("/sessions/{session_id}/turns")
async def create_turn(
    session_id: str, req: TurnRequest, session: AsyncSession = Depends(get_session)
):
    """发送一轮输入，返回外教回复、追问、纠错项与当前话题。"""

    payload = await service.handle_turn(
        session, session_id, text=req.text, audio_ref=req.audio_ref
    )
    return ok(payload)


@router.post("/sessions/{session_id}/turns/stream")
async def create_turn_stream(session_id: str, req: TurnRequest):
    """流式外教回复（SSE：progress / delta / done / error）。

    `delta` 推的是**已通过结构校验**的回复文本分片——先校验再出声，保证界面说的话
    与最终入库/留痕的内容一致（不做"边生成边说"的半成品输出）。
    纠错项随 `done` 一起给（先答后纠错，避免打断学生）。
    """

    async def event_stream() -> AsyncIterator[str]:
        yield sse("progress", {"stage": "thinking", "message": "外教正在组织回答"})
        queue: asyncio.Queue[str | None] = asyncio.Queue()

        async def run() -> dict:
            async with get_session_factory()() as s:

                def sink(piece: str) -> None:
                    queue.put_nowait(piece)

                try:
                    payload = await service.handle_turn(
                        s,
                        session_id,
                        text=req.text,
                        audio_ref=req.audio_ref,
                        reply_sink=sink,
                    )
                finally:
                    queue.put_nowait(None)
                return payload

        task = asyncio.create_task(run())
        try:
            while True:
                piece = await queue.get()
                if piece is None:
                    break
                yield sse("delta", {"text": piece})
            payload = await task
            yield sse("done", payload)
        except AppError as exc:
            yield sse("error", {"code": exc.code, "message": exc.message})
        except Exception as exc:  # noqa: BLE001
            yield sse("error", {"code": 90001, "message": str(exc)})

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/sessions/{session_id}/voice")
async def switch_voice(
    session_id: str, req: VoiceRequest, session: AsyncSession = Depends(get_session)
):
    """切换音色（即时生效；克隆音色只允许本人使用）。"""

    row = await service.switch_voice(session, session_id, req.voice_id)
    return ok(service.session_payload(row))


@router.post("/sessions/{session_id}/level")
async def switch_level(
    session_id: str, req: LevelRequest, session: AsyncSession = Depends(get_session)
):
    """手动切换难度（切完锁定，不再自动升降）。"""

    row = await service.switch_level(session, session_id, req.level)
    return ok(service.session_payload(row))


@router.post("/sessions/{session_id}/finish")
async def finish_session(session_id: str, session: AsyncSession = Depends(get_session)):
    """学生主动结束会话（结束后不可再发轮次）。"""

    row = await service.finish_session(session, session_id)
    return ok(service.session_payload(row))


# ---------- 音频 ----------

@router.get("/audio/{filename}")
async def audio(filename: str):
    """取回语音合成的音频文件（只允许访问音频目录内的文件）。"""

    if Path(filename).name != filename or not filename.endswith((".wav", ".mp3")):
        return error_response(ErrorCode.PARAM_MISSING, "非法的音频文件名", 400)
    path = service._audio_dir() / filename
    if not path.exists():
        return error_response(ErrorCode.NOT_FOUND, f"音频不存在：{filename}", 404)
    return FileResponse(path, media_type="audio/wav")
