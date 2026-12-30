"""工具：语音合成（TTS）抽象。

**不绑定厂商**：具体实现由 `config.yaml` 的 `tutor.voice_provider` 指定；
未配置时使用 `NullTTS`——只回文本并标注 degraded，界面据此降级为纯文本对话。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable

TOOL_VERSION = "tts@1.0.0"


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
