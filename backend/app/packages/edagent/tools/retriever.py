"""工具：检索召回（关键词打分 + 出处定位）。

确定性工具：中文按字符二元组、英文按词切分打分，
返回命中片段与其在原文中的位置，保证 AI 结论可回溯到出处。
向量召回接口预留：`EmbeddingRetriever` 协议，后续接 pgvector / 向量库时替换实现。
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from typing import Protocol

TOOL_VERSION = "retriever@1.0.0"

_CJK = re.compile(r"[\u4e00-\u9fff]")
_LATIN = re.compile(r"[a-zA-Z0-9]+")
_STOP = {"的", "了", "和", "是", "在", "与", "及", "对", "为", "以"}


@dataclass(slots=True)
class Hit:
    """命中片段。"""

    block_index: int
    text: str
    score: float
    char_start: int
    char_end: int


def _tokens(text: str) -> list[str]:
    tokens: list[str] = []
    for m in _LATIN.finditer(text.lower()):
        tokens.append(m.group(0))
    cjk = [c for c in text if _CJK.match(c)]
    for i in range(len(cjk) - 1):
        bigram = cjk[i] + cjk[i + 1]
        if bigram not in _STOP:
            tokens.append(bigram)
    for c in cjk:
        if c not in _STOP:
            tokens.append(c)
    return tokens


def _block_index(block: object) -> int:
    """兼容分块对象的两种索引字段名（TextBlock.index / ORM.idx）。"""

    value = getattr(block, "index", None)
    if value is None:
        value = getattr(block, "idx", 0)
    return int(value)


def search_blocks(query: str, blocks: list, *, top_k: int = 5) -> list[Hit]:
    """在文本块中检索，返回按分数降序的命中片段。"""

    q_tokens = _tokens(query)
    if not q_tokens or not blocks:
        return []

    docs = [Counter(_tokens(b.text)) for b in blocks]
    doc_len = [sum(d.values()) or 1 for d in docs]
    avg_len = sum(doc_len) / len(doc_len)
    df = Counter()
    for d in docs:
        for token in set(d):
            df[token] += 1
    n = len(docs)
    q_counts = Counter(q_tokens)

    hits: list[Hit] = []
    for i, (block, doc) in enumerate(zip(blocks, docs)):
        score = 0.0
        for token, qf in q_counts.items():
            tf = doc.get(token, 0)
            if not tf:
                continue
            idf = math.log(1 + (n - df[token] + 0.5) / (df[token] + 0.5))
            score += idf * (tf * 2.5) / (tf + 1.5 * (0.25 + 0.75 * doc_len[i] / avg_len)) * qf
        if score > 0:
            hits.append(
                Hit(
                    block_index=_block_index(block),
                    text=block.text,
                    score=round(score, 4),
                    char_start=block.char_start,
                    char_end=block.char_end,
                )
            )
    hits.sort(key=lambda h: h.score, reverse=True)
    return hits[:top_k]


class EmbeddingRetriever(Protocol):
    """向量召回接口预留（后续接 pgvector / 外部向量库）。"""

    async def embed(self, texts: list[str]) -> list[list[float]]: ...

    async def search(self, query: str, top_k: int = 5) -> list[Hit]: ...
