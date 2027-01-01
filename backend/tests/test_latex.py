"""理科题目 LaTeX 规范的单元测试：剥离、裸公式检出、括号配对、归一化。

口径见 `docs/api-contract.md` §4「理科题目的 LaTeX 约定」。
这些用例都是纯函数，不碰数据库。
"""

from __future__ import annotations

from app.modules.exam.latex import (
    check_balanced,
    find_bare_math,
    has_latex,
    normalize_stem,
    strip_latex,
    validate_latex,
)


# ---------- strip_latex ----------

def test_strip_latex_removes_delimiters_but_keeps_content():
    assert strip_latex("已知 $x^2$ 求值") == "已知 x^2 求值"
    assert strip_latex("$$\\frac{1}{2}$$") == "1/2"


def test_strip_latex_translates_commands_to_readable_text():
    assert strip_latex("$\\frac{1}{2}$") == "1/2"
    assert strip_latex("$\\sqrt{x}$") == "√x"
    assert strip_latex("$x^{2}$") == "x^2"
    assert strip_latex("$a_{1}$") == "a_1"


def test_strip_latex_keeps_plain_text_untouched():
    plain = "下列说法正确的是（多选）"
    assert strip_latex(plain) == plain


def test_strip_latex_handles_empty_text():
    assert strip_latex("") == ""


# ---------- has_latex ----------

def test_has_latex_detects_math_and_commands():
    assert has_latex("求 $x$ 的值") is True
    assert has_latex("用 \\frac{1}{2} 表示") is True
    assert has_latex("下列说法正确的是") is False


# ---------- find_bare_math ----------

def test_find_bare_math_detects_power_and_subscript():
    hits = find_bare_math("已知 x^2 与 a_1 的值")
    assert any("x^2" in hit for hit in hits)
    assert any("a_1" in hit for hit in hits)


def test_find_bare_math_detects_fraction():
    hits = find_bare_math("取 1/2 作为系数")
    assert any("1/2" in hit for hit in hits)


def test_find_bare_math_detects_sqrt():
    hits = find_bare_math("化简 √2 + √x")
    assert any("√2" in hit for hit in hits)
    assert any("√x" in hit for hit in hits)


def test_find_bare_math_detects_geometry_symbols():
    hits = find_bare_math("在 △ABC 中，∠ABC 等于 60°")
    assert any("∠ABC" in hit for hit in hits)
    assert any("△ABC" in hit for hit in hits)


def test_find_bare_math_detects_trig_and_log_case_insensitively():
    hits = find_bare_math("求 sin30° 与 LOG2 的值")
    assert any("sin30°" in hit for hit in hits)
    assert any("LOG2" in hit for hit in hits)


def test_find_bare_math_ignores_already_wrapped_formulas():
    assert find_bare_math("已知 $x^2$ 求 $y$") == []


def test_find_bare_math_reports_position_and_reason():
    hits = find_bare_math("已知 x^2 求值")
    assert hits
    assert "第" in hits[0] and "字" in hits[0]
    assert "LaTeX" in hits[0]


def test_find_bare_math_flags_fraction_with_chinese_unit_as_soft_hit():
    """「1/2 千克」这类带量词的写法只提示、不当成确定错误。"""

    hits = find_bare_math("取出 1/2 千克盐水")
    assert hits
    assert "可忽略" in hits[0]


# ---------- check_balanced ----------

def test_check_balanced_passes_valid_latex():
    assert check_balanced("已知 $x^{2}$，$\\left(\\frac{1}{2}\\right)$") == []


def test_check_balanced_reports_unbalanced_braces():
    problems = check_balanced("已知 $x^{2$")
    assert problems
    assert "花括号" in problems[0]


def test_check_balanced_reports_odd_dollar_count():
    problems = check_balanced("已知 $x^{2}$ 与 $y")
    assert problems
    assert "$" in problems[0]


def test_check_balanced_reports_unbalanced_left_right():
    problems = check_balanced("$\\left(x$")
    assert problems
    assert "left" in problems[0]


# ---------- validate_latex ----------

def test_validate_latex_flags_bare_formula_for_science():
    problems = validate_latex("已知 x^2 求 y 的值", subject="数学")
    assert problems
    assert "未包裹的公式" in problems[0]
    assert "x^2" in problems[0]


def test_validate_latex_is_silent_for_humanities():
    assert validate_latex("已知 x^2 求 y 的值", subject="语文") == []
    assert validate_latex("已知 x^2 求 y 的值", subject="英语") == []


def test_validate_latex_accepts_wrapped_formula():
    assert validate_latex("已知 $x^{2}$ 求 $y$", subject="数学") == []


# ---------- normalize_stem ----------

def test_normalize_stem_wraps_bare_power():
    normalized, notes = normalize_stem("已知 x^2 求值", subject="数学")
    assert normalized == "已知 $x^{2}$ 求值"
    assert notes


def test_normalize_stem_wraps_fraction_and_sqrt():
    normalized, _notes = normalize_stem("化简 √2 与 1/2", subject="数学")
    assert "$\\sqrt{2}$" in normalized
    assert "$\\frac{1}{2}$" in normalized


def test_normalize_stem_is_conservative_with_chinese_units():
    """拿不准就不动：宁可漏包，也不要把中文包进公式。"""

    original = "取出 1/2 千克盐水"
    normalized, notes = normalize_stem(original, subject="数学")
    assert normalized == original
    assert notes == []


def test_normalize_stem_leaves_wrapped_formulas_untouched():
    original = "已知 $x^{2}$ 求 $y$"
    normalized, notes = normalize_stem(original, subject="数学")
    assert normalized == original
    assert notes == []


def test_normalize_stem_skips_non_science_subject():
    original = "已知 x^2 求值"
    normalized, notes = normalize_stem(original, subject="语文")
    assert normalized == original
    assert notes == []
