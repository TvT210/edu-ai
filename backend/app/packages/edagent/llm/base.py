"""大模型接入抽象。

**不绑定任何厂商**：协议、地址、模型名、密钥全部来自 config.yaml。
- `OpenAICompatibleProvider`：任何兼容 OpenAI 协议的接口（自建网关、内网服务、
  第三方聚合接口）都能接入，只需填写 base_url / model / api_key。
- `MockProvider`：离线自测与单测使用，返回确定性结果，不发网络请求。
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any, Protocol, runtime_checkable

#: 一条消息。`content` 一般是字符串；**多模态**时可以是 OpenAI 兼容的内容片段数组
#: （如 `[{"type":"text",...},{"type":"image_url","image_url":{"url":"data:..."}}]`）。
Message = dict[str, Any]


class ProviderError(RuntimeError):
    """Provider 调用失败（超时、连接失败、返回非法结构）。"""


class QuotaError(ProviderError):
    """配额 / 额度耗尽（429）。

    这类错误**重试没有意义**（再调一次还是 429），编排层要直接失败并把原因透出，
    否则一次批改会白白耗掉两轮调用时间。
    """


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
