"""编排层对外的异常类型（与厂商无关）。

这些异常**不参与降级**：命中安全策略或触发限流时必须明确失败，
不能被规则版结果悄悄替换。
"""

from __future__ import annotations


class ContentBlockedError(Exception):
    """内容命中安全策略（模型输出侧）。"""

    def __init__(self, hits: list[str], text: str = "") -> None:
        super().__init__(f"内容命中安全策略：{hits}")
        self.hits = hits
        self.text = text


class LimitError(Exception):
    """触发限流或并发上限。"""

    def __init__(self, kind: str, message: str) -> None:
        super().__init__(message)
        self.kind = kind  # rate | concurrency
