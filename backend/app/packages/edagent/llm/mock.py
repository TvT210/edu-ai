"""离线 Mock Provider：不发网络请求，返回确定性结果。

用途：本地开发无模型接口时的自测、单元测试、演示数据生成。
注意：Mock 结果**不是真实 AI 能力**，入库记录里 provider 名会带 `mock` 前缀，
避免与真实模型结果混淆。
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any

from edagent.llm.base import Message


def mock_value(schema: dict[str, Any]) -> Any:
    """按 JSON Schema 生成最小可用的示例值。

    被 `tools/local_model_server.py` 复用：本地参考服务按同一套规则造数据，
    保证"真实 HTTP 调用 + 结构化校验"这条链路能跑通。
    """

    schema = schema or {}
    if "enum" in schema:
        return schema["enum"][0]
    kind = schema.get("type")
    if isinstance(kind, list):
        kind = kind[0] if kind else "string"
    if kind == "object":
        return {k: mock_value(v) for k, v in (schema.get("properties") or {}).items()}
    if kind == "array":
        item = schema.get("items") or {"type": "string"}
        return [mock_value(item)]
    if kind == "integer":
        return 0
    if kind == "number":
        return 0.0
    if kind == "boolean":
        return False
    return "mock"


# 兼容旧名（内部曾用下划线前缀）
_mock_value = mock_value


class MockProvider:
    """确定性假模型。"""

    def __init__(self, *, name: str = "mock", model: str = "mock-echo") -> None:
        self.name = name
        self.model = model

    async def complete(
        self,
        messages: list[Message],
        *,
        json_schema: dict | None = None,
        temperature: float | None = None,
    ) -> str:
        if json_schema:
            return json.dumps(mock_value(json_schema), ensure_ascii=False)
        last = messages[-1]["content"] if messages else ""
        return f"[mock:{self.model}] {last[:200]}"

    async def stream(
        self,
        messages: list[Message],
        *,
        temperature: float | None = None,
    ) -> AsyncIterator[str]:
        text = await self.complete(messages)
        for i in range(0, len(text), 16):
            yield text[i : i + 16]
