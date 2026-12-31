"""CosyVoice 适配器：把我们的语音协议（契约 §7）翻译成 CosyVoice 的 FastAPI 服务端接口。

为什么需要适配器：业务后端只认**我们自己的协议**，不认任何厂商接口。
换引擎只换适配器，业务代码一行不用改。

我们这一侧（业务后端调用）：
    POST /v1/tts            {"text","voice_id","speed"}                       → audio/wav
    POST /v1/voices/clone   {"sample_ref","name","voice_id","prompt_text"}    → {"voice_id","status","seconds","error"}
    POST /v1/asr            {"audio_ref"}                                     → {"text","confidence"}
    GET  /health

CosyVoice 那一侧（`runtime/python/fastapi/server.py`，已核对真实接口）：
    POST /inference_zero_shot      Form: tts_text, prompt_text, prompt_wav      → 流式**裸 int16 PCM**
    POST /inference_cross_lingual  Form: tts_text, prompt_wav                  → 流式**裸 int16 PCM**
    POST /inference_sft            Form: tts_text, spk_id                      → 流式**裸 int16 PCM**

关键细节：
- CosyVoice 返回的是裸 PCM（没有 WAV 头），本适配器按 `COSYVOICE_SAMPLE_RATE` 包成 WAV 再返回，
  否则业务侧落盘的 .wav 播放器放不出来；
- 克隆 = 把样本存下来并登记；合成时把样本作为 `prompt_wav` 传过去（有转写文本走 zero_shot，
  没有就走 cross_lingual）；
- 找不到样本也不含糊：直接 503，让业务侧如实降级，而不是拿默认音色糊弄。

启动（在 GPU 机器上，CosyVoice 服务已起的前提下）：
    set COSYVOICE_BASE_URL=http://127.0.0.1:50000
    set COSYVOICE_SAMPLE_RATE=22050      # 300M→22050，CosyVoice2/3.0→24000（按模型卡核对）
    set VOICE_STORE_DIR=./data/voice_adapter
    python tools/voice_adapter_cosyvoice.py --port 8040
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import shutil
import wave
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

UPSTREAM = os.environ.get("COSYVOICE_BASE_URL", "http://127.0.0.1:50000").rstrip("/")
SAMPLE_RATE = int(os.environ.get("COSYVOICE_SAMPLE_RATE", "22050"))
STORE_DIR = Path(os.environ.get("VOICE_STORE_DIR", "./data/voice_adapter"))
DEFAULT_PROMPT_WAV = os.environ.get("DEFAULT_PROMPT_WAV", "")
ASR_BASE_URL = os.environ.get("ASR_BASE_URL", "").rstrip("/")
TIMEOUT = float(os.environ.get("COSYVOICE_TIMEOUT", "120"))

REGISTRY = STORE_DIR / "voices.json"

app = FastAPI(title="CosyVoice 语音适配器（实现 edu-ai 语音协议）")


# ---------- 样本登记 ----------

def _load() -> dict[str, Any]:
    if REGISTRY.exists():
        try:
            return json.loads(REGISTRY.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return {}
    return {}


def _save(data: dict[str, Any]) -> None:
    STORE_DIR.mkdir(parents=True, exist_ok=True)
    REGISTRY.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _seconds(path: Path) -> float:
    try:
        with wave.open(str(path), "rb") as wav:
            return wav.getnframes() / float(wav.getframerate())
    except Exception:  # noqa: BLE001
        try:
            return path.stat().st_size / 32000.0
        except OSError:
            return 0.0


def _pcm_to_wav(pcm: bytes) -> bytes:
    """把 CosyVoice 返回的裸 int16 PCM 包成 WAV。"""

    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)  # int16
        wav.setframerate(SAMPLE_RATE)
        wav.writeframes(pcm)
    return buffer.getvalue()


# ---------- 请求模型 ----------

class TTSRequest(BaseModel):
    text: str
    voice_id: str = ""
    speed: float = 1.0


class CloneRequest(BaseModel):
    sample_ref: str
    name: str = ""
    voice_id: str = ""
    prompt_text: str = Field(
        default="", description="样本音频的转写文本；有它就走 zero_shot，克隆相似度更好"
    )


class ASRRequest(BaseModel):
    audio_ref: str = ""


# ---------- 接口 ----------

@app.get("/health")
async def health():
    data = _load()
    return {
        "status": "up",
        "engine": "cosyvoice",
        "upstream": UPSTREAM,
        "sample_rate": SAMPLE_RATE,
        "cloned_voices": len(data),
        "asr": ASR_BASE_URL or "未接入",
    }


@app.post("/v1/voices/clone")
async def clone_voice(req: CloneRequest):
    """登记一个克隆音色：样本存到本目录，之后按 voice_id 找到它。"""

    source = Path(req.sample_ref)
    if not source.exists():
        return {
            "voice_id": "",
            "status": "failed",
            "seconds": 0.0,
            "error": f"样本文件不存在：{req.sample_ref}",
            "engine": "cosyvoice",
        }

    STORE_DIR.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha1(str(source).encode("utf-8")).hexdigest()[:10]
    voice_id = req.voice_id or f"v-clone-{digest}"
    target = STORE_DIR / f"{voice_id}{source.suffix or '.wav'}"
    if source.resolve() != target.resolve():
        shutil.copy2(source, target)

    seconds = round(_seconds(target), 2)
    data = _load()
    data[voice_id] = {
        "sample": str(target),
        "prompt_text": req.prompt_text,
        "name": req.name,
        "seconds": seconds,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    _save(data)

    return {
        "voice_id": voice_id,
        "status": "ready",
        "seconds": seconds,
        "error": "",
        "engine": "cosyvoice",
        "mode": "zero_shot" if req.prompt_text else "cross_lingual",
    }


@app.post("/v1/tts")
async def tts(req: TTSRequest):
    """合成：有样本转写 → zero_shot；没有 → cross_lingual；找不到样本 → 503。"""

    data = _load()
    entry = data.get(req.voice_id)
    sample_path = entry["sample"] if entry else DEFAULT_PROMPT_WAV
    if not sample_path or not Path(sample_path).exists():
        raise HTTPException(
            status_code=503,
            detail=(
                f"音色 {req.voice_id or '(未指定)'} 没有参考音频：CosyVoice 需要 prompt_wav 或已注册 spk_id。"
                "请先克隆音色，或配置 DEFAULT_PROMPT_WAV。"
            ),
        )

    prompt_text = (entry or {}).get("prompt_text", "")
    if prompt_text:
        url = f"{UPSTREAM}/inference_zero_shot"
        form = {"tts_text": req.text, "prompt_text": prompt_text}
    else:
        url = f"{UPSTREAM}/inference_cross_lingual"
        form = {"tts_text": req.text}

    # speed 参数 CosyVoice 这两个接口不暴露，这里如实忽略（不假装支持）
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            with open(sample_path, "rb") as sample_file:
                resp = await client.post(
                    url,
                    data=form,
                    files={"prompt_wav": (Path(sample_path).name, sample_file, "application/octet-stream")},
                )
            resp.raise_for_status()
            pcm = resp.content
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"CosyVoice 调用失败：{exc}") from exc

    if not pcm:
        raise HTTPException(status_code=502, detail="CosyVoice 返回了空音频")

    return Response(
        content=_pcm_to_wav(pcm),
        media_type="audio/wav",
        headers={"X-Voice-Engine": "cosyvoice", "X-Voice-Mode": "zero_shot" if prompt_text else "cross_lingual"},
    )


@app.post("/v1/asr")
async def asr(req: ASRRequest):
    """语音识别：未配置 ASR 上游时明确降级（业务侧会转成"请改用文字输入"）。"""

    if not ASR_BASE_URL:
        return {"text": "", "confidence": 0.0, "degraded": True, "reason": "未配置 ASR 上游（ASR_BASE_URL）"}
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            resp = await client.post(f"{ASR_BASE_URL}/v1/asr", json={"audio_ref": req.audio_ref})
            resp.raise_for_status()
            return resp.json()
    except httpx.HTTPError as exc:
        return {"text": "", "confidence": 0.0, "degraded": True, "reason": f"ASR 上游不可用：{exc}"}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8040)
    parser.add_argument("--host", default="127.0.0.1")
    args = parser.parse_args()

    import uvicorn

    print(f"CosyVoice 适配器：http://{args.host}:{args.port}/v1 → 上游 {UPSTREAM}")
    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
