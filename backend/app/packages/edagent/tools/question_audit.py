"""题目质量审计（确定性规则，不调模型）。

专门针对 PDF/OCR 切题后最常见的「信息在转换中丢失」问题：

- 漏公式（MISSING_FORMULA）：动词/连词后面直接跟标点、空 LaTeX、括号/美元符不配对等；
- 漏选项（MISSING_OPTIONS）：选择题选项少于 4 个、编号不连续、选项粘连或题干是选择题却没有选项；
- 漏图（MISSING_FIGURE）：题干出现「如图/图中/图甲」等引用，却没有绑定原图；
- 题图绑定可疑（FIGURE_BINDING）：有图但题干没引用图（可能串题）、单题绑定过多张图、
  引用图甲/图乙但图数量对不上、绑定图片文件缺失等。

所有问题都带 ``code``、``severity``（error/warning）、``message`` 与 ``evidence``，
供自检接口、导入报告与题库巡检直接使用。
"""

from __future__ import annotations

import re
from typing import Any

TOOL_VERSION = "question_audit@1.0.0"

CHOICE_TYPES = {"single_choice", "multi_choice"}
LETTERS = "ABCDEFGH"

# 「为．」「经过点，」这类：连接词/动词后面直接跟标点 → 中间原本应有公式或数值
_VERB_PUNCT_RE = re.compile(
    r"(?:(?:经过|交于|位于)\s*(?:点|直线|函数|原点|曲线|[A-Za-z])?|"
    r"等于|代入|解得|可得|得到|求得|联立|化简得|"
    r"(?:表达式|解析式|函数|方程|直线|抛物线|双曲线|原式|结果|答案|长|宽|高|面积|周长|体积|"
    r"半径|直径|坐标|距离|速度|加速度|角度|度数|值|比值|概率|平均数|中位数|众数|方差)为)"
    r"\s*[,，。；;．.、]"
)
# 「为．」「是．」：排除"但是/于是/可是/只是/总是/要是/倒是"这类正常词
_BARE_BE_PUNCT_RE = re.compile(r"(?<![但于可只总要倒])[为是得]\s*[,，。；;．.、]")
_CONSECUTIVE_PUNCT_RE = re.compile(r"[,，。；;、]{2,}")
_DANGLING_FILL_RE = re.compile(r"(?:求出|求|则|故|所以|因此)\s*[,，。；;．.]")
_PLACEHOLDER_RE = re.compile(r"【缺[^】]*】|【\s*】|�|□{2,}")
_EMPTY_MATH_RE = re.compile(r"\$\s*\$|\\\(\s*\\\)|\\\[\s*\\\]")
# 选项文本像没展开的公式片段
_OPTION_TRUNCATED_RE = re.compile(r"(?:[=＝+\-*/^]|为|是|得|等于)\s*$")
_OPTION_MERGED_RE = re.compile(r"[A-D]\s*[.、．)）]\s*[\u4e00-\u9fff]")

_FIGURE_REF_RE = re.compile(
    r"如图|图中|图示|如图\s*[0-9一二三四五六七八九十]+|图\s*[甲乙丙丁]|图\s*[0-9]+|见图|下图|上图|"
    r"图像|图象|曲线图|装置图|原理图|受力图|示意图"
)
_SUBFIG_RE = re.compile(r"图\s*([甲乙丙丁]|[0-9]+)")


def _issue(code: str, severity: str, message: str, evidence: str = "") -> dict[str, Any]:
    return {"code": code, "severity": severity, "message": message, "evidence": evidence}


def _snippet(text: str, start: int, end: int, pad: int = 8) -> str:
    left = max(0, start - pad)
    right = min(len(text), end + pad)
    return text[left:right].replace("\n", " ")


def find_formula_gaps(stem: str, options: list[dict[str, str]] | None = None) -> list[dict[str, Any]]:
    """查找题干/选项里疑似在 OCR/PDF 转文本时丢失的公式或数值。"""

    stem = stem or ""
    issues: list[dict[str, Any]] = []

    if stem.count("$") % 2 == 1:
        issues.append(_issue("MISSING_FORMULA", "error", "LaTeX 行内公式定界符 $ 不成对，公式可能被截断", stem[-40:]))
    for match in _EMPTY_MATH_RE.finditer(stem):
        issues.append(_issue("MISSING_FORMULA", "error", "出现空公式（$$ 或空 \\(\\)）", _snippet(stem, match.start(), match.end())))

    seen_spans: list[tuple[int, int]] = []
    for pattern in (_VERB_PUNCT_RE, _BARE_BE_PUNCT_RE):
        for match in pattern.finditer(stem):
            if any(start <= match.start() < end for start, end in seen_spans):
                continue
            seen_spans.append((match.start(), match.end()))
            issues.append(
                _issue(
                    "MISSING_FORMULA",
                    "error",
                    f"疑似漏公式/数值：「{match.group(0).strip()}」后直接是标点",
                    _snippet(stem, match.start(), match.end()),
                )
            )

    for match in _CONSECUTIVE_PUNCT_RE.finditer(stem):
        if any(start <= match.start() < end for start, end in seen_spans):
            continue
        issues.append(
            _issue("MISSING_FORMULA", "warning", "连续标点，中间内容可能丢失", _snippet(stem, match.start(), match.end()))
        )
    for match in _DANGLING_FILL_RE.finditer(stem):
        issues.append(
            _issue("MISSING_FORMULA", "warning", "「求/则/所以」后直接是标点，结果表达式可能丢失", _snippet(stem, match.start(), match.end()))
        )
    for match in _PLACEHOLDER_RE.finditer(stem):
        issues.append(_issue("MISSING_FORMULA", "error", "题干含占位符/乱码字符", match.group(0)))

    # 括号配对（中文括号按对算）
    for left, right, label in (("（", "）", "中文括号"), ("(", ")", "英文括号")):
        if stem.count(left) != stem.count(right):
            issues.append(_issue("MISSING_FORMULA", "warning", f"{label}不成对，公式/条件可能截断", f"{label} {stem.count(left)}/{stem.count(right)}"))

    for option in options or []:
        key = str(option.get("key") or "")
        text = str(option.get("text") or "").strip()
        if text and len(text) <= 1 and text in "+-*/=＝":
            issues.append(_issue("MISSING_FORMULA", "error", f"选项 {key} 只剩符号，公式丢失", text))
        elif text and _OPTION_TRUNCATED_RE.search(text):
            issues.append(
                _issue("MISSING_FORMULA", "warning", f"选项 {key} 以运算符/「为」结尾，公式可能不完整", text[-24:])
            )

    for option in options or []:
        key = str(option.get("key") or "")
        text = str(option.get("text") or "").strip()
        if len(text) >= 2 and not any(text.startswith(k) for k in ("A", "B", "C", "D")):
            # 选项内部又冒出 "B." 之类，说明两个选项粘在了一个里
            if re.search(r"[\s，,;；]\s*[B-H]\s*[.、．)）]\s*[\u4e00-\u9fff0-9]", text):
                issues.append(_issue("MISSING_OPTIONS", "warning", f"选项 {key} 疑似与后续选项粘连", text[:40]))

    return issues


def find_option_gaps(question_type: str, stem: str, options: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    """查找漏选项、编号不连续、选项不完整等问题。"""

    options = list(options or [])
    keys = [str(item.get("key") or "").strip().upper() for item in options if isinstance(item, dict)]
    texts = [str(item.get("text") or "").strip() for item in options if isinstance(item, dict)]
    stem = stem or ""
    issues: list[dict[str, Any]] = []
    is_choice = (question_type or "") in CHOICE_TYPES

    if is_choice:
        if not options:
            issues.append(_issue("MISSING_OPTIONS", "error", "选择题没有提取到任何选项（漏选项）", stem[-30:]))
            return issues
        expected = [LETTERS[i] for i in range(max(4, len(keys)))]
        missing = [k for k in expected if k not in keys]
        if missing:
            issues.append(
                _issue(
                    "MISSING_OPTIONS",
                    "error",
                    f"选择题选项不完整：缺 {'、'.join(missing)}（当前 {'、'.join(keys)}）",
                    " | ".join(texts)[:60],
                )
            )
        if len(options) < 4:
            issues.append(_issue("MISSING_OPTIONS", "error", f"选择题只有 {len(options)} 个选项（通常 4 个）", " | ".join(keys)))
        if len(keys) != len(set(keys)):
            issues.append(_issue("MISSING_OPTIONS", "error", "选项编号重复", " | ".join(keys)))
        # 顺序：按字母序排（仅提示）
        if keys and keys != sorted(keys):
            issues.append(_issue("MISSING_OPTIONS", "warning", "选项编号顺序异常", " | ".join(keys)))
        empties = [keys[i] if i < len(keys) else "?" for i, text in enumerate(texts) if not text]
        if empties:
            issues.append(_issue("MISSING_OPTIONS", "error", f"选项 {'、'.join(empties)} 内容为空（选项文字丢失）", ""))
        if len(set(texts)) != len(texts) and len(texts) > 1:
            issues.append(_issue("MISSING_OPTIONS", "warning", "存在内容完全相同的选项", ""))
    else:
        if not options and (question_type or "") in ("", "subjective"):
            tail = stem.strip()[-16:]
            ends_with_blank = bool(re.search(r"[（(]\s*[）)]\s*$", stem.strip()))
            ends_like_choice = bool(re.search(r"(正确的是|说法正确|结论正确|的是)\s*[（(]?\s*[）)]?\s*$", tail))
            if ends_with_blank or ends_like_choice:
                issues.append(
                    _issue(
                        "MISSING_OPTIONS",
                        "warning",
                        "题干以（ ）/「正确的是」结尾但未识别出选项，可能漏了选项",
                        stem[-30:],
                    )
                )
    return issues


def figure_reference_count(stem: str) -> int:
    """题干引用了几个图（至少 1 个）。"""

    stem = stem or ""
    if not _FIGURE_REF_RE.search(stem):
        return 0
    sub = set(_SUBFIG_RE.findall(stem))
    if sub:
        return max(1, len(sub))
    return 1


def find_figure_gaps(stem: str, image_count: int) -> list[dict[str, Any]]:
    """漏图 / 多图串题 / 图数量与题干引用对不上。"""

    stem = stem or ""
    refs = figure_reference_count(stem)
    issues: list[dict[str, Any]] = []
    if refs > 0 and image_count == 0:
        issues.append(
            _issue("MISSING_FIGURE", "error", "题干引用了图（如图/图甲等），但未绑定任何原图（漏图）", stem[:40])
        )
    if refs == 0 and image_count > 0:
        issues.append(
            _issue("FIGURE_BINDING", "warning", f"题干没有引用图，却绑定了 {image_count} 张图（可能串题）", "")
        )
    if image_count > 2 and refs <= 1:
        issues.append(
            _issue("FIGURE_BINDING", "warning", f"单题绑定了 {image_count} 张图，疑似跨题串图", "")
        )
    sub_figs = set(_SUBFIG_RE.findall(stem))
    if len(sub_figs) >= 2 and image_count and image_count < len(sub_figs):
        issues.append(
            _issue(
                "FIGURE_BINDING",
                "warning",
                f"题干引用了 {len(sub_figs)} 个子图（{'、'.join(sorted(sub_figs))}），只绑定了 {image_count} 张图",
                "",
            )
        )
    return issues


def audit_question(
    *,
    stem: str,
    options: list[dict[str, Any]] | None = None,
    question_type: str = "subjective",
    image_count: int = 0,
    missing_files: list[str] | None = None,
) -> dict[str, Any]:
    """一道题的完整确定性审计结果。"""

    issues = find_formula_gaps(stem, options) + find_option_gaps(question_type, stem, options) + find_figure_gaps(stem, image_count)
    for name in missing_files or []:
        issues.append(_issue("FIGURE_BINDING", "error", "绑定的原图文件缺失", str(name)))
    counts: dict[str, int] = {}
    for item in issues:
        counts[item["code"]] = counts.get(item["code"], 0) + 1
    errors = [item for item in issues if item["severity"] == "error"]
    return {
        "passed": not errors,
        "issues": issues,
        "counts": counts,
        "error_count": len(errors),
        "warning_count": len(issues) - len(errors),
        "tool_version": TOOL_VERSION,
    }
