"""教学工具域：可动函数图的参数绑定。

**工具优先于模型**：参数怎么绑到表达式上、每个参数能取什么值，全是确定性规则，
模型不参与画图（模型只在"由题目文字推断表达式"那一步有发言权）。

绑定方式：参数名是表达式里的合法标识符（如 `a*x**2 + b*x + c` 中的 `a`、`b`）。
取值时把参数替换成具体数字再交给 `function_graph` 工具采样，
响应里同时保留**符号表达式**，前端滑块拖动时只改参数值、重新取一次图。
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


class ParamError(ValueError):
    """参数不合法（名字非法、越界、步长非法）。"""


@dataclass(slots=True)
class ParamSpec:
    """一个可调参数。"""

    name: str
    value: float
    min: float
    max: float
    step: float = 1.0
    unit: str = ""

    def clamp(self, value: float) -> float:
        return max(self.min, min(self.max, value))


def parse_params(raw: list[dict[str, Any]] | None) -> list[ParamSpec]:
    """解析参数表：名字必须是合法标识符，值必须落在 [min, max] 内。"""

    specs: list[ParamSpec] = []
    for item in raw or []:
        name = str(item.get("name", "")).strip()
        if not IDENT_RE.match(name):
            raise ParamError(f"参数名不合法：{name!r}")
        try:
            value = float(item.get("value", 0))
            low = float(item.get("min", -10))
            high = float(item.get("max", 10))
            step = float(item.get("step", 1))
        except (TypeError, ValueError) as exc:
            raise ParamError(f"参数 {name} 的数值不合法") from exc
        if low >= high:
            raise ParamError(f"参数 {name} 的区间不合法：min 必须小于 max")
        if step <= 0:
            raise ParamError(f"参数 {name} 的步长必须为正")
        if not (low <= value <= high):
            value = max(low, min(high, value))
        specs.append(
            ParamSpec(
                name=name,
                value=value,
                min=low,
                max=high,
                step=step,
                unit=str(item.get("unit", "")),
            )
        )
    return specs


def substitute(expr: str, specs: list[ParamSpec]) -> str:
    """把参数替换成具体数值（只替换独立的标识符，不碰 `x` 与已有函数名）。"""

    if not specs:
        return expr
    out = expr
    for spec in specs:
        out = re.sub(rf"\b{re.escape(spec.name)}\b", _format_number(spec.value), out)
    return out


def _format_number(value: float) -> str:
    if value == int(value) and abs(value) < 1e15:
        return str(int(value))
    return f"{value:.10g}"


def param_payload(specs: list[ParamSpec]) -> list[dict[str, Any]]:
    """参数回传：前端滑块直接用这份数据渲染。"""

    return [
        {
            "name": spec.name,
            "value": spec.value,
            "min": spec.min,
            "max": spec.max,
            "step": spec.step,
            "unit": spec.unit,
        }
        for spec in specs
    ]
