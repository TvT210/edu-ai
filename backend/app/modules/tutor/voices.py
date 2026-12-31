"""虚拟外教域：声音克隆（音色档案）。

规则（未成年人保护优先）：
1. 克隆前必须确认**已获授权**（本人声音或已获授权的素材），授权声明随档案留痕；
2. 克隆音色**只属于本人**，不随班级共享，别人即使知道 voice_id 也用不了；
3. 样本音频落盘在本地，可随时删除（删除即删样本文件）；
4. 没接入克隆服务时**不假装成功**：档案记为 failed 并写明原因，界面如实展示。
"""

from __future__ import annotations

import uuid
import wave
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import REPO_ROOT, get_config
from app.core.errors import AppError, ErrorCode
from app.modules.tutor.models import VoiceProfile
from edagent.tools.voice import HttpVoiceCloner

# 没有 WAV 头时按 16kHz 单声道 16bit（约 32KB/秒）粗估
_BYTES_PER_SECOND = 32000.0


def clone_dir() -> Path:
    """克隆样本音频目录。"""

    cfg = get_config()
    base = Path(cfg.storage.audio_dir)
    if not base.is_absolute():
        base = (REPO_ROOT / base).resolve()
    path = base / "clone_samples"
    path.mkdir(parents=True, exist_ok=True)
    return path


def sample_seconds(path: Path) -> float:
    """样本时长（WAV 读表头精确算，其他格式按大小粗估）。"""

    try:
        with wave.open(str(path), "rb") as wav:
            return wav.getnframes() / float(wav.getframerate())
    except Exception:  # noqa: BLE001
        try:
            return path.stat().st_size / _BYTES_PER_SECOND
        except OSError:
            return 0.0


def voice_cloner() -> HttpVoiceCloner | None:
    """按配置选克隆实现；未接入返回 None（不假装能克隆）。"""

    cfg = get_config()
    if (cfg.tutor.clone_provider or "").lower() == "http" and cfg.tutor.clone_base_url:
        return HttpVoiceCloner(
            base_url=cfg.tutor.clone_base_url,
            api_key=cfg.tutor.voice_token or None,
            reference=cfg.tutor.clone_reference,
        )
    return None


async def list_voice_profiles(session: AsyncSession, *, user_id: str) -> list[VoiceProfile]:
    stmt = (
        select(VoiceProfile)
        .where(VoiceProfile.user_id == user_id)
        .order_by(VoiceProfile.created_at.desc())
    )
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def get_voice_profile(
    session: AsyncSession, voice_id: str, *, user_id: str | None = None
) -> VoiceProfile:
    """按 **档案 id 或 voice_id** 取克隆音色。

    `user_id` 给了就限定归属（他人音色不可见不可用）。
    """

    stmt = select(VoiceProfile).where(
        (VoiceProfile.id == voice_id) | (VoiceProfile.voice_id == voice_id)
    )
    if user_id:
        stmt = stmt.where(VoiceProfile.user_id == user_id)
    row = (await session.execute(stmt)).scalars().first()
    if row is None:
        raise AppError(ErrorCode.NOT_FOUND, f"克隆音色不存在：{voice_id}", http_status=404)
    return row


def profile_payload(row: VoiceProfile) -> dict[str, Any]:
    return {
        "id": row.id,
        "voice_id": row.voice_id,
        "name": row.name,
        "status": row.status,
        "cloned": True,
        "owner": "self",
        "sample_seconds": row.sample_seconds,
        "provider": row.provider,
        "consent": bool(row.consent),
        "consent_note": row.consent_note,
        "prompt_text": row.prompt_text,
        "error": row.error,
        "created_at": row.created_at.isoformat() if row.created_at else "",
    }


async def clone_voice(
    session: AsyncSession,
    *,
    user_id: str,
    name: str,
    sample: bytes,
    filename: str,
    consent: bool,
    consent_note: str = "",
    prompt_text: str = "",
) -> dict[str, Any]:
    """上传样本 → 调克隆服务 → 落库（失败也落档，便于界面如实展示）。"""

    cfg = get_config()
    if not consent:
        raise AppError(
            ErrorCode.PARAM_MISSING,
            "克隆声音前必须确认已获授权（本人声音，或已获得授权的素材）",
            data={"consent_required": True},
        )
    if not sample:
        raise AppError(ErrorCode.PARAM_MISSING, "缺少声音样本文件")

    suffix = Path(filename or "sample.wav").suffix.lower() or ".wav"
    path = clone_dir() / f"{uuid.uuid4().hex}{suffix}"
    path.write_bytes(sample)

    seconds = sample_seconds(path)
    minimum = cfg.tutor.min_sample_seconds
    if minimum and seconds < minimum:
        path.unlink(missing_ok=True)
        raise AppError(
            ErrorCode.PARAM_MISSING,
            f"声音样本太短（约 {seconds:.1f} 秒，至少需要 {minimum:.0f} 秒）",
            data={"sample_seconds": round(seconds, 2), "min_sample_seconds": minimum},
        )

    cloner = voice_cloner()
    if cloner is None:
        row = VoiceProfile(
            id=uuid.uuid4().hex,
            user_id=user_id,
            name=name,
            voice_id="",
            source_ref=str(path),
            sample_seconds=round(seconds, 2),
            status="failed",
            provider="",
            consent=1,
            consent_note=consent_note,
            error="未配置声音克隆服务（tutor.clone_provider）",
        )
        session.add(row)
        await session.commit()
        await session.refresh(row)
        return {
            **profile_payload(row),
            "degraded": True,
            "reason": "未配置声音克隆服务，本次没有生成可用音色",
        }

    result = await cloner.clone(
        sample_ref=str(path), name=name, prompt_text=prompt_text
    )
    row = VoiceProfile(
        id=uuid.uuid4().hex,
        user_id=user_id,
        name=name,
        voice_id=result.voice_id,
        source_ref=str(path),
        prompt_text=prompt_text,
        sample_seconds=round(result.seconds or seconds, 2),
        status=result.status,
        provider=cloner.name,
        consent=1,
        consent_note=consent_note,
        error=result.error,
    )
    session.add(row)
    await session.commit()
    await session.refresh(row)
    return {**profile_payload(row), "degraded": result.degraded, "reason": result.reason}


async def delete_voice_profile(session: AsyncSession, voice_id: str, *, user) -> dict[str, Any]:
    """删除克隆音色（连同样本文件）。只有本人或教师能删。"""

    row = await get_voice_profile(session, voice_id)
    if row.user_id != user.user_id and not user.can_manage:
        raise AppError(
            ErrorCode.FORBIDDEN, "只有本人或教师可以删除这个克隆音色", http_status=403
        )
    try:
        Path(row.source_ref).unlink(missing_ok=True)
    except OSError:
        pass
    await session.delete(row)
    await session.commit()
    return {"id": voice_id, "deleted": True, "deleted_at": datetime.now(timezone.utc).isoformat()}
