"""标准化工具箱：确定性处理单元。

每个工具声明 name / version / input_schema / output_schema，
并随业务记录留痕。工具优先于模型——能用确定性代码做对的事，
不让大模型自由生成。
"""

from __future__ import annotations

from edagent.tools.chunker import TOOL_VERSION as CHUNKER_VERSION
from edagent.tools.chunker import split_blocks
from edagent.tools.retriever import TOOL_VERSION as RETRIEVER_VERSION
from edagent.tools.retriever import search_blocks

__all__ = [
    "split_blocks",
    "search_blocks",
    "CHUNKER_VERSION",
    "RETRIEVER_VERSION",
]
