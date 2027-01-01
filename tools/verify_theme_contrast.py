"""校验 4 套配色的对比度是否达标（WCAG 2 公式）。

用法：
    python tools/verify_theme_contrast.py

背景：配色是"不刺眼 + 看得清"两头都要满足的事——只靠眼睛看很容易漏掉弱化文字、
警告色这类低对比项。本脚本直接读 `frontend/src/app/globals.css` 里的语义令牌，
逐对计算对比度并给出结论；不达标时退出码非 0。

阈值说明：
- 正文/次要文字：≥ 4.5:1（WCAG AA 正文）
- 弱化文字、状态色、图标类：≥ 3:1（WCAG AA 大字与非文字）
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS_PATH = ROOT / "frontend" / "src" / "app" / "globals.css"

THEME_RE = re.compile(r'\[data-theme="(\w+)"\]')
TOKEN_RE = re.compile(r"^--([a-z0-9-]+):\s*(\d+)\s+(\d+)\s+(\d+)\s*;")

PAIRS = [
    ("正文 / 背景", "fg", "bg", 4.5),
    ("次要文字 / 背景", "muted", "bg", 4.5),
    ("弱化文字 / 背景", "subtle", "bg", 3.0),
    ("正文 / 卡片", "fg", "surface", 4.5),
    ("次要文字 / 卡片", "muted", "surface", 4.5),
    ("主按钮文字 / 主色", "primary-fg", "primary", 4.5),
    ("强调文字 / 强调色", "accent-fg", "accent", 4.5),
    ("主色 / 背景", "primary", "bg", 3.0),
    ("成功 / 背景", "success", "bg", 3.0),
    ("警告 / 背景", "warning", "bg", 3.0),
    ("错误 / 背景", "danger", "bg", 3.0),
    ("主色 / 主色柔底", "primary", "primary-soft", 3.0),
    ("警告 / 警告柔底", "warning", "warning-soft", 3.0),
]


def parse_themes() -> dict[str, dict[str, tuple[int, int, int]]]:
    """按行解析：遇到 `[data-theme="x"] {` 记下当前主题，遇到 `}` 结束。"""

    themes: dict[str, dict[str, tuple[int, int, int]]] = {}
    current: str | None = None
    for raw in CSS_PATH.read_text(encoding="utf-8").splitlines():
        line = re.sub(r"/\*.*?\*/", "", raw).strip()
        hit = THEME_RE.search(line)
        if hit and line.endswith("{"):
            current = hit.group(1)
            themes.setdefault(current, {})
            continue
        if line == "}":
            current = None
            continue
        if current is None:
            continue
        token = TOKEN_RE.match(line)
        if token:
            name, r, g, b = token.groups()
            themes[current][name] = (int(r), int(g), int(b))
    return themes


def luminance(rgb: tuple[int, int, int]) -> float:
    def channel(value: int) -> float:
        c = value / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (channel(v) for v in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def ratio(a: tuple[int, int, int], b: tuple[int, int, int]) -> float:
    la, lb = luminance(a), luminance(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def main() -> int:
    themes = parse_themes()
    if not themes:
        print(f"没解析到主题：{CSS_PATH}")
        return 1

    problems: list[str] = []
    for name, tokens in themes.items():
        print(f"\n=== {name}（{len(tokens)} 个令牌） ===")
        for label, fg_key, bg_key, need in PAIRS:
            fg, bg = tokens.get(fg_key), tokens.get(bg_key)
            if not fg or not bg:
                problems.append(f"{name}: {label} 缺少令牌 {fg_key}/{bg_key}")
                print(f"  [??] {label}: 缺少令牌")
                continue
            value = ratio(fg, bg)
            ok = value >= need
            if not ok:
                problems.append(f"{name}: {label} {value:.2f}:1 < {need}:1")
            print(f"  [{'OK ' if ok else '不足'}] {label:<16} {value:5.2f}:1（要求 ≥ {need}）")

    if problems:
        print("\n发现不达标项：")
        for item in problems:
            print("  -", item)
        return 1
    print("\n4 套配色的对比度全部达标")
    return 0


if __name__ == "__main__":
    sys.exit(main())
