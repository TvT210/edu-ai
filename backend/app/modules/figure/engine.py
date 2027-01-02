"""复合制图引擎：统一图形规格 → 算好的图（纯函数，好测）。

口径来源：`docs/structured/figure-spec.json`（figure-spec@1.0.0）。

职责边界：
- 本模块只做**确定性计算**：采样、零点、关键点、函数两两交点、刻度与坐标轴建议、合法性校验；
- 前端只渲染不计算；模型只在"从题干猜图"那一步有发言权（见 `service.py`）。

复用既有件（不重写表达式解析）：
- `edagent.tools.function_graph`：表达式解析、采样、零点、关键点；
- `app.modules.tools.params`：参数解析与代入。

对外只暴露三个稳定入口：
- `validate_figure(spec) -> list[str]`：返回问题列表，空列表表示通过；
- `build_figure(spec) -> dict`：返回算好的图；
- `figure_for_question(spec) -> dict`：把题目用的图裁剪成子集（去掉交互参数）并复校。
"""

from __future__ import annotations

import ast
import math
import re
from typing import Any

from app.modules.tools.params import ParamError, param_payload, parse_params, substitute
from edagent.tools import function_graph
from edagent.tools.function_graph import ExpressionError, build_graph_spec

TOOL_VERSION = "figure@2.0.0"

#: 图形种类（与 figure-spec.json 的 kinds 一致）
#: diagram：物理/工程示意图（不画坐标轴，用 arrows/ellipses/polylines/fulcrums 等描述装置与受力）
KINDS: tuple[str, ...] = ("coordinate", "geometry", "hybrid", "diagram")
#: 线型
STYLES: tuple[str, ...] = ("solid", "dashed")
#: 语义色名（前端映射到当前主题的令牌，不是色值）
TOKENS: tuple[str, ...] = (
    "primary",
    "accent",
    "success",
    "warning",
    "danger",
    "info",
    "muted",
)
#: 标注锚点
ANCHORS: tuple[str, ...] = ("ne", "nw", "se", "sw", "n", "s", "e", "w")
#: 标记种类
MARK_KINDS: tuple[str, ...] = ("right_angle",)

#: 每条函数的采样点数（与 function_graph 工具一致）
SAMPLES = 401
#: 默认视窗
DEFAULT_RANGE = (-10.0, 10.0)

_IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


class FigureError(ValueError):
    """图形规格不合法：`problems` 里是逐条问题。"""

    def __init__(self, problems: list[str]) -> None:
        super().__init__("；".join(problems))
        self.problems = list(problems)


# ---------- 基础工具 ----------

def parse_expression(expr: str) -> ast.Expression:
    """复用既有表达式解析（`edagent.tools.function_graph`）。

    复合图不另写一套解析器：函数图的语法就是这里 `expr` 的语法。
    """

    return function_graph._parse(expr)


def eval_expression(tree: ast.Expression, x: float) -> float:
    """复用既有表达式求值（同上）。"""

    return function_graph._eval(tree, x)


def nice_step(span: float, count: int = 6) -> float:
    """好看的刻度间隔：1 / 2 / 5 × 10^n。"""

    if not math.isfinite(span) or span <= 0 or count <= 0:
        return 1.0
    raw = span / count
    magnitude = 10 ** math.floor(math.log10(raw))
    normalized = raw / magnitude
    if normalized < 1.5:
        factor = 1
    elif normalized < 3:
        factor = 2
    elif normalized < 7:
        factor = 5
    else:
        factor = 10
    return factor * magnitude


def nice_range(low: float, high: float, count: int = 6) -> tuple[float, float, float]:
    """把区间外扩到刻度整数倍，返回 (min, max, step)。"""

    if not (math.isfinite(low) and math.isfinite(high)):
        low, high = DEFAULT_RANGE
    if high <= low:
        high = low + 1.0
    step = nice_step(high - low, count)
    return (
        math.floor(low / step) * step,
        math.ceil(high / step) * step,
        step,
    )


def tick_values(low: float, high: float, step: float) -> list[float]:
    """区间内落在刻度网格上的刻度值。"""

    if step <= 0 or high <= low:
        return []
    start = math.ceil(low / step) * step
    values: list[float] = []
    value = start
    while value <= high + step * 1e-9:
        values.append(round(value, 10))
        value += step
    return values


def _numeric(value: Any) -> float | None:
    """把任意输入转成有限浮点数；转不了返回 None。"""

    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        result = float(value)
        return result if math.isfinite(result) else None
    if isinstance(value, str):
        try:
            result = float(value.strip())
        except ValueError:
            return None
        return result if math.isfinite(result) else None
    return None


def _pair(value: Any) -> tuple[float, float] | None:
    """把 [x, y] 形式的输入转成坐标对。"""

    if isinstance(value, (list, tuple)) and len(value) == 2:
        x = _numeric(value[0])
        y = _numeric(value[1])
        if x is not None and y is not None:
            return (x, y)
    return None


def _axis_range(raw: Any) -> tuple[float, float] | None:
    """读取 axes.x / axes.y 的区间。"""

    if not isinstance(raw, dict):
        return None
    low = _numeric(raw.get("min"))
    high = _numeric(raw.get("max"))
    if low is None or high is None or high <= low:
        return None
    return (low, high)


def _in_view(
    x: float,
    y: float,
    x_range: tuple[float, float] | None,
    y_range: tuple[float, float] | None,
) -> bool:
    """坐标是否落在视窗内。"""

    if x_range is None or y_range is None:
        return True
    eps = 1e-9
    return (
        x_range[0] - eps <= x <= x_range[1] + eps
        and y_range[0] - eps <= y <= y_range[1] + eps
    )


def _coords_of(spec: dict[str, Any]) -> list[tuple[float, float]]:
    """收集图里所有几何对象的坐标（算包围盒 / 坐标轴建议用）。"""

    coords: list[tuple[float, float]] = []
    for point in spec.get("points") or []:
        if not isinstance(point, dict):
            continue
        x = _numeric(point.get("x"))
        y = _numeric(point.get("y"))
        if x is not None and y is not None:
            coords.append((x, y))
    for segment in spec.get("segments") or []:
        if not isinstance(segment, dict):
            continue
        for key in ("from", "to"):
            pair = _pair(segment.get(key))
            if pair is not None:
                coords.append(pair)
    for polygon in spec.get("polygons") or []:
        if not isinstance(polygon, dict):
            continue
        for item in polygon.get("points") or []:
            pair = _pair(item)
            if pair is not None:
                coords.append(pair)
    for circle in spec.get("circles") or []:
        if not isinstance(circle, dict):
            continue
        center = _pair(circle.get("center"))
        radius = _numeric(circle.get("radius"))
        if center is not None and radius is not None and radius > 0:
            coords.append((center[0] - radius, center[1] - radius))
            coords.append((center[0] + radius, center[1] + radius))
    for arrow in spec.get("arrows") or []:
        if not isinstance(arrow, dict):
            continue
        for key in ("from", "to"):
            pair = _pair(arrow.get(key))
            if pair is not None:
                coords.append(pair)
    for ellipse in spec.get("ellipses") or []:
        if not isinstance(ellipse, dict):
            continue
        center = _pair(ellipse.get("center"))
        rx = _numeric(ellipse.get("rx"))
        ry = _numeric(ellipse.get("ry"))
        if center is not None and rx is not None and ry is not None and rx > 0 and ry > 0:
            reach = max(rx, ry)
            coords.append((center[0] - reach, center[1] - reach))
            coords.append((center[0] + reach, center[1] + reach))
    for polyline in spec.get("polylines") or []:
        if not isinstance(polyline, dict):
            continue
        for item in polyline.get("points") or []:
            pair = _pair(item)
            if pair is not None:
                coords.append(pair)
    for fulcrum in spec.get("fulcrums") or []:
        if not isinstance(fulcrum, dict):
            continue
        at = _pair(fulcrum.get("at"))
        size = _numeric(fulcrum.get("size")) or 0.8
        if at is not None:
            coords.append((at[0] - size, at[1] - size))
            coords.append((at[0] + size, at[1]))
    for annotation in spec.get("annotations") or []:
        if not isinstance(annotation, dict):
            continue
        x = _numeric(annotation.get("x"))
        y = _numeric(annotation.get("y"))
        if x is not None and y is not None:
            coords.append((x, y))
    return coords


# ---------- 校验器 ----------

def _check_function(
    func: dict[str, Any],
    x_range: tuple[float, float] | None,
    y_range: tuple[float, float] | None,
) -> list[str]:
    """单条函数的合法性。"""

    problems: list[str] = []
    if not isinstance(func, dict):
        return ["functions 里有一条不是对象"]

    fid = str(func.get("id") or "（未命名函数）")
    expr = str(func.get("expr") or "").strip()
    if not expr:
        return [f"函数 {fid} 缺少表达式"]

    token = func.get("token")
    if token is not None and str(token) not in TOKENS:
        problems.append(f"函数 {fid} 的 token 不合法：{token}")

    domain = func.get("domain")
    if domain is not None:
        pair = _pair(domain)
        if pair is None:
            problems.append(f"函数 {fid} 的 domain 不合法：{domain}")

    params_raw = func.get("params") or []
    specs = []
    if params_raw:
        if not isinstance(params_raw, list):
            problems.append(f"函数 {fid} 的 params 必须是数组")
        else:
            try:
                specs = parse_params([dict(p) for p in params_raw if isinstance(p, dict)])
            except ParamError as exc:
                problems.append(f"函数 {fid} 的参数不合法：{exc}")
    for raw in params_raw if isinstance(params_raw, list) else []:
        if not isinstance(raw, dict):
            continue
        name = str(raw.get("name") or "")
        if not _IDENT_RE.match(name):
            problems.append(f"函数 {fid} 的参数名不合法：{name!r}")
            continue
        if not re.search(rf"\b{re.escape(name)}\b", expr):
            problems.append(f"函数 {fid} 的参数 {name} 没有出现在表达式里")
        low = _numeric(raw.get("min"))
        high = _numeric(raw.get("max"))
        value = _numeric(raw.get("value"))
        if low is not None and high is not None and low >= high:
            problems.append(f"函数 {fid} 的参数 {name} 区间不合法（min 必须小于 max）")
        if value is not None and low is not None and high is not None:
            if not (low <= value <= high):
                problems.append(f"函数 {fid} 的参数 {name} 取值 {value} 超出区间 [{low}, {high}]")

    try:
        parse_expression(substitute(expr, specs) if specs else expr)
    except ExpressionError as exc:
        problems.append(f"函数 {fid} 的表达式无法解析：{exc}")
    return problems


def _check_point(
    point: dict[str, Any],
    x_range: tuple[float, float] | None,
    y_range: tuple[float, float] | None,
) -> list[str]:
    problems: list[str] = []
    pid = str(point.get("id") or point.get("label") or "（未命名点）")
    x = _numeric(point.get("x"))
    y = _numeric(point.get("y"))
    if x is None or y is None:
        return [f"点 {pid} 的坐标不合法"]
    if not _in_view(x, y, x_range, y_range):
        problems.append(
            f"点 {pid} 的坐标 ({_fmt(x)}, {_fmt(y)}) 超出视窗 "
            f"x[{_fmt(x_range[0]) if x_range else '-'}, "
            f"{_fmt(x_range[1]) if x_range else '-'}] "
            f"y[{_fmt(y_range[0]) if y_range else '-'}, "
            f"{_fmt(y_range[1]) if y_range else '-'}]"
        )
    token = point.get("token")
    if token is not None and str(token) not in TOKENS:
        problems.append(f"点 {pid} 的 token 不合法：{token}")
    return problems


def _check_segment(
    segment: dict[str, Any],
    x_range: tuple[float, float] | None,
    y_range: tuple[float, float] | None,
) -> list[str]:
    problems: list[str] = []
    sid = str(segment.get("id") or "（未命名线段）")
    for key in ("from", "to"):
        pair = _pair(segment.get(key))
        if pair is None:
            problems.append(f"线段 {sid} 的 {key} 坐标不合法")
            continue
        if not _in_view(pair[0], pair[1], x_range, y_range):
            problems.append(
                f"线段 {sid} 的 {key} ({_fmt(pair[0])}, {_fmt(pair[1])}) 超出视窗"
            )
    style = segment.get("style")
    if style is not None and str(style) not in STYLES:
        problems.append(f"线段 {sid} 的 style 不合法：{style}")
    token = segment.get("token")
    if token is not None and str(token) not in TOKENS:
        problems.append(f"线段 {sid} 的 token 不合法：{token}")
    return problems


def _check_polygon(
    polygon: dict[str, Any],
    x_range: tuple[float, float] | None,
    y_range: tuple[float, float] | None,
) -> list[str]:
    problems: list[str] = []
    pid = str(polygon.get("id") or polygon.get("label") or "（未命名多边形）")
    vertices = polygon.get("points") or []
    if len(vertices) < 3:
        problems.append(f"多边形 {pid} 至少要 3 个顶点（当前 {len(vertices)} 个）")
    for index, item in enumerate(vertices):
        pair = _pair(item)
        if pair is None:
            problems.append(f"多边形 {pid} 的第 {index + 1} 个顶点坐标不合法")
            continue
        if not _in_view(pair[0], pair[1], x_range, y_range):
            problems.append(
                f"多边形 {pid} 的顶点 {index + 1} ({_fmt(pair[0])}, {_fmt(pair[1])}) 超出视窗"
            )
    token = polygon.get("token")
    if token is not None and str(token) not in TOKENS:
        problems.append(f"多边形 {pid} 的 token 不合法：{token}")
    return problems


def _check_circle(
    circle: dict[str, Any],
    x_range: tuple[float, float] | None,
    y_range: tuple[float, float] | None,
) -> list[str]:
    problems: list[str] = []
    cid = str(circle.get("id") or circle.get("label") or "（未命名圆）")
    center = _pair(circle.get("center"))
    if center is None:
        problems.append(f"圆 {cid} 的圆心坐标不合法")
    radius = _numeric(circle.get("radius"))
    if radius is None or radius <= 0:
        problems.append(f"圆 {cid} 的半径必须为正数")
    if center is not None and not _in_view(center[0], center[1], x_range, y_range):
        problems.append(
            f"圆 {cid} 的圆心 ({_fmt(center[0])}, {_fmt(center[1])}) 超出视窗"
        )
    token = circle.get("token")
    if token is not None and str(token) not in TOKENS:
        problems.append(f"圆 {cid} 的 token 不合法：{token}")
    return problems


def _check_arrow(
    arrow: dict[str, Any],
    x_range: tuple[float, float] | None,
    y_range: tuple[float, float] | None,
) -> list[str]:
    """力/速度等矢量箭头：起点终点坐标、长度非零、样式与色名合法。"""

    problems: list[str] = []
    aid = str(arrow.get("id") or "（未命名箭头）")
    ends: list[tuple[float, float]] = []
    for key in ("from", "to"):
        pair = _pair(arrow.get(key))
        if pair is None:
            problems.append(f"箭头 {aid} 的 {key} 坐标不合法")
            continue
        ends.append(pair)
        if not _in_view(pair[0], pair[1], x_range, y_range):
            problems.append(f"箭头 {aid} 的 {key} ({_fmt(pair[0])}, {_fmt(pair[1])}) 超出视窗")
    if len(ends) == 2 and abs(ends[0][0] - ends[1][0]) < 1e-9 and abs(ends[0][1] - ends[1][1]) < 1e-9:
        problems.append(f"箭头 {aid} 的长度不能为 0")
    style = arrow.get("style")
    if style is not None and str(style) not in STYLES:
        problems.append(f"箭头 {aid} 的 style 不合法：{style}")
    token = arrow.get("token")
    if token is not None and str(token) not in TOKENS:
        problems.append(f"箭头 {aid} 的 token 不合法：{token}")
    return problems


def _check_ellipse(
    ellipse: dict[str, Any],
    x_range: tuple[float, float] | None,
    y_range: tuple[float, float] | None,
) -> list[str]:
    problems: list[str] = []
    eid = str(ellipse.get("id") or ellipse.get("label") or "（未命名椭圆）")
    center = _pair(ellipse.get("center"))
    if center is None:
        problems.append(f"椭圆 {eid} 的圆心坐标不合法")
    rx = _numeric(ellipse.get("rx"))
    ry = _numeric(ellipse.get("ry"))
    if rx is None or ry is None or rx <= 0 or ry <= 0:
        problems.append(f"椭圆 {eid} 的 rx/ry 必须为正数")
    if center is not None:
        reach = max(rx or 0, ry or 0)
        for dx, dy in ((0, 0), (-reach, 0), (reach, 0), (0, -reach), (0, reach)):
            if not _in_view(center[0] + dx, center[1] + dy, x_range, y_range):
                problems.append(f"椭圆 {eid} 超出视窗")
                break
    rotation = ellipse.get("rotation")
    if rotation is not None and _numeric(rotation) is None:
        problems.append(f"椭圆 {eid} 的 rotation 必须是数字（角度制）")
    token = ellipse.get("token")
    if token is not None and str(token) not in TOKENS:
        problems.append(f"椭圆 {eid} 的 token 不合法：{token}")
    return problems


def _check_polyline(
    polyline: dict[str, Any],
    x_range: tuple[float, float] | None,
    y_range: tuple[float, float] | None,
) -> list[str]:
    problems: list[str] = []
    pid = str(polyline.get("id") or "（未命名折线）")
    points = polyline.get("points") or []
    if len(points) < 2:
        problems.append(f"折线 {pid} 至少要 2 个顶点（当前 {len(points)} 个）")
    for index, item in enumerate(points):
        pair = _pair(item)
        if pair is None:
            problems.append(f"折线 {pid} 的第 {index + 1} 个顶点坐标不合法")
            continue
        if not _in_view(pair[0], pair[1], x_range, y_range):
            problems.append(f"折线 {pid} 的顶点 {index + 1} 超出视窗")
    style = polyline.get("style")
    if style is not None and str(style) not in STYLES:
        problems.append(f"折线 {pid} 的 style 不合法：{style}")
    token = polyline.get("token")
    if token is not None and str(token) not in TOKENS:
        problems.append(f"折线 {pid} 的 token 不合法：{token}")
    return problems


def _check_fulcrum(
    fulcrum: dict[str, Any],
    x_range: tuple[float, float] | None,
    y_range: tuple[float, float] | None,
) -> list[str]:
    problems: list[str] = []
    fid = str(fulcrum.get("id") or fulcrum.get("label") or "（未命名支点）")
    at = _pair(fulcrum.get("at"))
    if at is None:
        problems.append(f"支点 {fid} 的 at 坐标不合法")
    elif not _in_view(at[0], at[1], x_range, y_range):
        problems.append(f"支点 {fid} 的坐标 ({_fmt(at[0])}, {_fmt(at[1])}) 超出视窗")
    size = _numeric(fulcrum.get("size"))
    if size is not None and size <= 0:
        problems.append(f"支点 {fid} 的 size 必须为正数")
    token = fulcrum.get("token")
    if token is not None and str(token) not in TOKENS:
        problems.append(f"支点 {fid} 的 token 不合法：{token}")
    return problems


def _check_annotation(annotation: dict[str, Any]) -> list[str]:
    problems: list[str] = []
    aid = str(annotation.get("id") or "（未命名标注）")
    text = str(annotation.get("text") or "").strip()
    if not text:
        problems.append(f"标注 {aid} 缺少文字")
    if _numeric(annotation.get("x")) is None or _numeric(annotation.get("y")) is None:
        problems.append(f"标注 {aid} 的坐标不合法")
    anchor = annotation.get("anchor")
    if anchor is not None and str(anchor) not in ANCHORS:
        problems.append(f"标注 {aid} 的 anchor 不合法：{anchor}")
    token = annotation.get("token")
    if token is not None and str(token) not in TOKENS:
        problems.append(f"标注 {aid} 的 token 不合法：{token}")
    return problems


def _check_mark(mark: dict[str, Any]) -> list[str]:
    problems: list[str] = []
    mid = str(mark.get("id") or "（未命名标记）")
    kind = str(mark.get("kind") or "")
    if kind not in MARK_KINDS:
        problems.append(f"标记 {mid} 的 kind 不合法：{kind}")
    if _numeric(mark.get("x")) is None or _numeric(mark.get("y")) is None:
        problems.append(f"标记 {mid} 的坐标不合法")
    size = _numeric(mark.get("size"))
    if size is not None and size <= 0:
        problems.append(f"标记 {mid} 的 size 必须为正数")
    return problems


def _fmt(value: float | None) -> str:
    if value is None:
        return "-"
    if float(value).is_integer():
        return str(int(value))
    return f"{value:.3g}"


def validate_figure(spec: dict) -> list[str]:
    """校验一份图形规格，返回问题列表；空列表表示通过。

    检查项：
    - `kind` 合法且与内容自洽（coordinate 必须有坐标系轴，geometry 必须有几何对象……）；
    - 每条函数的表达式能解析（复用既有表达式工具）；
    - 点 / 线段 / 多边形顶点 / 圆心的坐标落在 `axes` 视窗内；
    - 多边形至少 3 个顶点、圆半径为正；
    - 标注锚点、标记种类、语义色名合法。
    """

    if not isinstance(spec, dict):
        return ["图形规格必须是对象"]

    problems: list[str] = []
    kind = str(spec.get("kind") or "coordinate")
    if kind not in KINDS:
        problems.append(f"kind 不合法：{kind}（只能是 {', '.join(KINDS)}）")

    axes = spec.get("axes") if isinstance(spec.get("axes"), dict) else {}
    x_range = _axis_range(axes.get("x"))
    y_range = _axis_range(axes.get("y"))
    has_axes = x_range is not None and y_range is not None
    if axes and not has_axes:
        problems.append("axes 必须同时给出 x 与 y 的 min/max")

    functions = [f for f in (spec.get("functions") or []) if isinstance(f, dict)]
    points = [p for p in (spec.get("points") or []) if isinstance(p, dict)]
    segments = [s for s in (spec.get("segments") or []) if isinstance(s, dict)]
    polygons = [p for p in (spec.get("polygons") or []) if isinstance(p, dict)]
    circles = [c for c in (spec.get("circles") or []) if isinstance(c, dict)]
    arrows = [a for a in (spec.get("arrows") or []) if isinstance(a, dict)]
    ellipses = [e for e in (spec.get("ellipses") or []) if isinstance(e, dict)]
    polylines = [p for p in (spec.get("polylines") or []) if isinstance(p, dict)]
    fulcrums = [f for f in (spec.get("fulcrums") or []) if isinstance(f, dict)]
    geometry_count = (
        len(points) + len(segments) + len(polygons) + len(circles)
        + len(arrows) + len(ellipses) + len(polylines) + len(fulcrums)
    )

    # kind 与内容自洽
    if kind == "coordinate":
        if not has_axes:
            problems.append("coordinate 图必须给出 axes（x/y 区间）")
        if not functions and not points:
            problems.append("coordinate 图里既没有函数也没有点")
    elif kind == "geometry":
        if geometry_count == 0:
            problems.append("geometry 图里没有几何对象")
        if functions:
            problems.append("geometry 图里不应有函数（含函数请用 hybrid）")
    elif kind == "hybrid":
        if not has_axes:
            problems.append("hybrid 图必须给出 axes（x/y 区间）")
        if not functions:
            problems.append("hybrid 图里必须有函数")
        if geometry_count == 0:
            problems.append("hybrid 图里必须有几何对象")
    elif kind == "diagram":
        if geometry_count == 0:
            problems.append("diagram 图里没有图形对象")
        if functions:
            problems.append("diagram 图里不应有函数（坐标曲线请用 coordinate/hybrid）")

    # id 唯一
    ids: list[str] = []
    for group in (functions, points, segments, polygons, circles, arrows, ellipses, polylines, fulcrums):
        for item in group:
            item_id = str(item.get("id") or "")
            if item_id:
                ids.append(item_id)
    duplicates = sorted({item_id for item_id in ids if ids.count(item_id) > 1})
    if duplicates:
        problems.append(f"图形对象 id 重复：{', '.join(duplicates)}")

    for func in functions:
        problems.extend(_check_function(func, x_range, y_range))
    for point in points:
        problems.extend(_check_point(point, x_range, y_range))
    for segment in segments:
        problems.extend(_check_segment(segment, x_range, y_range))
    for polygon in polygons:
        problems.extend(_check_polygon(polygon, x_range, y_range))
    for circle in circles:
        problems.extend(_check_circle(circle, x_range, y_range))
    for arrow in arrows:
        problems.extend(_check_arrow(arrow, x_range, y_range))
    for ellipse in ellipses:
        problems.extend(_check_ellipse(ellipse, x_range, y_range))
    for polyline in polylines:
        problems.extend(_check_polyline(polyline, x_range, y_range))
    for fulcrum in fulcrums:
        problems.extend(_check_fulcrum(fulcrum, x_range, y_range))
    for annotation in spec.get("annotations") or []:
        if isinstance(annotation, dict):
            problems.extend(_check_annotation(annotation))
    for mark in spec.get("marks") or []:
        if isinstance(mark, dict):
            problems.extend(_check_mark(mark))

    return problems


# ---------- 计算 ----------

def _compute_function(
    raw: dict[str, Any],
    axes: dict[str, Any],
) -> tuple[dict[str, Any], ast.Expression | None]:
    """算一条函数：采样点、零点、关键点（复用 function_graph 工具）。"""

    fid = str(raw.get("id") or "f1")
    expr = str(raw.get("expr") or "").strip()
    label = str(raw.get("label") or "")
    token = str(raw.get("token")) if raw.get("token") in TOKENS else "primary"
    style = str(raw.get("style") or "solid")
    visible = bool(raw.get("visible", True))

    params_raw = raw.get("params") or []
    specs = []
    if isinstance(params_raw, list) and params_raw:
        try:
            specs = parse_params([dict(p) for p in params_raw if isinstance(p, dict)])
        except ParamError:
            specs = []
    evaluated = substitute(expr, specs) if specs else expr

    domain_pair = _pair(raw.get("domain"))
    if domain_pair is None:
        x_range = _axis_range(axes.get("x"))
        domain_pair = x_range if x_range is not None else DEFAULT_RANGE
    x_min, x_max = domain_pair

    entry: dict[str, Any] = {
        "id": fid,
        "expr": expr,
        "evaluated_expr": evaluated,
        "label": label,
        "style": style,
        "token": token,
        "visible": visible,
        "domain": [x_min, x_max],
        "params": param_payload(specs),
        "points": [],
        "zeros": [],
        "key_points": [],
    }

    try:
        graph = build_graph_spec(
            evaluated,
            domain=(x_min, x_max),
            samples=SAMPLES,
            label=label,
        )
    except ExpressionError as exc:
        entry["error"] = f"表达式无法解析：{exc}"
        return entry, None

    entry["points"] = graph.points
    entry["zeros"] = graph.zeros
    entry["key_points"] = graph.key_points
    try:
        tree = parse_expression(evaluated)
    except ExpressionError:
        tree = None
    return entry, tree


def _find_roots(
    tree_a: ast.Expression,
    tree_b: ast.Expression,
    low: float,
    high: float,
    *,
    steps: int = 2000,
) -> list[float]:
    """两条曲线在 [low, high] 内的交点 x 坐标：扫描 + 二分。"""

    def difference(x: float) -> float | None:
        try:
            return eval_expression(tree_a, x) - eval_expression(tree_b, x)
        except (ExpressionError, ValueError, ZeroDivisionError, OverflowError):
            return None

    roots: list[float] = []
    span = high - low
    if span <= 0:
        return roots
    step = span / steps
    previous_x = low
    previous = difference(low)
    if previous is not None and abs(previous) < 1e-12:
        roots.append(low)
    for index in range(1, steps + 1):
        current_x = low + index * step
        current = difference(current_x)
        if current is None:
            previous_x, previous = current_x, current
            continue
        if abs(current) < 1e-12:
            roots.append(current_x)
        elif previous is not None and previous * current < 0:
            roots.append(_bisect(difference, previous_x, current_x))
        previous_x, previous = current_x, current
    return roots


def _bisect(
    difference: Any,
    low: float,
    high: float,
    *,
    iterations: int = 80,
) -> float:
    """二分求根（函数值变号区间内）。"""

    left = low
    right = high
    f_left = difference(left)
    for _ in range(iterations):
        middle = (left + right) / 2
        f_middle = difference(middle)
        if f_middle is None:
            break
        if abs(f_middle) < 1e-14:
            return middle
        if f_left is not None and f_left * f_middle < 0:
            right = middle
        else:
            left = middle
            f_left = f_middle
        if right - left < 1e-12:
            break
    return (left + right) / 2


def _intersections(
    functions: list[dict[str, Any]],
    trees: dict[str, ast.Expression],
) -> list[dict[str, Any]]:
    """函数两两交点，按 x 排序去重。"""

    result: list[dict[str, Any]] = []
    visible = [f for f in functions if f.get("visible", True)]
    for i in range(len(visible)):
        for j in range(i + 1, len(visible)):
            first = visible[i]
            second = visible[j]
            tree_a = trees.get(str(first.get("id")))
            tree_b = trees.get(str(second.get("id")))
            if tree_a is None or tree_b is None:
                continue
            low = max(float(first["domain"][0]), float(second["domain"][0]))
            high = min(float(first["domain"][1]), float(second["domain"][1]))
            if high <= low:
                continue
            for root in _find_roots(tree_a, tree_b, low, high):
                try:
                    y = (eval_expression(tree_a, root) + eval_expression(tree_b, root)) / 2
                except (ExpressionError, ValueError, ZeroDivisionError, OverflowError):
                    continue
                if not (math.isfinite(root) and math.isfinite(y)):
                    continue
                if any(abs(item["x"] - root) < 1e-6 for item in result):
                    continue
                result.append(
                    {
                        "x": round(root, 6),
                        "y": round(y, 6),
                        "functions": [str(first.get("id")), str(second.get("id"))],
                    }
                )
    result.sort(key=lambda item: item["x"])
    return result


def _axes_usable(raw: Any) -> bool:
    """坐标系轴是否可用（x/y 区间都在）。"""

    if not isinstance(raw, dict):
        return False
    for key in ("x", "y"):
        if _axis_range(raw.get(key)) is None:
            return False
    return True


def complete_axes(spec: dict) -> dict:
    """规格里没有（或给得不能用）坐标系轴时，按数据算一份补上。

    出题流程常见用法：模型给的图常常只给表达式和点，坐标轴由数据推。
    返回的是**新字典**（不改动入参）。
    """

    if not isinstance(spec, dict):
        raise FigureError(["图形规格必须是对象"])
    out = dict(spec)
    if _axes_usable(out.get("axes")):
        return out
    computed = build_figure(out)
    out["axes"] = {
        "x": {
            "min": computed["axes"]["x"]["min"],
            "max": computed["axes"]["x"]["max"],
            "label": computed["axes"]["x"]["label"],
        },
        "y": {
            "min": computed["axes"]["y"]["min"],
            "max": computed["axes"]["y"]["max"],
            "label": computed["axes"]["y"]["label"],
        },
        "grid": True,
        "origin": True,
        "show": str(out.get("kind") or "coordinate") != "diagram",
        "unit_x": 1.0,
        "unit_y": 1.0,
    }
    return out


def build_figure(spec: dict) -> dict:
    """把图形规格算成可直接渲染的图。

    返回：`kind` / `title` / `axes`（生效区间）/ `axes_suggested`（数据驱动的 nice 区间）/
    `functions[]`（含 `points`/`zeros`/`key_points`/`params`）/ 几何对象透传 /
    `intersections` / `ticks`（刻度间隔与刻度值）/ `problems` / `tool_version`。

    注意：本函数**不抛异常**（除了输入不是对象），语义问题都记在 `problems` 里，
    方便调用方（出题流程）先 `validate_figure` 再决定用不用。
    """

    if not isinstance(spec, dict):
        raise FigureError(["图形规格必须是对象"])

    problems = validate_figure(spec)
    axes_in = spec.get("axes") if isinstance(spec.get("axes"), dict) else {}

    functions: list[dict[str, Any]] = []
    trees: dict[str, ast.Expression] = {}
    data_x: list[float] = []
    data_y: list[float] = []
    for raw in spec.get("functions") or []:
        if not isinstance(raw, dict):
            continue
        entry, tree = _compute_function(raw, axes_in)
        functions.append(entry)
        if tree is not None:
            trees[str(entry.get("id"))] = tree
        for point in entry["points"]:
            data_x.append(point[0])
            data_y.append(point[1])

    for x, y in _coords_of(spec):
        data_x.append(x)
        data_y.append(y)

    has_functions = bool(functions)
    if data_x and data_y:
        x_low, x_high = min(data_x), max(data_x)
        y_low, y_high = min(data_y), max(data_y)
        if has_functions:
            x_low, x_high = min(x_low, 0.0), max(x_high, 0.0)
            y_low, y_high = min(y_low, 0.0), max(y_high, 0.0)
        suggested_x_low, suggested_x_high, suggested_x_step = nice_range(x_low, x_high, 6)
        suggested_y_low, suggested_y_high, suggested_y_step = nice_range(y_low, y_high, 6)
    else:
        suggested_x_low, suggested_x_high, suggested_x_step = nice_range(*DEFAULT_RANGE, 6)
        suggested_y_low, suggested_y_high, suggested_y_step = nice_range(*DEFAULT_RANGE, 6)

    spec_x = _axis_range(axes_in.get("x"))
    spec_y = _axis_range(axes_in.get("y"))
    x_low, x_high = spec_x if spec_x else (suggested_x_low, suggested_x_high)
    y_low, y_high = spec_y if spec_y else (suggested_y_low, suggested_y_high)
    # 刻度间隔跟**生效区间**走（spec 自己给的区间也要配得上好看的刻度）
    x_step = nice_step(x_high - x_low, 6)
    y_step = nice_step(y_high - y_low, 6)

    axes_out = {
        "x": {
            "min": x_low,
            "max": x_high,
            "label": str(axes_in.get("x", {}).get("label") or "x")
            if isinstance(axes_in.get("x"), dict)
            else "x",
            "ticks": x_step,
        },
        "y": {
            "min": y_low,
            "max": y_high,
            "label": str(axes_in.get("y", {}).get("label") or "y")
            if isinstance(axes_in.get("y"), dict)
            else "y",
            "ticks": y_step,
        },
        "grid": bool(axes_in.get("grid", True)),
        "origin": bool(axes_in.get("origin", True)),
        "show": bool(axes_in.get("show", str(spec.get("kind") or "coordinate") != "diagram")),
        "unit_x": float(axes_in.get("unit_x") or 1),
        "unit_y": float(axes_in.get("unit_y") or 1),
    }
    axes_suggested = {
        "x": {"min": suggested_x_low, "max": suggested_x_high, "ticks": suggested_x_step},
        "y": {"min": suggested_y_low, "max": suggested_y_high, "ticks": suggested_y_step},
    }

    ticks = {
        "x_step": x_step,
        "y_step": y_step,
        "x": tick_values(x_low, x_high, x_step),
        "y": tick_values(y_low, y_high, y_step),
    }

    return {
        "kind": str(spec.get("kind") or "coordinate"),
        "title": str(spec.get("title") or ""),
        "axes": axes_out,
        "axes_suggested": axes_suggested,
        "functions": functions,
        "points": [p for p in (spec.get("points") or []) if isinstance(p, dict)],
        "segments": [s for s in (spec.get("segments") or []) if isinstance(s, dict)],
        "polygons": [p for p in (spec.get("polygons") or []) if isinstance(p, dict)],
        "circles": [c for c in (spec.get("circles") or []) if isinstance(c, dict)],
        "arrows": [a for a in (spec.get("arrows") or []) if isinstance(a, dict)],
        "ellipses": [e for e in (spec.get("ellipses") or []) if isinstance(e, dict)],
        "polylines": [p for p in (spec.get("polylines") or []) if isinstance(p, dict)],
        "fulcrums": [f for f in (spec.get("fulcrums") or []) if isinstance(f, dict)],
        "annotations": [a for a in (spec.get("annotations") or []) if isinstance(a, dict)],
        "marks": [m for m in (spec.get("marks") or []) if isinstance(m, dict)],
        "intersections": _intersections(functions, trees),
        "ticks": ticks,
        "problems": problems,
        "tool_version": TOOL_VERSION,
    }


# ---------- 题目用图（子集） ----------

_QUESTION_KEYS = (
    "kind",
    "title",
    "axes",
    "functions",
    "points",
    "segments",
    "polygons",
    "circles",
    "arrows",
    "ellipses",
    "polylines",
    "fulcrums",
    "annotations",
)
_QUESTION_FUNCTION_KEYS = ("id", "expr", "label", "style", "token", "visible", "domain")
_QUESTION_ANNOTATION_KEYS = ("id", "text", "x", "y", "anchor", "token")


def figure_for_question(spec: dict) -> dict:
    """把题目用的图裁剪成子集（去掉交互参数等），并再跑一次校验。

    题目里的图 = 同一份 spec 的子集：只保留 functions/points/segments/polygons/
    circles/annotations/axes，函数上的 `params`（可动交互）与标注上的交互字段去掉。
    校验不过抛 `FigureError`（`problems` 里是逐条原因）——宁可没图，也不要图与题不符。
    """

    if not isinstance(spec, dict):
        raise FigureError(["图形规格必须是对象"])

    clipped: dict[str, Any] = {}
    for key in _QUESTION_KEYS:
        if key in spec:
            clipped[key] = spec[key]
    clipped["functions"] = [
        {key: func[key] for key in _QUESTION_FUNCTION_KEYS if key in func}
        for func in (spec.get("functions") or [])
        if isinstance(func, dict)
    ]
    clipped["annotations"] = [
        {key: item[key] for key in _QUESTION_ANNOTATION_KEYS if key in item}
        for item in (spec.get("annotations") or [])
        if isinstance(item, dict)
    ]

    problems = validate_figure(clipped)
    if problems:
        raise FigureError(problems)
    return clipped
