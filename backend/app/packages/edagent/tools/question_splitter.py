"""工具：试卷/作业题目切分（确定性，不调模型）。

用途：把一份试卷或作业的纯文本切成一道道题，供题库入库与批改域批量导入。

识别规则（都是确定性的，识别不了就如实标记，不猜）：
1. **题号**：行首的 `1.` `1、` `(1)` `第1题`（也支持中文数字序号）；
2. **选项**：题号之后连续出现的 `A.` `A、` `A）` 行；
3. **分值**：题干里的 `（5分）` `(5 分)` `【5分】`；
4. **题型**：有选项 → 单选/多选（题干含"多选/多项/不定项"判多选）；
   含 `____` 空 → 填空；否则 → 解答（主观）。

切出来的题**没有答案**（原文里通常没有），因此只能作为"待补答案的草稿"入库，
教师补齐答案并审题后才允许进卷——见 `docs/api-contract.md` §2 的切题接口说明。
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

TOOL_VERSION = "question_splitter@1.0.0"

CN_NUMERALS = {
    "一": 1,
    "二": 2,
    "三": 3,
    "四": 4,
    "五": 5,
    "六": 6,
    "七": 7,
    "八": 8,
    "九": 9,
    "十": 10,
}

NUMBER_RE = re.compile(r"^\s*(?:第\s*)?([0-9]{1,3}|[一二三四五六七八九十]{1,3})\s*[.、．)）]\s*(.*)$")
PAREN_NUMBER_RE = re.compile(r"^\s*[（(]\s*([0-9]{1,3})\s*[)）]\s*(.*)$")
CN_TITLE_RE = re.compile(r"^\s*第\s*([0-9]{1,3}|[一二三四五六七八九十]{1,3})\s*题\s*[.、：:]?\s*(.*)$")
OPTION_RE = re.compile(r"^\s*([A-Ha-h])\s*[.、．)）]\s*(.+)$")
SCORE_RE = re.compile(r"[（(【\[]\s*(\d+(?:\.\d+)?)\s*分\s*[）)】\]]")
BLANK_RE = re.compile(r"_{2,}|＿{2,}")
MULTI_HINT_RE = re.compile(r"多选|多项|不定项|双选题")
# 大题标题（如"一、选择题（每题 3 分）"）不是题目，别把它当第一题
# 只认"标题词 + 可选括号说明"整行都是标题的情况，避免把"计算 2+3=____"误判成标题
SECTION_RE = re.compile(
    r"^(选择性?填空题?|填空题?|选择题?|解答题?|计算题?|应用题?|判断题?|简答题?|论述题?|"
    r"阅读理解|作文|大题|部分|试卷|卷子|试题|本大题|得分|满分|注意事项)"
    r"\s*(（[^）]*）|\([^)]*\))?\s*$"
)


@dataclass(slots=True)
class SplitOption:
    key: str
    text: str


@dataclass(slots=True)
class SplitQuestion:
    """切出来的一道题。"""

    number: str
    stem: str
    options: list[SplitOption] = field(default_factory=list)
    score: float = 0.0
    question_type: str = "subjective"

    def as_dict(self) -> dict:
        return {
            "number": self.number,
            "stem": self.stem,
            "options": [{"key": o.key, "text": o.text} for o in self.options],
            "score": self.score,
            "question_type": self.question_type,
            "tool_version": TOOL_VERSION,
        }


def _to_int(raw: str) -> int | None:
    if raw.isdigit():
        return int(raw)
    return CN_NUMERALS.get(raw)


def _infer_type(stem: str, options: list[SplitOption]) -> str:
    if options:
        return "multi_choice" if MULTI_HINT_RE.search(stem) else "single_choice"
    if BLANK_RE.search(stem):
        return "fill_blank"
    return "subjective"


def _extract_score(text: str) -> tuple[str, float]:
    """把题干里的分值标记摘出来，返回 (去掉分值的题干, 分值)。"""

    match = SCORE_RE.search(text)
    if not match:
        return text.strip(), 0.0
    score = float(match.group(1))
    stem = (text[: match.start()] + text[match.end() :]).strip()
    return stem, score


def split_questions(text: str) -> list[SplitQuestion]:
    """把文本切成题目列表；没识别出题号就返回空列表（不硬猜）。"""

    lines = [line.rstrip() for line in (text or "").splitlines()]
    questions: list[SplitQuestion] = []
    current: SplitQuestion | None = None
    stem_parts: list[str] = []
    option_parts: list[SplitOption] = []

    def flush() -> None:
        nonlocal current, stem_parts, option_parts
        if current is not None:
            stem = "\n".join(part for part in stem_parts if part).strip()
            stem, score = _extract_score(stem)
            current.stem = stem
            current.options = option_parts
            current.score = score
            current.question_type = _infer_type(stem, option_parts)
            questions.append(current)
        current = None
        stem_parts = []
        option_parts = []

    for line in lines:
        if not line.strip():
            continue

        paren_match = PAREN_NUMBER_RE.match(line)
        number_match = (
            CN_TITLE_RE.match(line) or paren_match or NUMBER_RE.match(line)
        )
        if number_match:
            # 中文试卷里 (1)/(2) 通常是上一道大题的小问，不独立成题；
            # 只有尚未进入任何题目时才把它当顶层编号。
            if paren_match and current is not None:
                stem_parts.append(line.strip())
                continue
            raw_number = number_match.group(1)
            rest = number_match.group(2).strip()
            if SECTION_RE.match(rest):
                # 大题标题，跳过（不当作第一题）
                continue
            flush()
            number = str(_to_int(raw_number) or raw_number)
            current = SplitQuestion(number=number, stem="")
            if rest:
                stem_parts.append(rest)
            continue

        option_match = OPTION_RE.match(line)
        if option_match and current is not None:
            option_parts.append(
                SplitOption(key=option_match.group(1).upper(), text=option_match.group(2).strip())
            )
            continue

        if current is None:
            # 题号之前的内容（标题、说明）先攒着，遇到第一个题号再并入
            continue
        stem_parts.append(line.strip())

    flush()
    return questions
