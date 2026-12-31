"""虚拟外教服务：会话、难度分级、对话编排、纠错、语音。

设计要点（见 docs/plan/A-02-虚拟外教编排与语音.md）：
- **只做语言陪练**：学科问题由确定性守卫拦截并转交批改链路，不调模型；
- **话题清单驱动**：按难度档位的话题顺序推进，聊够或模型判定完成才换话题；
- **模型输出必须结构化**：走编排层校验 + 修复重试 + 留痕；
- **可降级**：模型不可用时退回规则版追问，并标注 degraded；
- **语音可插拔**：未配置语音服务时返回文本并标注降级，不猜内容。
"""

from __future__ import annotations

import uuid
from pathlib import Path
from typing import Any, Callable

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import REPO_ROOT, get_config
from app.core.errors import AppError, ErrorCode
from app.modules.ai.moderation import screen_input
from app.modules.ai.prompts import get_prompt
from app.modules.ai.service import ai_call, make_orchestrator
from app.modules.tutor.models import TutorCorrection, TutorLevelStat, TutorSession, TutorTurn
from app.modules.tutor.schemas import (
    LEVEL_ORDER,
    LEVELS,
    MAX_TURNS,
    TURNS_PER_TOPIC,
    TURN_SCHEMA,
    TurnModel,
)
from edagent.tools import guard
from edagent.tools.asr import ASRResult, HttpASR, NullASR
from edagent.tools.tts import HttpTTS, NullTTS, TTSResult, VoiceProfile, default_voices

HISTORY_TURNS = 6
DOWNGRADE_STREAK = 2  # 连续 2 轮出现「必须改」纠错 → 降一档
UPGRADE_STREAK = 3  # 连续 3 轮没有任何纠错 → 升一档


# ---------- 音色与难度 ----------

async def list_voices(session=None, *, user_id: str | None = None) -> list[dict[str, Any]]:
    """音色表：内置抽象音色 + 当前用户的克隆音色（克隆的只属于本人）。"""

    cfg = get_config()
    voices: list[VoiceProfile] = cfg.tutor.voices or default_voices()
    items = [
        {
            "voice_id": v.voice_id,
            "name": v.name,
            "gender": v.gender,
            "speed": v.speed,
            "pitch": v.pitch,
            "levels": v.levels,
            "description": v.description,
            "cloned": False,
            "status": "ready",
            "owner": "builtin",
        }
        for v in voices
    ]
    if session is not None and user_id:
        from app.modules.tutor import voices as voice_service

        for row in await voice_service.list_voice_profiles(session, user_id=user_id):
            items.append(voice_service.profile_payload(row))
    return items


def _find_voice(voice_id: str) -> VoiceProfile | None:
    cfg = get_config()
    for v in cfg.tutor.voices or default_voices():
        if v.voice_id == voice_id:
            return v
    return None


def _audio_dir() -> Path:
    """语音音频落盘目录（相对路径以仓库根为基准）。"""

    cfg = get_config()
    path = Path(cfg.storage.audio_dir)
    if not path.is_absolute():
        path = (REPO_ROOT / path).resolve()
    path.mkdir(parents=True, exist_ok=True)
    return path


def _tts():
    """按配置选语音合成实现：未接入 → NullTTS（降级）；http → HTTP 实现。"""

    cfg = get_config()
    if (cfg.tutor.voice_provider or "").lower() == "http" and cfg.tutor.voice_base_url:
        return HttpTTS(
            base_url=cfg.tutor.voice_base_url,
            api_key=cfg.tutor.voice_token or None,
            save_dir=_audio_dir(),
            reference=cfg.tutor.tts_reference,
        )
    return NullTTS()


def _asr():
    """按配置选语音识别实现；未接入 → NullASR（提示改用文字输入）。"""

    cfg = get_config()
    if (cfg.tutor.asr_provider or "").lower() == "http" and cfg.tutor.asr_base_url:
        return HttpASR(
            base_url=cfg.tutor.asr_base_url,
            api_key=cfg.tutor.voice_token or None,
            reference=cfg.tutor.asr_reference,
        )
    return NullASR()


def _chunk_text(text: str, size: int = 14) -> list[str]:
    """把回复切成小片（尽量在词/标点处断开），用于流式推送。"""

    pieces: list[str] = []
    buffer = ""
    for ch in text:
        buffer += ch
        if len(buffer) >= size and (ch in " ,.!?;，。！？；\n" or buffer[-1].isspace()):
            pieces.append(buffer)
            buffer = ""
    if buffer:
        pieces.append(buffer)
    return pieces or ([text] if text else [])


def _level_of(session: TutorSession) -> dict[str, Any]:
    return LEVELS.get(session.level, LEVELS["basic"])


def _topic_of(session: TutorSession) -> str:
    topics = _level_of(session)["topics"]
    if not topics:
        return "free talk"
    return topics[min(session.topic_index, len(topics) - 1)]


def decide_level(
    current: str, *, error_streak: int, clean_streak: int
) -> tuple[str, str] | None:
    """难度自适应（确定性规则，不交给模型拍板）。

    连续 DOWNGRADE_STREAK 轮出现「必须改」纠错 → 降一档；
    连续 UPGRADE_STREAK 轮没有任何纠错 → 升一档。
    返回 (新档位, 原因)；不需要调整时返回 None。
    """

    if current not in LEVEL_ORDER:
        return None
    idx = LEVEL_ORDER.index(current)
    if error_streak >= DOWNGRADE_STREAK and idx > 0:
        return LEVEL_ORDER[idx - 1], "error_streak"
    if clean_streak >= UPGRADE_STREAK and idx + 1 < len(LEVEL_ORDER):
        return LEVEL_ORDER[idx + 1], "clean_streak"
    return None


# ---------- 会话 ----------

async def create_session(
    session: AsyncSession,
    *,
    subject: str,
    level: str,
    voice_id: str | None,
    user=None,
) -> TutorSession:
    if level not in LEVELS:
        raise AppError(ErrorCode.PARAM_MISSING, f"未知难度档位：{level}（可选 {', '.join(LEVELS)}）")
    voices = await list_voices()
    voice = voice_id or (voices[0]["voice_id"] if voices else "v-neutral")
    if _find_voice(voice) is None:
        # 可能是克隆音色：必须属于本人且已就绪（克隆音色不共享）
        from app.modules.tutor import voices as voice_service

        try:
            row = await voice_service.get_voice_profile(
                session, voice, user_id=getattr(user, "user_id", None)
            )
        except AppError:
            raise AppError(ErrorCode.VOICE_UNAVAILABLE, f"音色不可用：{voice}") from None
        if row.status != "ready":
            raise AppError(
                ErrorCode.VOICE_UNAVAILABLE, f"克隆音色尚未就绪（当前状态：{row.status}）"
            )

    row = TutorSession(
        id=uuid.uuid4().hex,
        subject=subject,
        level=level,
        voice_id=voice,
        topic_index=0,
        turns_count=0,
        clean_streak=0,
        error_streak=0,
        auto_level=1,
        status="active",
    )
    session.add(row)
    await session.commit()
    await session.refresh(row)
    return row


async def get_session_row(session: AsyncSession, session_id: str) -> TutorSession:
    row = await session.get(TutorSession, session_id)
    if row is None:
        raise AppError(ErrorCode.NOT_FOUND, f"外教会话不存在：{session_id}", http_status=404)
    return row


def session_payload(row: TutorSession) -> dict[str, Any]:
    level = _level_of(row)
    return {
        "id": row.id,
        "subject": row.subject,
        "level": row.level,
        "level_name": level["name"],
        "voice_id": row.voice_id,
        "topic": _topic_of(row),
        "topic_index": row.topic_index,
        "topics": level["topics"],
        "turns_count": row.turns_count,
        "max_turns": MAX_TURNS,
        "status": row.status,
    }


async def switch_voice(session: AsyncSession, session_id: str, voice_id: str) -> TutorSession:
    """切换音色（即时生效）。克隆音色只允许本人使用。"""

    row = await get_session_row(session, session_id)
    if _find_voice(voice_id) is None:
        from app.modules.tutor import voices as voice_service

        try:
            profile = await voice_service.get_voice_profile(
                session, voice_id, user_id=row.student_id
            )
        except AppError:
            raise AppError(ErrorCode.VOICE_UNAVAILABLE, f"音色不可用：{voice_id}") from None
        if profile.status != "ready":
            raise AppError(
                ErrorCode.VOICE_UNAVAILABLE, f"克隆音色尚未就绪（当前状态：{profile.status}）"
            )
    row.voice_id = voice_id
    await session.commit()
    await session.refresh(row)
    return row


async def switch_level(session: AsyncSession, session_id: str, level: str) -> TutorSession:
    """手动切难度：切完锁定，不再自动升降。"""

    row = await get_session_row(session, session_id)
    if level not in LEVELS:
        raise AppError(ErrorCode.PARAM_MISSING, f"未知难度档位：{level}")
    if row.level != level:
        session.add(
            TutorLevelStat(
                session_id=row.id, from_level=row.level, to_level=level, reason="manual"
            )
        )
    row.level = level
    row.auto_level = 0
    row.topic_index = 0
    # 手动切换后清空自适应信号，避免重新开启自动时用旧数据立刻触发升降
    row.clean_streak = 0
    row.error_streak = 0
    await session.commit()
    await session.refresh(row)
    return row


async def finish_session(session: AsyncSession, session_id: str) -> TutorSession:
    """学生主动结束会话（结束后不可再发轮次）。"""

    row = await get_session_row(session, session_id)
    if row.status != "active":
        raise AppError(ErrorCode.PARAM_MISSING, "会话已结束")
    row.status = "finished"
    await session.commit()
    await session.refresh(row)
    return row


# ---------- 对话 ----------

def _system_prompt(level: dict[str, Any], topic: str, template) -> str:
    """外教系统提示词：难度与话题由模板变量带入（模板见 prompt_templates）。"""

    return template.render_system(
        level_name=level["name"],
        vocab=level["vocab"],
        max_sentence_words=level["max_sentence_words"],
        strictness=level["strictness"],
        topic=topic,
    )


def _rule_reply(level: dict[str, Any], topic: str) -> TurnModel:
    """规则版降级回复：只追问，不纠错（避免编造错误）。"""

    return TurnModel(
        reply=f"Could you tell me more about {topic}? Try to use {level['vocab']}.",
        corrections=[],
        topic_done=False,
        encourage="（本次为规则版回复，继续用英文说一说）",
    )


async def _history(session: AsyncSession, session_id: str) -> list[dict[str, str]]:
    stmt = (
        select(TutorTurn)
        .where(TutorTurn.session_id == session_id)
        .order_by(TutorTurn.idx.desc())
        .limit(HISTORY_TURNS)
    )
    rows = list((await session.execute(stmt)).scalars().all())
    rows.reverse()
    return [{"role": r.role, "content": r.text} for r in rows]


async def handle_turn(
    session: AsyncSession,
    session_id: str,
    *,
    text: str,
    audio_ref: str = "",
    provider_name: str | None = None,
    reply_sink: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    row = await get_session_row(session, session_id)
    if row.status != "active":
        raise AppError(ErrorCode.PARAM_MISSING, "会话已结束，请新建会话")
    if row.turns_count >= MAX_TURNS:
        row.status = "finished"
        await session.commit()
        raise AppError(ErrorCode.PARAM_MISSING, f"本次会话已达 {MAX_TURNS} 轮上限，请新建会话")

    # 1) 语音输入
    asr: ASRResult | None = None
    if not text.strip() and audio_ref:
        asr = await _asr().transcribe(audio_ref)
        if not asr.usable:
            raise AppError(
                ErrorCode.VOICE_UNAVAILABLE,
                asr.reason or "语音识别置信度不足，请改用文字输入",
            )
        text = asr.text

    # 2) 边界守卫（确定性规则，优先于模型）
    if not text.strip():
        raise AppError(ErrorCode.PARAM_MISSING, "请输入内容")
    if guard.too_long(text):
        raise AppError(ErrorCode.PARAM_MISSING, f"单轮输入不能超过 {guard.MAX_TURN_CHARS} 字")
    await screen_input(
        session,
        text=text,
        target_type="tutor_turn",
        target_id=row.id,
        task="tutor.turn",
        extra_patterns=get_config().tutor.blocked_patterns,
    )

    level = _level_of(row)
    topic = _topic_of(row)
    guard_note = ""

    # 3) 学科问题：直接转交，不调模型
    if guard.is_subject_question(text):
        reply = f"{guard.REDIRECT_REPLY}{topic}."
        model = TurnModel(reply=reply, corrections=[], topic_done=False, encourage="")
        guard_note = "subject_question"
        degraded = False
    else:
        template = await get_prompt(session, "tutor.turn")
        history = await _history(session, row.id)
        history_text = "".join(
            f"{'外教' if h['role'] == 'assistant' else '学生'}：{h['content']}\n" for h in history
        )
        orchestrator = make_orchestrator(session, user_id=row.student_id)
        async with ai_call(
            session,
            task="tutor.turn",
            target_type="tutor_turn",
            target_id=row.id,
            user_id=row.student_id,
        ):
            result = await orchestrator.run_structured(
                task="tutor.turn",
                messages=[
                    {"role": "system", "content": _system_prompt(level, topic, template)},
                    {
                        "role": "user",
                        "content": template.render_user(history=history_text, question=text),
                    },
                ],
                schema=TurnModel,
                json_schema=TURN_SCHEMA,
                prompt_version=template.version,
                tool_version=guard.TOOL_VERSION,
                provider_name=provider_name,
                max_attempts=2,
                fallback=lambda: _rule_reply(level, topic),
            )
        model = result.data
        degraded = result.degraded

    # 3.5) 回复分片推送（流式接口用；先答后纠错，纠错随最终响应一起给）
    if reply_sink is not None:
        for piece in _chunk_text(model.reply):
            reply_sink(piece)

    # 4) 语音合成
    tts: TTSResult = await _tts().synthesize(model.reply, voice_id=row.voice_id)

    # 5) 落库
    turn_idx = row.turns_count + 1
    session.add(
        TutorTurn(session_id=row.id, idx=turn_idx, role="user", text=text, audio_ref=audio_ref)
    )
    assistant_turn = TutorTurn(session_id=row.id, idx=turn_idx, role="assistant", text=model.reply)
    session.add(assistant_turn)
    await session.flush()

    for c in model.corrections:
        session.add(
            TutorCorrection(
                session_id=row.id,
                turn_id=assistant_turn.id,
                original=c.original,
                corrected=c.corrected,
                error_type=c.error_type,
                severity=c.severity,
                note=c.note,
            )
        )

    row.turns_count = turn_idx
    must_count = sum(1 for c in model.corrections if c.severity == "must")
    if not guard_note:
        # 被守卫拦截的轮次学生并没有真正练习，不计入难度信号
        row.clean_streak = 0 if model.corrections else row.clean_streak + 1
        row.error_streak = row.error_streak + 1 if must_count else 0

    # 6) 话题推进：模型判定聊够，或已聊满 TURNS_PER_TOPIC 轮
    if model.topic_done or turn_idx % TURNS_PER_TOPIC == 0:
        topics = level["topics"]
        if row.topic_index + 1 < len(topics):
            row.topic_index += 1

    # 7) 难度自适应（手动锁定后不再自动调整）
    if row.auto_level and not guard_note:
        decision = decide_level(
            row.level, error_streak=row.error_streak, clean_streak=row.clean_streak
        )
        if decision:
            new_level, reason = decision
            score = float(row.error_streak if reason == "error_streak" else row.clean_streak)
            session.add(
                TutorLevelStat(
                    session_id=row.id,
                    from_level=row.level,
                    to_level=new_level,
                    reason=reason,
                    score=score,
                )
            )
            row.level = new_level
            row.topic_index = 0
            row.clean_streak = 0
            row.error_streak = 0

    await session.commit()
    await session.refresh(row)

    return {
        "session_id": row.id,
        "turn_idx": turn_idx,
        "reply": model.reply,
        "follow_up": model.follow_up,
        "corrections": [c.model_dump() for c in model.corrections],
        "topic": _topic_of(row),
        "topic_index": row.topic_index,
        "level": row.level,
        "voice_id": row.voice_id,
        "audio_ref": tts.audio_ref,
        "degraded": degraded or tts.degraded,
        "degrade_reason": tts.reason if tts.degraded else "",
        "guard": guard_note,
        "tts_tool_version": tts.tool_version,
        "encourage": model.encourage,
    }
