"""工具：题目查重（题干归一化 + token 相似度）。

组卷前必须查重：题库里已经有几乎一样的题，再抽进同一份卷子就是凑数。
判定用字符级 Jaccard 相似度，中文按汉字、英文数字按词切分。
"""

from __future__ import annotations

import re

TOOL_VERSION = "dedup@1.0.0"

_CJK = re.compile(r"[\u4e00-\u9fff]")
_LATIN = re.compile(r"[a-z0-9]+")
DEFAULT_THRESHOLD = 0.85


def normalize(text: str) -> str:
    """归一化题干：去掉空白与标点并转小写，用于精确判重。"""

    cleaned = re.sub(r"[\s，。、；：？！（）()\[\]{}·.,;:!?\"']", "", text or "")
    return cleaned.lower()


def tokens(text: str) -> set[str]:
    """字符级 token 集合：汉字逐字，英文数字按词。"""

    out: set[str] = set()
    out.update(_LATIN.findall((text or "").lower()))
    out.update(ch for ch in (text or "") if _CJK.match(ch))
    return out


def similarity(a: str, b: str) -> float:
    """两道题的题干相似度（0~1）。"""

    if normalize(a) == normalize(b) and normalize(a):
        return 1.0
    ta, tb = tokens(a), tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def find_duplicates(
    stem: str, existing_stems: list[str], *, threshold: float = DEFAULT_THRESHOLD
) -> list[tuple[str, float]]:
    """找出与题干高度相似的已有题目（返回原文与相似度）。"""

    hits: list[tuple[str, float]] = []
    for other in existing_stems:
        score = similarity(stem, other)
        if score >= threshold:
            hits.append((other, round(score, 3)))
    hits.sort(key=lambda item: item[1], reverse=True)
    return hits
