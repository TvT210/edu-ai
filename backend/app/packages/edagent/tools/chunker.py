"""工具：文本分块（版面块 → 检索块）。

确定性工具：同样的文本永远得到同样的分块结果。

**区间保证**：每个块的 `text` 一定是原文的精确切片，即
`original[char_start:char_end] == text`。引用定位、检索出处都依赖这一点，
所以合并段落、句子切分都按原文切片取，不做"重新拼接"。
"""

from __future__ import annotations

import re
from dataclasses import dataclass

TOOL_VERSION = "chunker@1.1.0"

_SENTENCE_END = re.compile(r"(?<=[。！？；!?;])\s*")


@dataclass(slots=True)
class TextBlock:
    """一个可引用的文本块。"""

    index: int
    text: str
    char_start: int
    char_end: int
    page: int = 1  # 页码（PDF 按 \f 分页时才有意义）


def _trim(text: str, start: int, end: int) -> tuple[int, int]:
    """去掉区间首尾空白，返回新的 (start, end)。"""

    while start < end and text[start].isspace():
        start += 1
    while end > start and text[end - 1].isspace():
        end -= 1
    return start, end


def _split_long_spans(text: str, start: int, end: int, max_chars: int) -> list[tuple[int, int]]:
    """把长段落按句切成若干区间；区间都是原文的精确切片。"""

    spans: list[tuple[int, int]] = []
    pos = start
    for match in _SENTENCE_END.finditer(text, start, end):
        if match.end() > pos:
            spans.append((pos, match.end()))
            pos = match.end()
    if pos < end:
        spans.append((pos, end))

    merged: list[tuple[int, int]] = []
    cur_start: int | None = None
    cur_end = start
    for s, e in spans:
        if cur_start is None:
            cur_start, cur_end = s, e
        elif e - cur_start > max_chars:
            merged.append((cur_start, cur_end))
            cur_start, cur_end = s, e
        else:
            cur_end = e
    if cur_start is not None:
        merged.append((cur_start, cur_end))

    # 兜底：单句仍超长就硬切
    out: list[tuple[int, int]] = []
    for s, e in merged:
        while e - s > max_chars:
            out.append((s, s + max_chars))
            s += max_chars
        out.append((s, e))
    return out


def _split_page(text: str, base: int, page: int, max_chars: int) -> list[TextBlock]:
    """单页内的分块逻辑（区间是**整篇**文本的绝对区间）。"""

    blocks: list[TextBlock] = []
    buffer: list[tuple[int, int]] = []

    def add(start: int, end: int) -> None:
        start, end = _trim(text, start, end)
        if end > start:
            blocks.append(
                TextBlock(
                    index=0,
                    text=text[start:end],
                    char_start=base + start,
                    char_end=base + end,
                    page=page,
                )
            )

    def flush() -> None:
        if buffer:
            add(buffer[0][0], buffer[-1][1])
        buffer.clear()

    pos = 0
    for raw in text.split("\n\n"):
        start = text.find(raw, pos)
        if start < 0:
            start = pos
        end = start + len(raw)
        pos = end + 2

        p_start, p_end = _trim(text, start, end)
        if p_end <= p_start:
            continue

        if p_end - p_start > max_chars:
            flush()
            for s, e in _split_long_spans(text, p_start, p_end, max_chars):
                add(s, e)
            continue

        span_start = buffer[0][0] if buffer else p_start
        if buffer and (p_end - span_start) > max_chars:
            flush()
        buffer.append((p_start, p_end))
        if buffer[-1][1] - buffer[0][0] >= max_chars:
            flush()

    flush()
    return blocks


def split_blocks(text: str, *, max_chars: int = 800) -> list[TextBlock]:
    """按段落聚合、按句切分，返回带精确字符区间的文本块。

    规则：
    1. 先按空行切段；
    2. 短段与下一段合并（合并后区间不超过 max_chars）；
    3. 超长段按句号类标点切分；
    4. 仍超长的按 max_chars 硬切（兜底）；
    5. **分页符 `\f` 是硬边界**：块不会跨页，并带上真实页码（PDF 提取时按页分隔）。
    """

    text = text.replace("\r\n", "\n").replace("\r", "\n")
    blocks: list[TextBlock] = []
    base = 0
    page = 1
    for chunk in text.split("\f"):
        blocks.extend(_split_page(chunk, base, page, max_chars))
        base += len(chunk) + 1  # +1 是被切掉的 \f
        page += 1

    for i, block in enumerate(blocks):
        block.index = i
    return blocks
