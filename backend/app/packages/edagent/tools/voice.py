"""工具：声音克隆（voice cloning）客户端。

**不绑定厂商**：按 A 自定义的 HTTP 协议调用任何自建/接入的语音服务：

    POST {base_url}/voices/clone
    body: {"sample_ref": "<样本音频引用>", "name": "...", "voice_id": "...", "prompt_text": "..."}
    响应: {"voice_id": "...", "status": "ready|pending|failed", "seconds": 4.2, "error": ""}

克隆完成后，这个 `voice_id` 就可以直接用在 `POST {base_url}/tts` 上合成语音。

未配置语音服务时**不假装成功**：返回 `status=failed` 并写明原因，由上层如实展示。
"""

from __future__ import annotations

from dataclasses import dataclass

import httpx

TOOL_VERSION = "voice_clone@1.0.0"


@dataclass(slots=True)
class CloneResult:
    """一次克隆的结果。"""

    voice_id: str = ""
    status: str = "failed"  # ready | pending | failed
    seconds: float = 0.0
    error: str = ""
    degraded: bool = False
    reason: str = ""
    tool_version: str = TOOL_VERSION


class HttpVoiceCloner:
    """HTTP 声音克隆实现（协议见模块说明）。"""

    name = "http"

    def __init__(
        self,
        *,
        base_url: str,
        timeout: float = 120.0,
        api_key: str | None = None,
        reference: bool = False,
    ) -> None:
        """reference=True：接的是本地参考服务（不做真实克隆），结果要在界面上标注。"""

        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.api_key = api_key
        self.reference = reference

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    async def clone(
        self,
        *,
        sample_ref: str,
        name: str,
        voice_id: str = "",
        prompt_text: str = "",
    ) -> CloneResult:
        """prompt_text：样本音频的转写文本，传给引擎做"参考音频+文本"的克隆。"""

        payload = {
            "sample_ref": sample_ref,
            "name": name,
            "voice_id": voice_id,
            "prompt_text": prompt_text,
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.post(
                    f"{self.base_url}/voices/clone", headers=self._headers(), json=payload
                )
                resp.raise_for_status()
                data = resp.json()
        except httpx.HTTPError as exc:
            return CloneResult(
                status="failed",
                error=str(exc),
                degraded=True,
                reason=f"声音克隆服务不可用：{exc}",
            )
        except ValueError:
            return CloneResult(
                status="failed",
                error="声音克隆服务返回的不是合法 JSON",
                degraded=True,
                reason="声音克隆服务返回的不是合法 JSON",
            )

        status = str(data.get("status") or "failed")
        try:
            seconds = float(data.get("seconds", 0.0))
        except (TypeError, ValueError):
            seconds = 0.0
        error = str(data.get("error") or "")
        reason = ""
        if self.reference:
            reason = "本地参考语音服务（未做真实声音克隆），仅用于验证链路"
        if status == "failed" and not reason:
            reason = error or "声音克隆失败"
        return CloneResult(
            voice_id=str(data.get("voice_id") or ""),
            status=status,
            seconds=seconds,
            error=error,
            degraded=self.reference or status == "failed",
            reason=reason,
        )
