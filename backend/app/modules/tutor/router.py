"""虚拟外教域路由。"""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.core.errors import ErrorCode, error_response, ok
from app.modules.tutor import service
from app.modules.tutor.schemas import (
    CreateSessionRequest,
    LevelRequest,
    TurnRequest,
    VoiceRequest,
)

router = APIRouter(prefix="/tutor", tags=["虚拟外教"])


@router.get("/voices")
async def voices():
    """可用音色表（抽象条目，实际音色由语音服务决定）。"""

    return ok(service.list_voices())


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


@router.post("/sessions")
async def create_session(
    req: CreateSessionRequest, session: AsyncSession = Depends(get_session)
):
    """新建外教会话（学科、难度、音色）。"""

    row = await service.create_session(
        session, subject=req.subject, level=req.level, voice_id=req.voice_id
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
    """发送一轮输入，返回外教回复、纠错项与当前话题。"""

    payload = await service.handle_turn(
        session, session_id, text=req.text, audio_ref=req.audio_ref
    )
    return ok(payload)


@router.post("/sessions/{session_id}/voice")
async def switch_voice(
    session_id: str, req: VoiceRequest, session: AsyncSession = Depends(get_session)
):
    """切换音色（即时生效）。"""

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


@router.get("/audio/{filename}")
async def audio(filename: str):
    """取回语音合成的音频文件（只允许访问音频目录内的文件）。"""

    if Path(filename).name != filename or not filename.endswith((".wav", ".mp3")):
        return error_response(ErrorCode.PARAM_MISSING, "非法的音频文件名", 400)
    path = service._audio_dir() / filename
    if not path.exists():
        return error_response(ErrorCode.NOT_FOUND, f"音频不存在：{filename}", 404)
    return FileResponse(path, media_type="audio/wav")
