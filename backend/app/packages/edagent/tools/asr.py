"""工具：语音识别（ASR）抽象。

未配置语音服务时使用 `NullASR`：返回空文本并标注 degraded，
由界面提示学生改用文字输入（不允许猜内容）。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable

TOOL_VERSION = "asr@1.0.0"

LOW_CONFIDENCE = 0.6


@dataclass(slots=True)
class ASRResult:
    text: str = ""
    confidence: float = 0.0
    degraded: bool = False
    reason: str = ""
    tool_version: str = TOOL_VERSION

    @property
    def usable(self) -> bool:
        """置信度太低时不直接采用，转手动输入。"""

        return bool(self.text) and not self.degraded and self.confidence >= LOW_CONFIDENCE


@runtime_checkable
class ASRProvider(Protocol):
    name: str

    async def transcribe(self, audio_ref: str) -> ASRResult: ...


class NullASR:
    """未配置语音服务时的兜底实现。"""

    name = "null"

    async def transcribe(self, audio_ref: str) -> ASRResult:
        return ASRResult(text="", confidence=0.0, degraded=True, reason="未配置语音识别服务，请改用文字输入")
