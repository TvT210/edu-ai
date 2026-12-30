"""工具：对话边界守卫（确定性规则，优先于模型）。

职责：
1. **学科问题拦截**：虚拟外教只做语言陪练，学科问题一律转交作业批改链路；
2. **长度与空输入**：超长或空文本直接拒绝，不浪费模型调用；
3. **内容安全**：按配置的模式命中即拦截（模式由使用者配置，不内置词库）。
"""

from __future__ import annotations

import re

TOOL_VERSION = "guard@1.0.0"

MAX_TURN_CHARS = 400

SUBJECT_KEYWORDS = (
    "数学",
    "物理",
    "化学",
    "生物",
    "历史",
    "地理",
    "政治",
    "函数",
    "方程",
    "几何",
    "公式",
    "解题",
    "这道题",
    "第几题",
    "作业",
    "考试",
)
QUESTION_MARKERS = ("?", "？", "怎么", "如何", "为什么", "多少", "等于", "求解")

REDIRECT_REPLY = (
    "That's a subject question — let's keep this chat for English practice. "
    "把这道题放到作业里，我让批改链路给你解析。Now, back to our topic: "
)


def is_subject_question(text: str) -> bool:
    """命中学科关键词且带疑问标记 → 判定为学科问题。"""

    lowered = text.lower()
    if not any(k in lowered for k in SUBJECT_KEYWORDS):
        return False
    return any(m in lowered for m in QUESTION_MARKERS)


def too_long(text: str, limit: int = MAX_TURN_CHARS) -> bool:
    return len(text) > limit


def blocked_hits(text: str, patterns: list[str]) -> list[str]:
    """按配置的正则/关键词匹配，返回命中的模式列表（空表示放行）。"""

    hits: list[str] = []
    for pattern in patterns:
        try:
            if re.search(pattern, text, flags=re.IGNORECASE):
                hits.append(pattern)
        except re.error:
            if pattern.lower() in text.lower():
                hits.append(pattern)
    return hits
