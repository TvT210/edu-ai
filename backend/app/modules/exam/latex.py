"""理科题目的 LaTeX 规范：确定性校验与归一化（纯函数，不依赖数据库）。

口径来源：`docs/api-contract.md` §4「理科题目的 LaTeX 约定」——
理科（数学/物理/化学）题目的题干、选项、答案、解析里，数学表达式必须写成 LaTeX：
行内 `$...$`、独立成行 `$$...$$`；分数用 `\\frac{a}{b}`，根号用 `\\sqrt{x}`，
上下标用 `x^{2}`、`a_{1}`，函数名写 `\\sin`、`\\log`（斜体不写）。

本模块给出四个层次的能力：

- `strip_latex`：去掉 `$...$` / `$$...$$` 包裹，并把 LaTeX 命令翻译成可读文本
  （`\\frac{a}{b}` → `a/b`、`\\sqrt{x}` → `√x`、`x^{2}` → `x^2`），
  用于生成 `stem_plain`（检索、朗读、纯文本导出）；
- `has_latex` / `find_bare_math`：判断有无 LaTeX，并检出**裸公式**
  （没被 `$` 包住的数学表达式），逐条给出片段、位置与原因；
- `validate_latex`：理科题干的确定性校验（问题列表），文科不强制；
- `check_balanced` / `normalize_stem`：括号配对检查与保守归一化。

**保守原则**：宁可漏包，也不把中文包进公式。所有识别都要求片段里**不含汉字/中文标点**；
拿不准的（例如「1/2 千克」这种带量词的写法）只提示、不改写，交给师者人工判断。
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# ---------- 口径常量 ----------

#: 按理科口径强制 LaTeX 的学科关键词（`docs/api-contract.md` §4 只列了这三个）
SCIENCE_SUBJECT_KEYWORDS: tuple[str, ...] = ("数学", "物理", "化学")
#: 学科字段直接等于这些词时也算理科
SCIENCE_SUBJECT_ALIASES: frozenset[str] = frozenset({"理科", "科学", "数理"})

#: 汉字、中文标点、全角字符（用于「不把中文包进公式」的兜底判断）
_CJK_RE = re.compile(r"[\u3000-\u303f\u4e00-\u9fff\uff00-\uffef]")

#: 公式片段：`$$...$$`（独立）或 `$...$`（行内）
_MATH_RE = re.compile(r"\$\$(?P<display>[\s\S]+?)\$\$|\$(?P<inline>[^$\n]+?)\$")

# ---------- LaTeX → 可读文本 ----------

_LATEX_TEXT_CMD_RE = re.compile(
    r"\\(?:mathrm|mathit|mathbf|mathbb|mathcal|mathsf|mathtt|operatorname|text|textbf|textit)"
    r"\s*\{([^{}]*)\}"
)
_LATEX_SCRIPT_RE = re.compile(r"([A-Za-z0-9)\]])\s*(\^|_)\s*\{([^{}]*)\}")
_LATEX_FRAC_RE = re.compile(r"\\frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}")
_LATEX_SQRT_RE = re.compile(r"\\sqrt\s*(?:\[\s*([^\]]*)\s*\])?\s*\{([^{}]*)\}")
_LATEX_CMD_RE = re.compile(r"\\([a-zA-Z]+)")
_LATEX_ESCAPE_RE = re.compile(r"\\([%&_#${}])")

_LATEX_SYMBOLS: dict[str, str] = {
    # 希腊字母
    "alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ", "epsilon": "ε",
    "zeta": "ζ", "eta": "η", "theta": "θ", "iota": "ι", "kappa": "κ",
    "lambda": "λ", "mu": "μ", "nu": "ν", "xi": "ξ", "pi": "π", "rho": "ρ",
    "sigma": "σ", "tau": "τ", "upsilon": "υ", "phi": "φ", "chi": "χ",
    "psi": "ψ", "omega": "ω",
    "Gamma": "Γ", "Delta": "Δ", "Theta": "Θ", "Lambda": "Λ", "Xi": "Ξ",
    "Pi": "Π", "Sigma": "Σ", "Upsilon": "Υ", "Phi": "Φ", "Psi": "Ψ", "Omega": "Ω",
    # 运算符
    "cdot": "·", "times": "×", "div": "÷", "pm": "±", "mp": "∓",
    "leq": "≤", "le": "≤", "geq": "≥", "ge": "≥", "neq": "≠", "ne": "≠",
    "approx": "≈", "equiv": "≡", "sim": "∼", "propto": "∝",
    "infty": "∞", "partial": "∂", "nabla": "∇", "sum": "∑", "prod": "∏",
    "int": "∫", "iint": "∬", "oint": "∮",
    "angle": "∠", "triangle": "△", "perp": "⊥", "parallel": "∥",
    "circ": "°", "degree": "°", "ldots": "…", "cdots": "⋯", "dots": "…",
    "rightarrow": "→", "leftarrow": "←", "to": "→", "Rightarrow": "⇒",
    "Leftrightarrow": "⇔", "in": "∈", "notin": "∉",
    "subset": "⊂", "subseteq": "⊆", "supset": "⊃", "supseteq": "⊇",
    "cup": "∪", "cap": "∩", "forall": "∀", "exists": "∃",
    "neg": "¬", "land": "∧", "lor": "∨", "therefore": "∴", "because": "∵",
    # 只在公式里起结构作用，纯文本里去掉
    "left": "", "right": "", "displaystyle": "", "textstyle": "",
    "quad": " ", "qquad": "  ",
}


def _latex_to_plain(source: str) -> str:
    """把一段 LaTeX 源码翻译成可读文本（`\\frac{a}{b}` → `a/b`）。"""

    text = source
    # \mathrm{kg} / \text{甲} → kg / 甲
    text = _LATEX_TEXT_CMD_RE.sub(r"\1", text)
    # x^{2} → x^2，a_{1} → a_1（先做，免得 \frac{x^{2}}{y} 匹配不到）
    text = _LATEX_SCRIPT_RE.sub(r"\1\2\3", text)
    # \frac{a}{b} → a/b（由内向外反复替换）
    for _ in range(8):
        replaced = _LATEX_FRAC_RE.sub(
            lambda m: f"({m.group(1)})/{m.group(2)}" if "/" in m.group(1) else f"{m.group(1)}/{m.group(2)}",
            text,
        )
        if replaced == text:
            break
        text = replaced
    # \sqrt{x} → √x
    text = _LATEX_SQRT_RE.sub(
        lambda m: f"√[{m.group(1)}]{m.group(2)}" if m.group(1) else f"√{m.group(2)}",
        text,
    )
    # 符号与函数名（\sin → sin，\pi → π）
    text = _LATEX_CMD_RE.sub(lambda m: _LATEX_SYMBOLS.get(m.group(1), m.group(1)), text)
    # 转义字符
    text = _LATEX_ESCAPE_RE.sub(r"\1", text)
    # 剩下的分组花括号没有语义，去掉
    text = text.replace("{", "").replace("}", "")
    return text.strip()


def strip_latex(text: str) -> str:
    """去掉 `$...$` / `$$...$$` 包裹，保留里面的内容并翻译成可读文本。

    用于生成 `stem_plain`：检索、朗读与纯文本导出都吃这份纯文本。
    非公式部分原样保留（中文不动）。
    """

    if not text:
        return ""
    pieces: list[str] = []
    cursor = 0
    for start, end, content, _display in _math_regions(text):
        pieces.append(text[cursor:start])
        pieces.append(_latex_to_plain(content))
        cursor = end
    pieces.append(text[cursor:])
    return "".join(pieces).strip()


def has_latex(text: str) -> bool:
    """文本里有没有 LaTeX（成对的 `$...$`，或出现反斜杠命令）。"""

    if not text:
        return False
    if _MATH_RE.search(text):
        return True
    return bool(_LATEX_CMD_RE.search(text))


# ---------- 公式区域 ----------

def _math_regions(text: str) -> list[tuple[int, int, str, bool]]:
    """列出所有公式区域：(起始, 结束, 内容, 是否独立成行)。"""

    regions: list[tuple[int, int, str, bool]] = []
    for match in _MATH_RE.finditer(text):
        if match.group("display") is not None:
            regions.append((match.start(), match.end(), match.group("display"), True))
        else:
            regions.append((match.start(), match.end(), match.group("inline"), False))
    return regions


def _mask_math(text: str) -> str:
    """把公式区域替换成等长空格——位置不变，但里面的内容不再参与裸公式识别。"""

    chars = list(text)
    for start, end, _content, _display in _math_regions(text):
        for index in range(start, end):
            chars[index] = " "
    return "".join(chars)


# ---------- 裸公式识别 ----------

@dataclass
class BareSpan:
    """一处裸公式：没被 `$` 包住的数学表达式。"""

    fragment: str
    start: int
    end: int
    kind: str
    confidence: str
    reason: str
    groups: dict[str, str] = field(default_factory=dict)


# 幂：x^2、x^{2}、2^n
_POWER_RE = re.compile(
    r"(?<![A-Za-z_\\])(?P<base>[A-Za-z]|[0-9]+)\s*\^\s*"
    r"(?P<exp>\{[^{}]*\}|[0-9]+[A-Za-z]*|[A-Za-z][0-9]*)"
)
# 下标：a_1、a_{1}
_SUB_RE = re.compile(
    r"(?<![A-Za-z_\\])(?P<base>[A-Za-z]|[0-9]+)\s*_\s*"
    r"(?P<sub>\{[^{}]*\}|[0-9]+|[A-Za-z][0-9]*)"
)
# 分数：1/2、3 / 4
_FRAC_RE = re.compile(r"(?<![0-9.])(?P<num>\d+)\s*/\s*(?P<den>\d+)(?![0-9.])")
# 根号：√2、√x
_SQRT_RE = re.compile(r"√\s*(?P<arg>\d+(?:\.\d+)?|[A-Za-z])")
# 几何记号：∠ABC、△ABC
_GEO_RE = re.compile(r"(?P<sym>[∠△▽⊥∥])\s*(?P<name>[A-Za-z]{1,4}|\d+)")
# 三角函数与对数：sin30°、log2、cos x
_TRIG_RE = re.compile(
    r"(?<![A-Za-z0-9])(?P<name>sin|cos|tan|cot|sec|csc|log|ln|exp|lim)(?![A-Za-z])\s*"
    r"(?P<arg>\d+(?:\.\d+)?\s*°?|[A-Za-z](?![A-Za-z0-9]))"
)
# 字母与数字直接相邻：2x、x2、5cm
_MIXED_RE = re.compile(r"(?<![A-Za-z0-9])(?P<tok>\d+[A-Za-z]+|[A-Za-z]+\d+)(?![A-Za-z0-9])")

# 识别顺序即优先级：先认准的，后猜的；重叠时保留先命中的
_PATTERN_ORDER: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("power", _POWER_RE),
    ("subscript", _SUB_RE),
    ("sqrt", _SQRT_RE),
    ("trig", _TRIG_RE),
    ("geometry", _GEO_RE),
    ("fraction", _FRAC_RE),
    ("mixed", _MIXED_RE),
)

_REASONS: dict[str, str] = {
    "power": "幂指数未写成 LaTeX（应写成 $x^{2}$）",
    "subscript": "下标未写成 LaTeX（应写成 $a_{1}$）",
    "sqrt": "根号未写成 LaTeX（应写成 $\\sqrt{2}$）",
    "trig": "函数名未写成 LaTeX（应写成 $\\sin 30^\\circ$）",
    "geometry": "几何记号未包进公式（应写成 $\\angle ABC$）",
    "fraction": (
        "疑似分数写法（应写成 $\\frac{1}{2}$；若其实是「几分之几」或带单位的数量表述则可忽略）"
    ),
    "mixed": "字母与数字直接相邻，可能是公式或单位（确认后应包进 $...$）",
}

_CONFIDENCE: dict[str, str] = {
    "power": "high",
    "subscript": "high",
    "sqrt": "high",
    "trig": "high",
    "geometry": "high",
    "fraction": "medium",
    "mixed": "low",
}

_DATE_RE = re.compile(r"\d{4}/\d{1,2}/\d{1,2}")
_OPTION_LABEL_RE = re.compile(r"^[A-Z]\d$|^\d[A-Z]$")


def _has_cjk(text: str) -> bool:
    return bool(_CJK_RE.search(text))


def _next_char_is_cjk(text: str, end: int) -> bool:
    """片段后面（跨过空格）跟着中文时，视为「文字表述」而不是公式（如「1/2 千克」）。"""

    index = end
    while index < len(text) and text[index] in " \t":
        index += 1
    return index < len(text) and bool(_CJK_RE.match(text[index]))


def _build_span(kind: str, match: re.Match[str], masked: str) -> BareSpan | None:
    """把一次正则命中整理成 `BareSpan`；不可靠的命中返回 None。"""

    groups = {key: value for key, value in match.groupdict().items() if value is not None}
    fragment = match.group(0).strip()
    if not fragment or _has_cjk(fragment):
        return None

    if kind == "fraction":
        # 日期 2026/10/28 不是分数
        if _DATE_RE.match(masked[match.start() : match.start() + 12]):
            return None
    if kind == "mixed":
        # 选项编号（B2 / 2B）不是公式
        if _OPTION_LABEL_RE.match(groups.get("tok", "")):
            return None

    if kind == "power":
        fragment = f"{groups['base']}^{groups['exp']}"
    elif kind == "subscript":
        fragment = f"{groups['base']}_{groups['sub']}"
    elif kind == "trig":
        fragment = match.group(0).strip()
    elif kind == "geometry":
        fragment = f"{groups['sym']}{groups['name']}"

    return BareSpan(
        fragment=fragment,
        start=match.start(),
        end=match.end(),
        kind=kind,
        confidence=_CONFIDENCE[kind],
        reason=_REASONS[kind],
        groups=groups,
    )


def _bare_spans(text: str) -> list[BareSpan]:
    """找出所有裸公式（只看 `$...$` 之外的部分）。"""

    if not text:
        return []
    masked = _mask_math(text)
    claimed: list[tuple[int, int]] = []
    found: list[BareSpan] = []

    def overlaps(start: int, end: int) -> bool:
        return any(not (end <= begin or start >= stop) for begin, stop in claimed)

    for kind, pattern in _PATTERN_ORDER:
        for match in pattern.finditer(masked):
            if overlaps(match.start(), match.end()):
                continue
            span = _build_span(kind, match, masked)
            if span is None:
                continue
            claimed.append((span.start, span.end))
            found.append(span)

    found.sort(key=lambda span: span.start)
    return found


def find_bare_math(text: str) -> list[str]:
    """列出题干里的「裸公式」：每条给出片段、位置与原因。

    位置是 1 起的字符下标，方便师者直接在原文中定位。
    置信度低的条目（如字母+数字相邻）只提示、供人工判断。
    """

    return [
        f"{span.fragment}（第 {span.start + 1} 字）：{span.reason}"
        for span in _bare_spans(text)
    ]


# ---------- 校验 ----------

def validate_latex(text: str, *, subject: str) -> list[str]:
    """理科题干的 LaTeX 校验：返回问题列表，空列表表示通过。

    非理科（语文/英语/政治/历史等）不强制，直接返回空列表。
    """

    if not is_science_subject(subject):
        return []

    problems: list[str] = []
    for issue in check_balanced(text):
        problems.append(f"题干 LaTeX 排版有问题：{issue}")

    for span in _bare_spans(text):
        # 「1/2 千克」这类带中文量词的写法不当成问题（宁可漏报也别误伤）
        if span.kind == "fraction" and _next_char_is_cjk(text, span.end):
            continue
        problems.append(f"题干含未包裹的公式：{span.fragment}（第 {span.start + 1} 字）—— {span.reason}")

    return problems


def is_science_subject(subject: str) -> bool:
    """是否按理科口径强制 LaTeX（数学/物理/化学；文科不强制）。"""

    text = (subject or "").strip()
    if not text:
        return False
    if text in SCIENCE_SUBJECT_ALIASES:
        return True
    return any(keyword in text for keyword in SCIENCE_SUBJECT_KEYWORDS)


def check_balanced(text: str) -> list[str]:
    """检查 LaTeX 排版是否自洽：`{}` 配对、`$` 配对、`\\left`/`\\right` 配对。

    括号不配对会直接让渲染炸掉，所以必须报错。
    """

    problems: list[str] = []
    if not text:
        return problems

    # `$` 计数（跳过转义的 `\$`）
    dollars = 0
    index = 0
    while index < len(text):
        char = text[index]
        if char == "\\" and index + 1 < len(text):
            index += 2
            continue
        if char == "$":
            dollars += 1
        index += 1
    if dollars % 2:
        problems.append(f"公式分隔符 $ 不成对（全文共 {dollars} 个 $）")

    # 花括号配对（`\{`、`\}` 是转义，不算）
    depth = 0
    extra_brace = False
    index = 0
    while index < len(text):
        char = text[index]
        if char == "\\" and index + 1 < len(text):
            index += 2
            continue
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth < 0:
                extra_brace = True
                break
        index += 1
    if extra_brace:
        problems.append("花括号不配对：多出一个 '}'")
    elif depth > 0:
        problems.append(f"花括号不配对：缺少 {depth} 个 '}}'")

    # \left 与 \right 配对
    lefts = len(re.findall(r"\\left(?![a-zA-Z])", text))
    rights = len(re.findall(r"\\right(?![a-zA-Z])", text))
    if lefts != rights:
        problems.append(f"\\left 与 \\right 不配对（\\left {lefts} 个，\\right {rights} 个）")

    return problems


# ---------- 归一化 ----------

def _strip_braces(value: str) -> str:
    return value[1:-1] if value.startswith("{") and value.endswith("}") else value


def _to_latex(span: BareSpan) -> str | None:
    """把一段裸公式改写成 LaTeX 源码；拿不准就返回 None（不改）。"""

    groups = span.groups
    if span.kind == "power":
        return f"{groups['base']}^{{{_strip_braces(groups['exp'])}}}"
    if span.kind == "subscript":
        return f"{groups['base']}_{{{_strip_braces(groups['sub'])}}}"
    if span.kind == "sqrt":
        return f"\\sqrt{{{groups['arg']}}}"
    if span.kind == "fraction":
        return f"\\frac{{{groups['num']}}}{{{groups['den']}}}"
    if span.kind == "trig":
        arg = groups["arg"].strip()
        if arg.endswith("°"):
            arg = f"{arg[:-1]}^\\circ"
        return f"\\{groups['name']} {arg}".strip()
    if span.kind == "geometry":
        symbols = {"∠": "\\angle", "△": "\\triangle", "▽": "\\triangledown", "⊥": "\\perp", "∥": "\\parallel"}
        return f"{symbols[groups['sym']]} {groups['name']}"
    return None


def normalize_stem(text: str, *, subject: str) -> tuple[str, list[str]]:
    """把明显的裸公式包上 `$...$`，返回（归一后的题干, 说明列表）。

    保守：只动高置信度的片段（幂、下标、根号、三角函数、几何记号），
    以及后面不跟中文的分数；拿不准的一律不动（宁可漏包）。
    """

    if not text or not is_science_subject(subject):
        return text, []

    edits: list[tuple[int, int, str]] = []
    for span in _bare_spans(text):
        if span.confidence == "low":
            continue
        if span.kind == "fraction" and _next_char_is_cjk(text, span.end):
            continue
        latex = _to_latex(span)
        if not latex:
            continue
        edits.append((span.start, span.end, f"${latex}$"))

    if not edits:
        return text, []

    notes: list[str] = []
    normalized = text
    for start, end, replacement in reversed(edits):
        original = text[start:end]
        normalized = normalized[:start] + replacement + normalized[end:]
        notes.append(f"已把 {original} 规范为 {replacement}")
    notes.reverse()
    return normalized, notes
