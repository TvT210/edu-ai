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
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_config
from app.core.errors import AppError, ErrorCode
from app.modules.ai.service import make_recorder
from app.modules.tutor.models import TutorCorrection, TutorLevelStat, TutorSession, TutorTurn
from app.modules.tutor.schemas import (
    LEVEL_ORDER,
    LEVELS,
    MAX_TURNS,
    PROMPT_VERSION,
    TURNS_PER_TOPIC,
    TURN_SCHEMA,
    TurnModel,
)
from edagent.llm.base import ProviderError
from edagent.orchestrator import Orchestrator
from edagent.tools import guard
from edagent.tools.asr import ASRResult, NullASR
from edagent.tools.tts import NullTTS, TTSResult, VoiceProfile, default_voices

HISTORY_TURNS = 6
DOWNGRADE_STREAK = 2  # 连续 2 轮出现「必须改」纠错 → 降一档
UPGRADE_STREAK = 3  # 连续 3 轮没有任何纠错 → 升一档


# ---------- 音色与难度 ----------

def list_voices() -> list[dict[str, Any]]:
    cfg = get_config()
    voices: list[VoiceProfile] = cfg.tutor.voices or default_voices()
    return [
        {
            "voice_id": v.voice_id,
            "name": v.name,
            "gender": v.gender,
            "speed": v.speed,
            "pitch": v.pitch,
            "levels": v.levels,
            "description": v.description,
        }
        for v in voices
    ]


def _find_voice(voice_id: str) -> VoiceProfile | None:
    cfg = get_config()
    for v in cfg.tutor.voices or default_voices():
        if v.voice_id == voice_id:
            return v
    return None


def _tts():
    cfg = get_config()
    if cfg.tutor.voice_provider:
        # 具体实现由使用者按需接入；未接入时保持 Null，避免假装有音频
        return NullTTS()
    return NullTTS()


def _asr():
    return NullASR()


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
    session: AsyncSession, *, subject: str, level: str, voice_id: str | None
) -> TutorSession:
    if level not in LEVELS:
        raise AppError(ErrorCode.PARAM_MISSING, f"未知难度档位：{level}（可选 {', '.join(LEVELS)}）")
    voice = voice_id or (list_voices()[0]["voice_id"] if list_voices() else "v-neutral")
    if _find_voice(voice) is None:
        raise AppError(ErrorCode.VOICE_UNAVAILABLE, f"音色不可用：{voice}")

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
    row = await get_session_row(session, session_id)
    if _find_voice(voice_id) is None:
        raise AppError(ErrorCode.VOICE_UNAVAILABLE, f"音色不可用：{voice_id}")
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

def _system_prompt(level: dict[str, Any], topic: str) -> str:
    return (
        "你是中学英语口语陪练外教。"
        f"难度档位：{level['name']}（{level['vocab']}，每句不超过 {level['max_sentence_words']} 个词，"
        f"纠错严格度 {level['strictness']}）。"
        f"当前话题：{topic}。"
        "只做语言陪练：纠正表达、追问、推进话题；不给学科结论，不回答学科题目。"
        "回复用英文，纠错说明用中文。输出严格遵循给定 JSON 结构。"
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
    blocked = guard.blocked_hits(text, get_config().tutor.blocked_patterns)
    if blocked:
        raise AppError(ErrorCode.CONTENT_BLOCKED, "内容被安全策略拦截", data={"hits": blocked})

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
        orchestrator = Orchestrator(make_recorder(session))
        try:
            result = await orchestrator.run_structured(
                task="tutor.turn",
                messages=[
                    {"role": "system", "content": _system_prompt(level, topic)},
                    *await _history(session, row.id),
                    {"role": "user", "content": text},
                ],
                schema=TurnModel,
                json_schema=TURN_SCHEMA,
                prompt_version=PROMPT_VERSION,
                tool_version=guard.TOOL_VERSION,
                provider_name=provider_name,
                max_attempts=2,
                fallback=lambda: _rule_reply(level, topic),
            )
            model = result.data
            degraded = result.degraded
        except ProviderError as exc:
            raise AppError(ErrorCode.MODEL_UNAVAILABLE, str(exc), http_status=503) from exc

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
