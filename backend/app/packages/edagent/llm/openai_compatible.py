"""兼容 OpenAI 协议的自定义接口 Provider。

只要目标接口遵循 `POST {base_url}/chat/completions` 的请求/响应格式，
就可以接入；密钥为空时不发 Authorization 头（本地自建服务常见）。
"""

from __future__ import annotations

import json
import re
from collections.abc import AsyncIterator
from typing import Any

import httpx

from edagent.llm.base import Message, ProviderError, QuotaError


class OpenAICompatibleProvider:
    """OpenAI 兼容协议 Provider。"""

    def __init__(
        self,
        *,
        name: str,
        base_url: str,
        model: str,
        api_key: str | None = None,
        timeout: float = 60.0,
        temperature: float = 0.2,
        max_tokens: int | None = None,
        options: dict[str, Any] | None = None,
    ) -> None:
        self.name = name
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key
        self.timeout = timeout
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.options = options or {}

    # ---------- 内部 ----------
    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def _payload(
        self,
        messages: list[Message],
        *,
        json_schema: dict | None,
        temperature: float | None,
        stream: bool,
        response_format: str = "json_schema",
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": self.temperature if temperature is None else temperature,
            "stream": stream,
        }
        if self.max_tokens:
            payload["max_tokens"] = self.max_tokens
        if json_schema:
            if response_format == "json_schema":
                payload["response_format"] = {
                    "type": "json_schema",
                    "json_schema": {"name": "response", "schema": json_schema, "strict": True},
                }
            else:
                # 有些兼容实现不认 json_schema，退一步只要"输出 JSON 对象"
                payload["response_format"] = {"type": "json_object"}
        payload.update(self.options)
        return payload

    async def _post(self, payload: dict[str, Any]) -> dict[str, Any]:
        url = f"{self.base_url}/chat/completions"
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.post(url, headers=self._headers(), json=payload)
                resp.raise_for_status()
                return resp.json()
        except httpx.HTTPStatusError as exc:
            detail = exc.response.text[:200]
            if exc.response.status_code == 429:
                # 配额 / 限流：重试没有意义，直接抛 QuotaError 让上层快速失败
                raise QuotaError(
                    f"Provider[{self.name}] 额度不足（429）：{detail}"
                ) from exc
            raise ProviderError(
                f"Provider[{self.name}] 返回 {exc.response.status_code}：{detail}"
            ) from exc
        except httpx.HTTPError as exc:
            raise ProviderError(f"Provider[{self.name}] 调用失败：{exc}") from exc
        except json.JSONDecodeError as exc:
            raise ProviderError(f"Provider[{self.name}] 返回非 JSON 内容") from exc

    @staticmethod
    def _extract_text(data: dict[str, Any]) -> str:
        try:
            return data["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderError("Provider 返回结构不符合 OpenAI 协议") from exc

    @staticmethod
    def _strip_reasoning(text: str) -> str:
        """去掉思考标签。

        部分推理模型（MiniMax M2 系列）会把 `<think>…</think>` 直接放进 content，
        不剥掉的话上层按 JSON 解析会直接失败。剥完仍是原文，不影响模型语义。
        """

        if "<think>" not in text and "</think>" not in text:
            return text
        cleaned = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
        cleaned = re.sub(r"<think>.*$", "", cleaned, flags=re.S)
        return cleaned.strip()

    # ---------- 协议实现 ----------
    async def complete(
        self,
        messages: list[Message],
        *,
        json_schema: dict | None = None,
        temperature: float | None = None,
    ) -> str:
        payload = self._payload(messages, json_schema=json_schema, temperature=temperature, stream=False)
        try:
            data = await self._post(payload)
        except ProviderError:
            if not json_schema:
                raise
            # 服务端不认 json_schema 时退回 json_object 再试一次
            payload = self._payload(
                messages,
                json_schema=json_schema,
                temperature=temperature,
                stream=False,
                response_format="json_object",
            )
            data = await self._post(payload)
        return self._strip_reasoning(self._extract_text(data))

    async def stream(
        self,
        messages: list[Message],
        *,
        temperature: float | None = None,
    ) -> AsyncIterator[str]:
        payload = self._payload(messages, json_schema=None, temperature=temperature, stream=True)
        url = f"{self.base_url}/chat/completions"
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                async with client.stream(
                    "POST", url, headers=self._headers(), json=payload
                ) as resp:
                    resp.raise_for_status()
                    async for line in resp.aiter_lines():
                        if not line or not line.startswith("data:"):
                            continue
                        data = line[len("data:") :].strip()
                        if data == "[DONE]":
                            break
                        try:
                            chunk = json.loads(data)
                        except json.JSONDecodeError:
                            continue
                        for choice in chunk.get("choices", []):
                            piece = (choice.get("delta") or {}).get("content")
                            if piece:
                                yield piece
        except httpx.HTTPError as exc:
            raise ProviderError(f"Provider[{self.name}] 流式调用失败：{exc}") from exc
