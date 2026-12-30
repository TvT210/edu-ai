"""大模型接入抽象。

**不绑定任何厂商**：协议、地址、模型名、密钥全部来自 config.yaml。
- `OpenAICompatibleProvider`：任何兼容 OpenAI 协议的接口（自建网关、内网服务、
  第三方聚合接口）都能接入，只需填写 base_url / model / api_key。
- `MockProvider`：离线自测与单测使用，返回确定性结果，不发网络请求。
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Protocol, runtime_checkable

Message = dict[str, str]


class ProviderError(RuntimeError):
    """Provider 调用失败（超时、连接失败、返回非法结构）。"""


@runtime_checkable
class LLMProvider(Protocol):
    """大模型 Provider 协议。"""

    name: str
    model: str

    async def complete(
        self,
        messages: list[Message],
        *,
        json_schema: dict | None = None,
        temperature: float | None = None,
    ) -> str:
        """一次性返回文本；给 json_schema 时必须返回符合该 schema 的 JSON 字符串。"""

    def stream(
        self,
        messages: list[Message],
        *,
        temperature: float | None = None,
    ) -> AsyncIterator[str]:
        """增量返回文本片段。"""


SYSTEM_PROMPT_ANALYST = (
    "你是一名中学学习资料分析助手。只依据用户提供的原文作答，"
    "不臆造事实；输出严格遵循给定 JSON 结构。"
)
