"""题目标准化与错误校验（确定性，不调模型）。

一次读题、反复复用：把 OCR / PDF / 手工录入的题目统一成同一套口径，
再过一遍校验与指纹查重，避免脏数据进题库后被组卷反复读取。
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field

from edagent.tools.question_splitter import NUMBER_RE, PAREN_NUMBER_RE, _extract_score

TOOL_VERSION = "question_normalizer@1.0.0"

CHOICE_TYPES = {"single_choice", "multi_choice"}
VALID_TYPES = {
    "single_choice",
    "multi_choice",
    "fill_blank",
    "numeric",
    "expression",
    "subjective",
}
VALID_DIFFICULTIES = {"基础", "提高", "挑战"}

_SPACE_RE = re.compile(r"[ \t\u3000\xa0]+")
_LATEX_SPACE_RE = re.compile(r"\$\s+|\s+\$")


@dataclass(slots=True)
class NormalizedQuestion:
    stem: str
    stem_plain: str
    options: list[dict[str, str]] = field(default_factory=list)
    score: float = 0.0
    question_type: str = "subjective"
    fingerprint: str = ""
    problems: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "stem": self.stem,
            "stem_plain": self.stem_plain,
            "options": self.options,
            "score": self.score,
            "question_type": self.question_type,
            "fingerprint": self.fingerprint,
            "problems": self.problems,
        }


def _strip_leading_number(text: str) -> str:
    lines = text.splitlines()
    for idx, line in enumerate(lines):
        stripped = line.lstrip()
        if not stripped:
            continue
        for pattern in (NUMBER_RE, PAREN_NUMBER_RE):
            match = pattern.match(stripped)
            if match:
                return "\n".join([match.group(2)] + lines[idx + 1 :])
        break
    return text


def normalize_stem(raw: str) -> tuple[str, float]:
    """去题号与分值标记，规范空白，返回 (题干, 分值)。"""

    text = (raw or "").replace("\r\n", "\n").replace("\r", "\n")
    text = _strip_leading_number(text)
    text, score = _extract_score(text)
    text = _LATEX_SPACE_RE.sub("$", text)
    text = _SPACE_RE.sub(" ", text)
    lines = [line.strip() for line in text.split("\n")]
    return "\n".join(line for line in lines if line).strip(), score


def plain_stem(stem: str) -> str:
    """去 LaTeX 标记的纯文本，用于检索与查重。"""

    text = re.sub(r"\$([^$]*)\$", r"\1", stem or "")
    text = re.sub(r"\\[a-zA-Z]+", "", text)
    return _SPACE_RE.sub(" ", text).strip()


def normalize_options(raw: list[dict[str, str]]) -> list[dict[str, str]]:
    options: list[dict[str, str]] = []
    for item in raw or []:
        key = str(item.get("key") or "").strip().upper()
        text = _SPACE_RE.sub(" ", str(item.get("text") or "")).strip()
        if key and text:
            options.append({"key": key, "text": text})
    return options


def fingerprint(subject: str, stem: str, options: list[dict[str, str]]) -> str:
    """语义去重指纹：同科 + 归一题干 + 归一选项。"""

    payload = {
        "subject": (subject or "").strip(),
        "stem": plain_stem(stem),
        "options": [[o["key"], o["text"]] for o in options],
    }
    import json

    blob = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def validate_normalized(
    item: NormalizedQuestion,
    *,
    answer: str = "",
    difficulty: str = "基础",
    full_score: float = 0.0,
    require_answer: bool = False,
) -> list[str]:
    """入库前校验；返回问题列表，空列表表示通过。"""

    problems: list[str] = []
    if len(item.stem) < 2:
        problems.append("题干缺失或过短")
    if item.question_type not in VALID_TYPES:
        problems.append(f"题型不合法：{item.question_type}")
    if difficulty and difficulty not in VALID_DIFFICULTIES:
        problems.append(f"难度不合法：{difficulty}")
    if full_score <= 0 and item.score <= 0:
        problems.append("分值缺失")
    if item.question_type in CHOICE_TYPES:
        keys = [o["key"] for o in item.options]
        if len(keys) < 2:
            problems.append("选择题少于 2 个选项")
        if len(keys) != len(set(keys)):
            problems.append("选项编号重复")
        if answer:
            picked = [k.strip().upper() for k in re.split(r"[,，\s]+", answer) if k.strip()]
            if any(k not in keys for k in picked):
                problems.append("答案选项不在选项列表中")
    if require_answer and not (answer or "").strip():
        problems.append("缺少答案")
    return problems


def normalize_question(
    raw_stem: str,
    *,
    subject: str = "",
    options: list[dict[str, str]] | None = None,
    question_type: str = "subjective",
    answer: str = "",
    difficulty: str = "基础",
    full_score: float = 0.0,
    require_answer: bool = False,
) -> NormalizedQuestion:
    """标准化 + 校验一道题。分值优先取显式传入值，否则取题干内的分值标记。"""

    stem, inline_score = normalize_stem(raw_stem)
    opts = normalize_options(options or [])
    score = full_score if full_score > 0 else inline_score
    item = NormalizedQuestion(
        stem=stem,
        stem_plain=plain_stem(stem),
        options=opts,
        score=score,
        question_type=question_type,
        fingerprint=fingerprint(subject, stem, opts),
    )
    item.problems = validate_normalized(
        item,
        answer=answer,
        difficulty=difficulty,
        full_score=score,
        require_answer=require_answer,
    )
    return item
