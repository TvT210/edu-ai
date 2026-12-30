"""工具：引用逐字校验与定位（确定性，优先于模型）。

AI 结论里的 evidence 必须能在原文里**逐字**找到；找不到的结论视为无据，由业务层剔除，
不允许"意思差不多"就放行（见 `docs/项目构想总需求.md` 的资料不臆造红线）。

匹配规则：
1. 先在单个文本块内精确匹配；
2. 不中时按"空白归一化"再匹配一次（换行、多空格、全角空格差异），定位仍返回原文的真实字符区间。

已知局限：引用必须落在**单个文本块**内，跨块引用会被判为无法定位而剔除——宁缺毋滥，
同时也会促使模型引用短片段而不是整段。
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

TOOL_VERSION = "citation@1.0.0"


@dataclass(slots=True)
class Citation:
    """一条已核实的引用及其原文定位。"""

    quote: str
    block_index: int
    char_start: int
    char_end: int
    normalized: bool = False  # 是否靠空白归一化才命中

    def as_dict(self) -> dict[str, Any]:
        return {
            "quote": self.quote,
            "block_index": self.block_index,
            "char_start": self.char_start,
            "char_end": self.char_end,
            "normalized": self.normalized,
        }


def _block_index(block: Any) -> int:
    """兼容分块对象的两种索引字段名（TextBlock.index / ORM.idx）。"""

    value = getattr(block, "index", None)
    if value is None:
        value = getattr(block, "idx", 0)
    return int(value)


def _normalize_with_map(text: str) -> tuple[str, list[int]]:
    """把连续空白压成单个空格，并保留每个归一化字符对应的原文下标。"""

    out: list[str] = []
    index_map: list[int] = []
    prev_space = False
    for i, ch in enumerate(text):
        if ch.isspace():
            if prev_space:
                continue
            out.append(" ")
            index_map.append(i)
            prev_space = True
        else:
            out.append(ch)
            index_map.append(i)
            prev_space = False
    return "".join(out), index_map


def locate(quote: str, blocks: Sequence[Any]) -> Citation | None:
    """在文本块里定位一条引用；找不到返回 None。"""

    quote = (quote or "").strip()
    if not quote:
        return None

    for block in blocks:
        pos = block.text.find(quote)
        if pos >= 0:
            return Citation(
                quote=quote,
                block_index=_block_index(block),
                char_start=block.char_start + pos,
                char_end=block.char_start + pos + len(quote),
            )

    norm_quote, _ = _normalize_with_map(quote)
    if not norm_quote:
        return None
    for block in blocks:
        norm_text, index_map = _normalize_with_map(block.text)
        pos = norm_text.find(norm_quote)
        if pos >= 0:
            start = index_map[pos]
            end = index_map[pos + len(norm_quote) - 1] + 1
            return Citation(
                quote=quote,
                block_index=_block_index(block),
                char_start=block.char_start + start,
                char_end=block.char_start + end,
                normalized=True,
            )
    return None


def verify(quotes: Sequence[str], blocks: Sequence[Any]) -> tuple[list[Citation], list[str]]:
    """返回 (已核实的引用, 无法定位的片段)。"""

    verified: list[Citation] = []
    unverified: list[str] = []
    for quote in quotes:
        found = locate(quote, blocks)
        if found is None:
            unverified.append(quote)
        else:
            verified.append(found)
    return verified, unverified
