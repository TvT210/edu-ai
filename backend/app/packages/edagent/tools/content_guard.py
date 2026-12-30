"""工具：内容安全闸门（确定性规则，输入与模型输出双向过滤）。

模式由使用者配置（`config.yaml` 的 `safety.blocked_patterns`），**不内置词库**：
平台面向未成年人，但具体拦截口径应由部署方按当地要求配置，代码不替部署方决定。

命中即拦，不降级、不替换成规则版结果——安全策略不允许"绕过"。
"""

from __future__ import annotations

import re
from collections.abc import Sequence

TOOL_VERSION = "content_guard@1.0.0"


def scan(text: str, patterns: Sequence[str]) -> list[str]:
    """返回命中的模式列表；空列表表示放行。

    模式按正则匹配（忽略大小写）；不是合法正则时退化为字面量包含，
    避免配置里写错一个模式就整条失效。
    """

    hits: list[str] = []
    if not text:
        return hits
    for pattern in patterns:
        if not pattern:
            continue
        try:
            if re.search(pattern, text, flags=re.IGNORECASE):
                hits.append(pattern)
        except re.error:
            if pattern.lower() in text.lower():
                hits.append(pattern)
    return hits
