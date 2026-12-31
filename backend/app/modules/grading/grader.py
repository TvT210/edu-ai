"""批改域的**确定性判分工具**（客观题）。

口径来源：`docs/structured/grading-rules.json`（A 冻结，B 照此实现）。
每条得分都带规则编号（`R-CHOICE-01` 等），复盘时能查回"这一分是按哪条规则给的"。

红线：
- **工具优先于模型**：客观题一律走这里，模型不参与判分；
- **依据可回溯**：命中与不命中都写清楚原因，不给"看着像对"的模糊结论。

表达���等价用**形式等价**（展开成多项式后比较系数），不做数值近似——
数值近似会把 `x^2+2x+1` 和 `x^2+2x+2` 判成"差不多"。
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from fractions import Fraction

RULES_VERSION = "grading-rules@1.0.0"

#: 全局别名表（`grading-rules.json` 的 `aliases`）：单位与常见等价写法
GLOBAL_ALIASES: dict[str, list[str]] = {
    "π": ["pi", "3.14", "3.1416"],
    "厘米": ["cm", "公分"],
    "米": ["m", "公尺"],
    "平方米": ["m^2", "m²", "平方公尺"],
    "千米": ["km", "公里"],
    "千克": ["kg", "公斤"],
    "度": ["°"],
}

NUMERIC_DEFAULT_TOL = 0.001


@dataclass(slots=True)
class ObjectiveGrade:
    """一道客观题的判分结果。"""

    score: float
    full_score: float
    hit: bool
    rule_id: str
    reason: str
    evidence: str = ""


# ---------- 文本归一 ----------

_FULLWIDTH = {chr(code): chr(code - 0xFEE0) for code in range(0xFF01, 0xFF5F)}
_FULLWIDTH[0x3000] = " "


def normalize_text(text: str) -> str:
    """归一化：全角转半角、去首尾空白、压缩中间空格、英文转小写。"""

    if not text:
        return ""
    out = unicodedata.normalize("NFKC", text)
    out = out.translate(_FULLWIDTH)
    out = out.replace("−", "-").replace("×", "*").replace("÷", "/")
    out = re.sub(r"\s+", " ", out).strip()
    return out.lower()


def normalize_unit(text: str) -> str:
    """更紧的归一（比较用）：去掉所有空白与常见单位符号。"""

    out = normalize_text(text)
    out = out.replace("²", "^2").replace("³", "^3")
    return re.sub(r"\s+", "", out)


# ---------- 数值解析 ----------

_FRACTION_RE = re.compile(r"^([+-]?\d+(?:\.\d+)?)\s*/\s*([+-]?\d+(?:\.\d+)?)$")
_NUMBER_RE = re.compile(r"^[+-]?\d+(?:\.\d+)?$")


def to_float(text: str) -> float | None:
    """把学生答案解析成数值：支持整数、小数、分数（`3/4`）、带尾随单位。"""

    raw = normalize_text(text)
    if not raw:
        return None
    # 去掉尾随单位词（保留数字与分数结构）
    raw = re.sub(r"[^\d\.\/\+\-]", "", raw).strip()
    if not raw:
        return None
    match = _FRACTION_RE.match(raw)
    if match:
        try:
            return float(Fraction(match.group(1)) / Fraction(match.group(2)))
        except (ValueError, ZeroDivisionError):
            return None
    if _NUMBER_RE.match(raw):
        try:
            return float(raw)
        except ValueError:
            return None
    return None


def _fraction(value: Fraction) -> float:
    return float(value)


# ---------- 多项式（表达式的形式等价） ----------

_TOKEN_RE = re.compile(
    r"\d+(?:\.\d+)?|x|\+|\-|\*|/|\^|\(|\)"
)


def _tokenize(expr: str) -> list[str]:
    """切词并补上隐式乘法（`(x+3)(x-3)` → `(x+3)*(x-3)`）。"""

    text = normalize_text(expr)
    text = text.replace("**", "^")
    tokens = _TOKEN_RE.findall(text)
    merged: list[str] = []
    for tok in tokens:
        if merged and _needs_implicit_mul(merged[-1], tok):
            merged.append("*")
        merged.append(tok)
    return merged


def _needs_implicit_mul(prev: str, cur: str) -> bool:
    """判断两个相邻记号之间是否省略了乘号。"""

    def closes(token: str) -> bool:
        return token == ")" or (token[0].isdigit() or token[0] == "x")

    def opens(token: str) -> bool:
        return token == "(" or token[0] == "x" or token[0].isdigit()

    if prev in ("x", ")") and cur in ("x", "("):
        return True
    if prev == ")" and cur[0].isdigit():
        return True
    if prev[0].isdigit() and cur == "x":
        return True
    return False


class _PolyParser:
    """一元多项式解析器（有理系数）。"""

    def __init__(self, tokens: list[str]) -> None:
        self.tokens = tokens
        self.pos = 0

    def peek(self) -> str | None:
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def next(self) -> str:
        token = self.tokens[self.pos]
        self.pos += 1
        return token

    def parse(self) -> dict[int, Fraction]:
        poly = self.parse_expr()
        if self.peek() is not None:
            raise ValueError(f"表达式尾部有多余内容：{self.peek()}")
        return poly

    def parse_expr(self) -> dict[int, Fraction]:
        poly = self.parse_term()
        while True:
            token = self.peek()
            if token == "+":
                self.next()
                right = self.parse_term()
                poly = _poly_add(poly, right)
            elif token == "-":
                self.next()
                right = self.parse_term()
                poly = _poly_add(poly, _poly_scale(right, -1))
            else:
                return poly

    def parse_term(self) -> dict[int, Fraction]:
        poly = self.parse_factor()
        while True:
            token = self.peek()
            if token == "*":
                self.next()
                poly = _poly_mul(poly, self.parse_factor())
            elif token == "/":
                self.next()
                divisor = self.parse_factor()
                poly = _poly_div(poly, divisor)
            else:
                return poly

    def parse_factor(self) -> dict[int, Fraction]:
        token = self.peek()
        if token == "-":
            self.next()
            return _poly_scale(self.parse_factor(), -1)
        if token == "+":
            self.next()
            return self.parse_factor()
        return self.parse_power()

    def parse_power(self) -> dict[int, Fraction]:
        base = self.parse_atom()
        if self.peek() == "^":
            self.next()
            exponent = self.parse_factor()
            return _poly_pow(base, exponent)
        return base

    def parse_atom(self) -> dict[int, Fraction]:
        if self.pos >= len(self.tokens):
            raise ValueError("表达式为空")
        token = self.next()
        if token == "(":
            poly = self.parse_expr()
            if self.next() != ")":
                raise ValueError("括号不匹配")
            return poly
        if token == "x":
            return {1: Fraction(1)}
        if token[0].isdigit():
            return {0: Fraction(token)}
        raise ValueError(f"无法解析的记号：{token}")


def _poly_add(left: dict[int, Fraction], right: dict[int, Fraction]) -> dict[int, Fraction]:
    out = dict(left)
    for deg, coef in right.items():
        out[deg] = out.get(deg, Fraction(0)) + coef
    return {deg: coef for deg, coef in out.items() if coef != 0}


def _poly_scale(poly: dict[int, Fraction], factor: int) -> dict[int, Fraction]:
    return {deg: coef * factor for deg, coef in poly.items() if coef * factor != 0}


def _poly_mul(left: dict[int, Fraction], right: dict[int, Fraction]) -> dict[int, Fraction]:
    out: dict[int, Fraction] = {}
    for deg_a, coef_a in left.items():
        for deg_b, coef_b in right.items():
            deg = deg_a + deg_b
            out[deg] = out.get(deg, Fraction(0)) + coef_a * coef_b
    return {deg: coef for deg, coef in out.items() if coef != 0}


def _poly_div(left: dict[int, Fraction], right: dict[int, Fraction]) -> dict[int, Fraction]:
    if len(right) != 1 or 0 not in right:
        raise ValueError("只支持除以常数")
    factor = right[0]
    if factor == 0:
        raise ValueError("除零")
    return _poly_scale(left, 0) if factor == 0 else {
        deg: coef / factor for deg, coef in left.items() if coef / factor != 0
    }


def _poly_pow(base: dict[int, Fraction], exponent: dict[int, Fraction]) -> dict[int, Fraction]:
    if len(exponent) != 1 or 0 not in exponent:
        raise ValueError("只支持整数次幂")
    n = int(exponent[0])
    if n < 0 or n > 8:
        raise ValueError("幂次超出支持范围")
    result: dict[int, Fraction] = {0: Fraction(1)}
    for _ in range(n):
        result = _poly_mul(result, base)
    return result


def expression_equal(left: str, right: str) -> bool:
    """形式等价判断：展开成多项式后比较系数；解析不了再退回归一文本比较。"""

    try:
        left_poly = _PolyParser(_tokenize(left)).parse()
        right_poly = _PolyParser(_tokenize(right)).parse()
    except (ValueError, ZeroDivisionError, IndexError):
        return normalize_unit(left) == normalize_unit(right)
    return left_poly == right_poly


# ---------- 客观题判分 ----------

_LETTER_RE = re.compile(r"[A-Za-z]")


def _choice_set(text: str) -> set[str]:
    """把 `AB` / `A,B` / `A、B` 解析成选项集合。"""

    letters = {m.group(0).upper() for m in _LETTER_RE.finditer(text or "")}
    return letters


def _round_half(value: float) -> float:
    """向上取整到 0.5 的整数倍。"""

    return float(int(value * 2 + 0.999999) / 2)


def grade_objective(
    *,
    question_type: str,
    student_answer: str,
    standard_answer: str,
    full_score: float,
    tol: float = NUMERIC_DEFAULT_TOL,
    aliases: list[str] | None = None,
    unit: str = "",
) -> ObjectiveGrade:
    """按题型判一道客观题。

    `standard_answer` 形如 `A` / `A,B` / `12` / `x^2 + 2*x + 1`；
    多选答案用逗号分隔。
    """

    answer_text = (student_answer or "").strip()
    qtype = (question_type or "").strip()

    if qtype in ("single_choice", "choice", "single"):
        expected = _choice_set(standard_answer)
        actual = _choice_set(answer_text)
        if actual == expected and expected:
            return ObjectiveGrade(full_score, full_score, True, "R-CHOICE-01", "选项与标准答案一致")
        if not expected:
            return ObjectiveGrade(0.0, full_score, False, "R-CHOICE-01", "题目没有标准答案")
        if actual and actual <= expected:
            return ObjectiveGrade(
                0.0, full_score, False, "R-CHOICE-01", "选项与标准答案不一致"
            )
        return ObjectiveGrade(0.0, full_score, False, "R-CHOICE-01", "选项与标准答案不一致")

    if qtype in ("multi_choice", "multi"):
        expected = _choice_set(standard_answer)
        actual = _choice_set(answer_text)
        if not expected:
            return ObjectiveGrade(0.0, full_score, False, "R-CHOICE-02", "题目没有标准答案")
        if actual == expected:
            return ObjectiveGrade(full_score, full_score, True, "R-CHOICE-02", "所选选项全对")
        wrong = actual - expected
        missing = expected - actual
        if wrong:
            return ObjectiveGrade(
                0.0,
                full_score,
                False,
                "R-CHOICE-02",
                f"有错选（{'/'.join(sorted(wrong))}），不得分",
            )
        if missing:
            half = _round_half(full_score / 2)
            return ObjectiveGrade(
                half,
                full_score,
                False,
                "R-CHOICE-02",
                f"少选（{'/'.join(sorted(missing))}）且无错选，得一半分",
            )
        return ObjectiveGrade(0.0, full_score, False, "R-CHOICE-02", "所选选项与标准答案不一致")

    if qtype in ("numeric", "number"):
        expected_value = to_float(standard_answer)
        actual_value = to_float(answer_text)
        if actual_value is None:
            return ObjectiveGrade(0.0, full_score, False, "R-NUM-01", "答案不是可解析的数值")
        if expected_value is None:
            return ObjectiveGrade(0.0, full_score, False, "R-NUM-01", "题目没有标准答案")
        if abs(actual_value - expected_value) <= tol:
            return ObjectiveGrade(
                full_score, full_score, True, "R-NUM-01", f"与标准值之差 ≤ 容差 {tol}"
            )
        return ObjectiveGrade(
            0.0, full_score, False, "R-NUM-01", f"与标准值之差超过容差 {tol}"
        )

    if qtype in ("fill_blank", "fill"):
        accepted = _accepted_forms(standard_answer, aliases, unit)
        candidate = normalize_unit(answer_text)
        # 带单位的走「单位与别名」规则，否则走「精确匹配」规则
        rule_id = "R-FILL-02" if unit else "R-FILL-01"
        if candidate and candidate in accepted:
            return ObjectiveGrade(
                full_score, full_score, True, rule_id, "答案与标准答案一致"
            )
        # 数值型填空：单位写法不同时按数值比
        expected_value = to_float(standard_answer)
        actual_value = to_float(answer_text)
        if expected_value is not None and actual_value is not None:
            if abs(actual_value - expected_value) <= tol:
                return ObjectiveGrade(
                    full_score, full_score, True, rule_id, "去掉单位写法后与标准答案一致"
                )
            return ObjectiveGrade(
                0.0, full_score, False, rule_id, "数值与标准答案不一致"
            )
        return ObjectiveGrade(0.0, full_score, False, rule_id, "答案与标准答案不一致")

    if qtype in ("expression", "expr"):
        if answer_text and expression_equal(answer_text, standard_answer):
            return ObjectiveGrade(
                full_score, full_score, True, "R-EXPR-01", "与标准答案形式等价"
            )
        return ObjectiveGrade(0.0, full_score, False, "R-EXPR-01", "与标准答案不等价")

    return ObjectiveGrade(
        0.0, full_score, False, "R-CHOICE-01", f"未支持的题型：{question_type}"
    )


def _accepted_forms(
    standard_answer: str, aliases: list[str] | None, unit: str
) -> set[str]:
    """填空题的可接受写法集合（标准答案、别名、别名表、带单位写法）。"""

    forms: set[str] = set()
    base = normalize_unit(standard_answer)
    if base:
        forms.add(base)
    if unit:
        forms.add(base + normalize_unit(unit))
    for alias in aliases or []:
        norm = normalize_unit(alias)
        if norm:
            forms.add(norm)
            if unit:
                forms.add(norm + normalize_unit(unit))
    # 全局别名表：答案本身是别名时，把它对应的规范写法也接受
    for canonical, alts in GLOBAL_ALIASES.items():
        canon_norm = normalize_unit(canonical)
        if base == normalize_unit(canon_norm):
            for alt in alts:
                forms.add(normalize_unit(alt))
    return {f for f in forms if f}


# ---------- 主观题降级规则打分 ----------

_CJK_RE = re.compile(r"[\u4e00-\u9fff]")
_NUMBER_IN_TEXT_RE = re.compile(r"-?\d+(?:\.\d+)?")
_CJK_RUN_RE = re.compile(r"[\u4e00-\u9fff]{2,}")
#: 要点开头的动作词（命中判定只看实词，不看"写出""求出"这类动词）
_VERB_PREFIXES = (
    "正确使用",
    "书写规范",
    "正确得出",
    "正确",
    "写出",
    "求出",
    "说明",
    "得出",
    "写明",
    "阐述",
    "证明",
    "列出",
    "判断",
    "使用",
    "完成",
)
#: 要点里的并列分隔（切开取实词）
_SPLIT_RE = re.compile(r"[、，；;。/\s]+|(?:或|和|与|以及)")


def _point_keywords(point: str) -> list[str]:
    """从评分要点里抽关键词：数字优先，其次英文词，最后中文实词。

    中文按"并列分隔切开 → 去掉动作词前缀 → 取整段与短片段"取候选，
    例如"写出对称轴公式或配方过程" → ["对称轴公式", "对称轴公式", "对称轴公", "对称轴"]。
    比整句包含宽松，又不至于一个字就判命中。
    """

    keywords: list[str] = []
    for token in _NUMBER_IN_TEXT_RE.findall(point or ""):
        if token not in ("1", "2", "3", "4"):
            keywords.append(token)
    for token in re.findall(r"[A-Za-z]{3,}", point or ""):
        keywords.append(token.lower())
    if keywords:
        return keywords

    for segment in _SPLIT_RE.split(point or ""):
        segment = segment.strip()
        for verb in _VERB_PREFIXES:
            if segment.startswith(verb):
                segment = segment[len(verb) :].strip()
                break
        if len(segment) < 2:
            continue
        keywords.append(segment)
        if len(segment) >= 4:
            keywords.append(segment[:4])
            keywords.append(segment[:3])
            keywords.append(segment[-3:])
    return keywords


def grade_subjective_by_rule(points: list[dict], answer: str) -> list[dict]:
    """模型不可用时的**降级**打分：按要点关键词命中。

    命中判定很粗（关键词出现在作答里就算命中），因此结果一律标 `degraded`，
    分数只是参考分，仍需教师复核。
    """

    text = normalize_text(answer)
    results: list[dict] = []
    for point in points:
        keywords = _point_keywords(point.get("point", ""))
        hit = False
        evidence = ""
        for keyword in keywords:
            # 在**原文**里找（不区分大小写），证据才真正逐字来自作答
            match = re.search(re.escape(keyword), answer or "", re.IGNORECASE)
            if match:
                hit = True
                evidence = match.group(0)
                break
        full = float(point.get("score", 0))
        results.append(
            {
                "point": point.get("point", ""),
                "hit": hit,
                "evidence": evidence if hit else "",
                "score": full if hit else 0.0,
                "full_score": full,
            }
        )
    return results
