"""智能体 SDK：AI 编排层 + 标准化工具箱。

- `edagent.llm`：大模型接入抽象（不绑定厂商）
- `edagent.tools`：确定性工具（分块、检索、判分、组卷、绘图指令、导出）
"""

from edagent.llm.base import LLMProvider, Message, ProviderError

__all__ = ["LLMProvider", "Message", "ProviderError"]
