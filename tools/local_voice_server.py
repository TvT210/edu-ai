"""本地参考语音服务（A 自定义 HTTP 协议，不绑定厂商）。

用途：把"真实 HTTP 语音链路"也验证一遍——
TTS 返回**真实可播放的 WAV**（占位提示音），ASR 回显输入并标注置信度。

协议（与 `edagent/tools/tts.py`、`asr.py` 一致）：
    POST /v1/tts  {"text": str, "voice_id": str, "speed": float}
        → 二进制 audio/wav（或 JSON {"audio_ref": "..."}）
    POST /v1/asr  {"audio_ref": str}
        → {"text": str, "confidence": float}

重要：这是**参考服务**，不是真实识别/合成——
配置里请把 `tutor.tts_reference` / `tutor.asr_reference` 打开，
这样接口会在响应里明确标注"占位音频 / 回显输入"，不会让人误以为是真识别。

用法（用后端虚拟环境跑）：
    backend\\.venv\\Scripts\\python.exe tools/local_voice_server.py --port 8030

config.yaml：
    tutor:
      voice_provider: http
      voice_base_url: http://127.0.0.1:8030/v1
      tts_reference: true
      asr_provider: http
      asr_base_url: http://127.0.0.1:8030/v1
      asr_reference: true
"""

from __future__ import annotations

import argparse
import hashlib
import io
import math
import wave
from array import array

from fastapi import FastAPI
from fastapi.responses import Response
from pydantic import BaseModel

app = FastAPI(title="本地参考语音服务")

VOICE_FREQ = {"v-neutral": 220.0, "v-slow": 180.0, "v-native": 260.0, "v-female": 300.0}
SAMPLE_RATE = 16000


class TTSRequest(BaseModel):
    text: str = ""
    voice_id: str = "v-neutral"
    speed: float = 1.0


class ASRRequest(BaseModel):
    audio_ref: str = ""


class CloneRequest(BaseModel):
    sample_ref: str = ""
    name: str = ""
    voice_id: str = ""


def synth_wav(text: str, voice_id: str, speed: float) -> bytes:
    """按文本长度生成一段占位提示音（真实 WAV，可播放）。"""

    freq = VOICE_FREQ.get(voice_id, 220.0)
    duration = max(0.4, min(4.0, len(text) * 0.06 / max(speed, 0.1)))
    count = int(SAMPLE_RATE * duration)
    samples = array(
        "h", (int(11000 * math.sin(2 * math.pi * freq * i / SAMPLE_RATE)) for i in range(count))
    )
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(SAMPLE_RATE)
        wav.writeframes(samples.tobytes())
    return buffer.getvalue()


@app.get("/health")
async def health():
    return {"status": "up", "service": "local-reference-voice", "reference": True}


@app.post("/v1/tts")
async def tts(req: TTSRequest):
    audio = synth_wav(req.text, req.voice_id, req.speed)
    return Response(
        content=audio,
        media_type="audio/wav",
        headers={"X-Voice-Provider": "local-reference", "X-Reference-Only": "true"},
    )


@app.post("/v1/asr")
async def asr(req: ASRRequest):
    """回显输入内容并给出置信度——这是参考服务，不是真实识别。"""

    text = req.audio_ref.strip()
    return {
        "text": text,
        "confidence": 0.95 if text else 0.0,
        "provider": "local-reference",
        "reference": True,
    }


@app.post("/v1/voices/clone")
async def clone_voice(req: CloneRequest):
    """参考实现：**不做真实声音克隆**，只按样本引用生成一个音色 id。

    真实克隆要接入支持 voice cloning 的模型服务；这里只用于验证
    "上传样本 → 克隆 → 用克隆音色合成" 这条链路是通的。
    """

    digest = hashlib.sha1((req.sample_ref or req.name).encode("utf-8")).hexdigest()[:10]
    voice_id = req.voice_id or f"v-clone-{digest}"
    return {
        "voice_id": voice_id,
        "status": "ready",
        "seconds": round(len(req.sample_ref or "") / 400.0, 2),
        "provider": "local-reference",
        "reference": True,
        "error": "",
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8030)
    parser.add_argument("--host", default="127.0.0.1")
    args = parser.parse_args()

    import uvicorn

    print(f"本地参考语音服务：http://{args.host}:{args.port}/v1（占位音频 / 回显识别）")
    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
