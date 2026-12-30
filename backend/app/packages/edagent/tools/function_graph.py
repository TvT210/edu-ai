"""工具：函数图绘图指令（graph_spec）。

**确定性工具**：解析表达式 → 采样 → 计算关键点 → 输出前端可直接渲染的结构。
模型不参与画图，只在"由题目文字推断表达式"时给出参数，
表达式一旦确定，画图一律走本工具（工具优先于模型）。

支持表达式：x、二次/一次/反比例/三角/指数/对数等常见写法，
例如 `x**2 - 3*x + 2`、`sin(x)`、`1/x`、`2**(x)`、`log(x)`。
"""

from __future__ import annotations

import ast
import math
import re
from dataclasses import asdict, dataclass, field
from typing import Any

TOOL_VERSION = "function_graph@1.0.0"

_ALLOWED_FUNCS = {
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "sqrt": math.sqrt,
    "log": math.log,
    "log10": math.log10,
    "exp": math.exp,
    "abs": abs,
}
_ALLOWED_NAMES = {"x", "pi", "e"}


class ExpressionError(ValueError):
    """表达式非法或无法安全求值。"""


@dataclass(slots=True)
class GraphSpec:
    """绘图指令：前端只负责渲染，不再计算曲线。"""

    type: str = "function"
    expr: str = ""
    domain: list[float] = field(default_factory=lambda: [-10.0, 10.0])
    points: list[list[float]] = field(default_factory=list)
    key_points: list[dict[str, Any]] = field(default_factory=list)
    zeros: list[list[float]] = field(default_factory=list)
    axes: dict[str, Any] = field(default_factory=dict)
    labels: list[dict[str, Any]] = field(default_factory=list)
    tool_version: str = TOOL_VERSION


def _eval(node: ast.AST, x: float) -> float:
    if isinstance(node, ast.Expression):
        return _eval(node.body, x)
    if isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float)):
            return float(node.value)
        raise ExpressionError(f"不支持的常量：{node.value!r}")
    if isinstance(node, ast.Name):
        if node.id == "x":
            return x
        if node.id == "pi":
            return math.pi
        if node.id == "e":
            return math.e
        raise ExpressionError(f"未知符号：{node.id}")
    if isinstance(node, ast.UnaryOp):
        if isinstance(node.op, ast.UAdd):
            return _eval(node.operand, x)
        if isinstance(node.op, ast.USub):
            return -_eval(node.operand, x)
        raise ExpressionError("不支持的一元运算")
    if isinstance(node, ast.BinOp):
        left = _eval(node.left, x)
        right = _eval(node.right, x)
        if isinstance(node.op, ast.Add):
            return left + right
        if isinstance(node.op, ast.Sub):
            return left - right
        if isinstance(node.op, ast.Mult):
            return left * right
        if isinstance(node.op, ast.Div):
            if right == 0:
                raise ExpressionError("除零")
            return left / right
        if isinstance(node.op, ast.Pow):
            if left < 0 and not isinstance(node.right, ast.Constant):
                raise ExpressionError("负底数与非整数指数")
            return left**right
        raise ExpressionError("不支持的二元运算")
    if isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name) or node.func.id not in _ALLOWED_FUNCS:
            raise ExpressionError("仅支持 sin/cos/tan/sqrt/log/log10/exp/abs")
        if node.keywords:
            raise ExpressionError("不支持关键字参数")
        args = [_eval(a, x) for a in node.args]
        return _ALLOWED_FUNCS[node.func.id](*args)
    raise ExpressionError("表达式结构不支持")


_LEADING_EQ = re.compile(r"^\s*[yf]\s*(\(\s*x\s*\))?\s*=\s*")


def _parse(expr: str) -> ast.Expression:
    normalized = expr.strip().replace("^", "**").replace("×", "*").replace("÷", "/")
    normalized = _LEADING_EQ.sub("", normalized)
    try:
        tree = ast.parse(normalized, mode="eval")
    except SyntaxError as exc:
        raise ExpressionError(f"表达式语法错误：{exc.msg}") from exc
    return tree


def _degree2_coeffs(tree: ast.Expression) -> tuple[float, float, float] | None:
    """把 ax^2+bx+c 形式的表达式解析成系数，供顶点计算使用。"""

    poly: dict[int, float] = {}

    def walk(node: ast.AST) -> None:
        if isinstance(node, ast.Expression):
            walk(node.body)
        elif isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub)):
            sign = 1.0 if isinstance(node.op, ast.Add) else -1.0
            walk(node.left)
            right_coeffs = _poly_of(node.right)
            if right_coeffs is None:
                raise ExpressionError("不是一元二次多项式")
            for deg, coef in right_coeffs.items():
                poly[deg] = poly.get(deg, 0.0) + sign * coef
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            inner = _poly_of(node.operand)
            if inner is None:
                raise ExpressionError("不是一元多项式")
            for deg, coef in inner.items():
                poly[deg] = poly.get(deg, 0.0) - coef
        else:
            coeffs = _poly_of(node)
            if coeffs is None:
                raise ExpressionError("不是一元多项式")
            for deg, coef in coeffs.items():
                poly[deg] = poly.get(deg, 0.0) + coef

    def _poly_of(node: ast.AST) -> dict[int, float] | None:
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return {0: float(node.value)}
        if isinstance(node, ast.Name) and node.id == "x":
            return {1: 1.0}
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            inner = _poly_of(node.operand)
            if inner is None:
                return None
            return {deg: -coef for deg, coef in inner.items()}
        if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub)):
            sign = 1.0 if isinstance(node.op, ast.Add) else -1.0
            left = _poly_of(node.left)
            right = _poly_of(node.right)
            if left is None or right is None:
                return None
            out = dict(left)
            for deg, coef in right.items():
                out[deg] = out.get(deg, 0.0) + sign * coef
            return out
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mult):
            left = _poly_of(node.left)
            right = _poly_of(node.right)
            if left is None or right is None:
                return None
            if set(left) == {0} and set(right) == {0}:
                return {0: left[0] * right[0]}
            if set(left) == {0}:
                return {deg: coef * left[0] for deg, coef in right.items()}
            if set(right) == {0}:
                return {deg: coef * right[0] for deg, coef in left.items()}
            return None
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Pow):
            base = _poly_of(node.left)
            if base is None:
                return None
            if set(base) == {1} and isinstance(node.right, ast.Constant):
                exp = node.right.value
                if exp == 2:
                    return {2: base[1]}
                if exp == 1:
                    return {1: base[1]}
                if exp == 0:
                    return {0: 1.0}
            return None
        return None

    try:
        walk(tree)
    except ExpressionError:
        return None
    a = poly.get(2, 0.0)
    b = poly.get(1, 0.0)
    c = poly.get(0, 0.0)
    if a == 0.0:
        return None
    return a, b, c


def _sample(tree: ast.Expression, xmin: float, xmax: float, count: int) -> list[list[float]]:
    points: list[list[float]] = []
    step = (xmax - xmin) / (count - 1)
    for i in range(count):
        x = xmin + i * step
        try:
            y = _eval(tree, x)
        except (ExpressionError, ValueError, ZeroDivisionError, OverflowError):
            continue
        if math.isfinite(y) and abs(y) < 1e6:
            points.append([round(x, 6), round(y, 6)])
    return points


def build_graph_spec(
    expr: str,
    *,
    domain: tuple[float, float] = (-10.0, 10.0),
    samples: int = 401,
    label: str = "",
) -> GraphSpec:
    """由表达式生成绘图指令。"""

    tree = _parse(expr)
    xmin, xmax = domain
    if xmax <= xmin:
        raise ExpressionError("定义域上限必须大于下限")

    points = _sample(tree, xmin, xmax, samples)
    if not points:
        raise ExpressionError("该表达式在给定定义域内没有有效取样点")

    zeros: list[list[float]] = []
    for i in range(len(points) - 1):
        (x1, y1), (x2, y2) = points[i], points[i + 1]
        if y1 == 0:
            zeros.append([x1, 0.0])
        elif y1 * y2 < 0:
            t = y1 / (y1 - y2)
            zeros.append([round(x1 + t * (x2 - x1), 6), 0.0])

    key_points: list[dict[str, Any]] = []
    coeffs = _degree2_coeffs(tree)
    if coeffs:
        a, b, c = coeffs
        h = -b / (2 * a)
        k = (4 * a * c - b * b) / (4 * a)
        key_points.append(
            {
                "type": "vertex",
                "x": round(h, 6),
                "y": round(k, 6),
                "label": f"顶点({round(h, 2)}, {round(k, 2)})",
            }
        )
        key_points.append(
            {
                "type": "axis",
                "x": round(-b / (2 * a), 6),
                "label": f"对称轴 x={round(-b / (2 * a), 2)}",
            }
        )
    else:
        # 一般情形：取局部极值点
        for i in range(1, len(points) - 1):
            x1, y1 = points[i - 1]
            x2, y2 = points[i]
            x3, y3 = points[i + 1]
            if (y1 < y2 < y3) or (y1 > y2 > y3):
                key_points.append(
                    {
                        "type": "extremum",
                        "x": x2,
                        "y": y2,
                        "label": f"极值点({round(x2, 2)}, {round(y2, 2)})",
                    }
                )
            if len(key_points) >= 4:
                break

    y_values = [p[1] for p in points]
    return GraphSpec(
        expr=expr.replace(" ", ""),
        domain=[xmin, xmax],
        points=points,
        key_points=key_points,
        zeros=zeros,
        axes={
            "x": {"min": xmin, "max": xmax},
            "y": {"min": round(min(y_values), 4), "max": round(max(y_values), 4)},
        },
        labels=([{"text": label, "x": xmin, "y": max(y_values)}] if label else []),
    )


def spec_to_dict(spec: GraphSpec) -> dict[str, Any]:
    return asdict(spec)
