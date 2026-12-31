"""用量估算：把调用量折算成 token 供配额控制与成本观察。

**这是估算，不是精确 token 数**：我们不绑定任何厂商，拿不到各家统一的计费口径，
所以按"中文 1 字 ≈ 1 token、英文数字 4 字符 ≈ 1 token"粗算，并在接口里标明"估算"。
接入真实厂商后，把 `estimate_tokens` 换成厂商返回的 `usage` 即可，调用方不用改。
"""

from __future__ import annotations

import re

_CJK = re.compile(r"[\u4e00-\u9fff]")


def estimate_tokens(text: str) -> int:
    """估算一段文本的 token 数（最小 1）。"""

    if not text:
        return 0
    cjk = sum(1 for ch in text if _CJK.match(ch))
    other = len(text) - cjk
    return int(cjk + other / 4) + 1


def estimate_usage(input_text: str, output_text: str) -> dict[str, int]:
    """一次调用的用量估算：输入/输出字符与 token。"""

    return {
        "input_chars": len(input_text or ""),
        "output_chars": len(output_text or ""),
        "input_tokens": estimate_tokens(input_text),
        "output_tokens": estimate_tokens(output_text),
        "total_tokens": estimate_tokens(input_text) + estimate_tokens(output_text),
        "estimated": 1,
    }
