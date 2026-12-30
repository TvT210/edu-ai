"""工具：语音识别（ASR）抽象。

未配置语音服务时使用 `NullASR`：返回空文本并标注 degraded，
由界面提示学生改用文字输入（不允许猜内容）。

HTTP 协议（A 自定义，任何服务实现即可接入）：
    POST {base_url}/asr
    body: {"audio_ref": str}
    响应: {"text": str, "confidence": float(0~1)}
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable

import httpx

TOOL_VERSION = "asr@1.1.0"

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


class HttpASR:
    """HTTP 语音识别实现（协议见模块说明）。

    识别失败/服务不可用一律降级（`degraded=True`），由上层转成 50002 提示改用文字输入——
    **不猜内容**，也不用"大概听清了"糊弄过去。
    """

    name = "http"

    def __init__(
        self,
        *,
        base_url: str,
        timeout: float = 30.0,
        api_key: str | None = None,
        reference: bool = False,
    ) -> None:
        """reference=True 表示接的是本地参考服务（回显），结果不可直接当作识别结果使用。"""

        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.api_key = api_key
        self.reference = reference

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    async def transcribe(self, audio_ref: str) -> ASRResult:
        payload = {"audio_ref": audio_ref}
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.post(
                    f"{self.base_url}/asr", headers=self._headers(), json=payload
                )
                resp.raise_for_status()
                data = resp.json()
        except httpx.HTTPError as exc:
            return ASRResult(degraded=True, reason=f"语音识别服务不可用：{exc}")
        except ValueError:
            return ASRResult(degraded=True, reason="语音识别服务返回的不是合法 JSON")

        text = str(data.get("text") or "")
        try:
            confidence = float(data.get("confidence", 0.0))
        except (TypeError, ValueError):
            confidence = 0.0

        if self.reference:
            return ASRResult(
                text=text,
                confidence=confidence,
                degraded=True,
                reason="本地参考语音服务（回显输入），不是真实识别结果，请改用文字输入",
            )
        return ASRResult(text=text, confidence=confidence)
