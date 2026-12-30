"""工具：文本分块（版面块 → 检索块）。

确定性工具：同样的文本永远得到同样的分块结果。
分块保留字符区间，便于把 AI 结论回溯到原文定位。
"""

from __future__ import annotations

import re
from dataclasses import dataclass

TOOL_VERSION = "chunker@1.0.0"

_SENTENCE_END = re.compile(r"(?<=[。！？；!?;])\s*")


@dataclass(slots=True)
class TextBlock:
    """一个可引用的文本块。"""

    index: int
    text: str
    char_start: int
    char_end: int


def split_blocks(text: str, *, max_chars: int = 800) -> list[TextBlock]:
    """按段落聚合、按句切分，返回带字符区间的文本块。

    规则：
    1. 先按空行切段；
    2. 过短的段与下一段合并（直到接近 max_chars）；
    3. 超长段按句号类标点切分；
    4. 仍超长的段按 max_chars 硬切（兜底）。
    """

    text = text.replace("\r\n", "\n").replace("\r", "\n")
    blocks: list[TextBlock] = []
    pos = 0
    buffer = ""

    def flush() -> None:
        nonlocal buffer
        chunk = buffer.strip()
        if chunk:
            start = text.find(chunk, pos - len(buffer) if buffer else pos)
            start = max(start, 0) if start >= 0 else pos
            blocks.append(
                TextBlock(index=len(blocks), text=chunk, char_start=start, char_end=start + len(chunk))
            )
        buffer = ""

    for raw_para in text.split("\n\n"):
        para = raw_para.strip()
        if not para:
            continue
        if len(buffer) + len(para) + 1 > max_chars:
            flush()
        if len(para) > max_chars:
            for piece in _split_long(para, max_chars):
                start = text.find(piece, pos)
                if start < 0:
                    start = pos
                blocks.append(
                    TextBlock(index=len(blocks), text=piece, char_start=start, char_end=start + len(piece))
                )
                pos = start + len(piece)
            continue
        buffer = f"{buffer}\n{para}" if buffer else para
        if len(buffer) >= max_chars:
            flush()
    flush()
    for i, b in enumerate(blocks):
        b.index = i
    return blocks


def _split_long(para: str, max_chars: int) -> list[str]:
    pieces: list[str] = []
    current = ""
    for sentence in _SENTENCE_END.split(para):
        if not sentence:
            continue
        if len(current) + len(sentence) > max_chars and current:
            pieces.append(current)
            current = sentence
        else:
            current += sentence
        while len(current) > max_chars:
            pieces.append(current[:max_chars])
            current = current[max_chars:]
    if current:
        pieces.append(current)
    return [p.strip() for p in pieces if p.strip()]
