"""工具：语音合成（TTS）抽象。

**不绑定厂商**：具体实现由 `config.yaml` 的 `tutor.voice_provider` 指定；
未配置时使用 `NullTTS`——只回文本并标注 degraded，界面据此降级为纯文本对话。

HTTP 协议（A 自定义，任何服务实现即可接入）：
    POST {base_url}/tts
    body: {"text": str, "voice_id": str, "speed": float}
    响应二选一：
      1) 二进制音频（Content-Type: audio/wav）——本工具存到本地并返回 `audio_ref`；
      2) JSON {"audio_ref": "https://..."} —— 直接用服务给的引用。
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol, runtime_checkable

import httpx

TOOL_VERSION = "tts@1.1.0"


@dataclass(slots=True)
class VoiceProfile:
    """音色条目（抽象描述，实际音色由 TTS 服务决定）。"""

    voice_id: str
    name: str
    gender: str = "neutral"
    speed: float = 1.0
    pitch: float = 1.0
    levels: list[str] = field(default_factory=list)
    description: str = ""


@dataclass(slots=True)
class TTSResult:
    audio_ref: str | None = None
    degraded: bool = False
    reason: str = ""
    tool_version: str = TOOL_VERSION


@runtime_checkable
class TTSProvider(Protocol):
    name: str

    async def synthesize(self, text: str, *, voice_id: str, speed: float = 1.0) -> TTSResult: ...


class NullTTS:
    """未配置语音服务时的兜底实现：不合成音频，明确标注降级。"""

    name = "null"

    async def synthesize(self, text: str, *, voice_id: str, speed: float = 1.0) -> TTSResult:
        return TTSResult(audio_ref=None, degraded=True, reason="未配置语音服务，本次以文本返回")


class HttpTTS:
    """HTTP 语音合成实现（协议见模块说明）。

    服务不可用时**降级而不是报错**：外教对话照常进行，界面标注降级原因。
    """

    name = "http"

    def __init__(
        self,
        *,
        base_url: str,
        timeout: float = 30.0,
        api_key: str | None = None,
        save_dir: str | Path | None = None,
        reference: bool = False,
    ) -> None:
        """reference=True 表示接的是本地参考服务（回显/占位音频），要在响应里标注出来。"""

        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.api_key = api_key
        self.save_dir = Path(save_dir) if save_dir else None
        self.reference = reference

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    async def synthesize(self, text: str, *, voice_id: str, speed: float = 1.0) -> TTSResult:
        payload = {"text": text, "voice_id": voice_id, "speed": speed}
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.post(
                    f"{self.base_url}/tts", headers=self._headers(), json=payload
                )
                resp.raise_for_status()
        except httpx.HTTPError as exc:
            return TTSResult(degraded=True, reason=f"语音合成服务不可用：{exc}")

        note = "本地参考语音服务（占位音频），非真实合成" if self.reference else ""

        content_type = resp.headers.get("content-type", "")
        if content_type.startswith("application/json"):
            try:
                data = resp.json()
            except ValueError:
                return TTSResult(degraded=True, reason="语音服务返回的不是合法 JSON")
            audio_ref = str(data.get("audio_ref") or "")
            if not audio_ref:
                return TTSResult(degraded=True, reason="语音服务未返回音频引用")
            return TTSResult(audio_ref=audio_ref, degraded=self.reference, reason=note)

        # 二进制音频：落盘后返回可播放的引用
        if self.save_dir is None:
            return TTSResult(degraded=True, reason="未配置音频落盘目录")
        self.save_dir.mkdir(parents=True, exist_ok=True)
        name = f"{uuid.uuid4().hex}.wav"
        (self.save_dir / name).write_bytes(resp.content)
        return TTSResult(audio_ref=f"audio/{name}", degraded=self.reference, reason=note)


def default_voices() -> list[VoiceProfile]:
    """内置的抽象音色表（不含任何厂商音色 ID）。"""

    return [
        VoiceProfile(
            voice_id="v-neutral",
            name="标准女声",
            gender="female",
            speed=1.0,
            levels=["basic", "zhongkao", "gaokao"],
            description="清晰平稳，适合初次开口",
        ),
        VoiceProfile(
            voice_id="v-slow",
            name="慢速男声",
            gender="male",
            speed=0.85,
            levels=["basic"],
            description="语速慢、吐字重，适合基础档",
        ),
        VoiceProfile(
            voice_id="v-native",
            name="地道英音",
            gender="female",
            speed=1.05,
            levels=["zhongkao", "gaokao"],
            description="连读自然，适合进阶档",
        ),
    ]
