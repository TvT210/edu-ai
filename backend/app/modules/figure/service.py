"""复合图服务：从题干推图。

顺序是固定的：**先确定性抽取，抽不到再问模型**。

- 确定性抽取：认出函数表达式（`y=x^2-3x+2`、`f(x)=...`）、点坐标（`P(1,2)`）、
  几何描述（三角形 / 圆 / 线段……）→ 直接拼一份图形规格；
- 模型兜底：只有确定性抽取失败才调模型，而且模型给出的结果**必须**再过一遍
  `engine.validate_figure`；
- 模型不可用 / 模型给的结果过不了校验 → 如实返回 `degraded=true` 与原因，**不返回半成品图**。
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.modules.ai.service import ai_call, make_orchestrator
from app.modules.figure import engine
from app.modules.figure.schemas import FIGURE_INTENT_SCHEMA, FigureIntentModel
from edagent.tools.function_graph import ExpressionError

#: 表达式里允许的函数名（隐式乘法处理时要保护它们）
KNOWN_FUNCS = ("log10", "sqrt", "sin", "cos", "tan", "log", "exp", "abs")

#: 几何关键词 → 多边形
POLYGON_WORDS = ("三角形", "平行四边形", "矩形", "正方形", "梯形", "菱形")
#: 几何关键词 → 线段
SEGMENT_WORDS = ("线段",)
#: 几何关键词 → 圆
CIRCLE_WORDS = ("圆",)

_FULLWIDTH = {
    "（": "(",
    "）": ")",
    "，": ",",
    "．": ".",
    "。": ".",
    "－": "-",
    "—": "-",
    "–": "-",
    "＋": "+",
    "＝": "=",
    "：": ":",
    "、": ",",
    "；": ";",
    "？": "?",
    "！": "!",
}

_FUNC_RE = re.compile(
    r"(?:^|[^A-Za-z0-9_])(?:y|f\s*\(\s*x\s*\))\s*=\s*([^,;\n]+)",
    re.IGNORECASE,
)
_LABELED_POINT_RE = re.compile(
    r"([A-Za-z])\s*\(\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*\)"
)
_PLAIN_POINT_RE = re.compile(
    r"(?<![A-Za-z0-9_])\(\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*\)"
)
_CENTER_RE = re.compile(
    r"圆心\s*(?:为|是|在)?\s*\(\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*\)"
)
_RADIUS_RE = re.compile(r"半径\s*(?:为|是|等于)?\s*(\d+(?:\.\d+)?)")


@dataclass(slots=True)
class FigureInference:
    """一次"从题干推图"的结果。"""

    spec: dict[str, Any] | None = None
    degraded: bool = False
    reason: str = ""
    source: str = "deterministic"
    problems: list[str] = field(default_factory=list)


# ---------- 文本归一与表达式还原 ----------

def normalize_math(text: str) -> str:
    """把全角符号、乘除号、减号统一成 ASCII 数学写法。"""

    out = text
    for source, target in _FULLWIDTH.items():
        out = out.replace(source, target)
    out = out.replace("−", "-").replace("×", "*").replace("÷", "/").replace("·", "*")
    return out


def _clean_rhs(raw: str) -> str:
    """砍掉表达式后面跟着的中文说明（`y=x^2 的图象` → `x^2`）。"""

    out: list[str] = []
    for char in raw:
        if char.isascii() or char in " ±−*^":
            out.append(char)
        else:
            break
    return "".join(out).strip()


def to_parser_expr(raw: str) -> str:
    """把题干里的写法转成 `function_graph` 能解析的表达式。

    `y=x^2-3x+2` → `x**2-3*x+2`；`y=2sin(x)` → `2*sin(x)`。
    """

    expr = raw.strip().rstrip(".!?;")
    expr = expr.replace("^", "**")
    expr = re.sub(r"\s+", "", expr)
    if not expr:
        return ""

    # 先把已知函数名藏起来，免得隐式乘法规则把 sin(x) 改成 sin*(x)
    for name in KNOWN_FUNCS:
        expr = expr.replace(f"{name}(", f"{name}__fn__(")

    expr = re.sub(r"(\d)\s*([a-zA-Z(])", r"\1*\2", expr)
    expr = re.sub(r"(\))\s*([a-zA-Z0-9(])", r"\1*\2", expr)
    expr = re.sub(r"([a-zA-Z])\s*\(", r"\1*(", expr)
    expr = re.sub(r"\*\*\s*(\d)", r"**\1", expr)

    for name in KNOWN_FUNCS:
        expr = expr.replace(f"{name}__fn__(", f"{name}(")
    return expr

# ---------- 确定性抽取 ----------

def _extract_functions(text: str) -> list[dict[str, Any]]:
    """认出函数表达式。"""

    functions: list[dict[str, Any]] = []
    seen: set[str] = set()
    for match in _FUNC_RE.finditer(text):
        expr = to_parser_expr(_clean_rhs(match.group(1)))
        if not expr or expr in seen:
            continue
        try:
            engine.parse_expression(expr)
        except ExpressionError:
            continue
        seen.add(expr)
        functions.append(
            {
                "id": f"f{len(functions) + 1}",
                "expr": expr,
                "label": f"y = {expr}",
                "token": engine.TOKENS[len(functions) % len(engine.TOKENS)],
                "domain": [-10.0, 10.0],
            }
        )
    return functions


def _extract_points(text: str) -> list[dict[str, Any]]:
    """认出点坐标（带字母的 `P(1,2)` 与裸的 `(1,2)`）。"""

    points: list[dict[str, Any]] = []
    used_ids: set[str] = set()
    for match in _LABELED_POINT_RE.finditer(text):
        label = match.group(1)
        point_id = label
        suffix = 1
        while point_id in used_ids:
            suffix += 1
            point_id = f"{label}{suffix}"
        used_ids.add(point_id)
        points.append(
            {
                "id": point_id,
                "x": float(match.group(2)),
                "y": float(match.group(3)),
                "label": label,
                "token": "accent",
            }
        )
    for match in _PLAIN_POINT_RE.finditer(text):
        point_id = f"P{len(points) + 1}"
        points.append(
            {
                "id": point_id,
                "x": float(match.group(1)),
                "y": float(match.group(2)),
                "label": "",
                "token": "accent",
            }
        )
    return points


def _extract_circle(text: str) -> dict[str, Any] | None:
    """认出圆：圆心 + 半径。"""

    center = _CENTER_RE.search(text)
    radius = _RADIUS_RE.search(text)
    if center is None or radius is None:
        return None
    return {
        "id": "c1",
        "center": [float(center.group(1)), float(center.group(2))],
        "radius": float(radius.group(1)),
        "label": "⊙O",
        "token": "danger",
    }


def _finalize_intent(intent: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """补齐坐标轴（模型/抽取没给或给得不能用时按数据算）并校验。"""

    intent = engine.complete_axes(intent)
    problems = engine.validate_figure(intent)
    return intent, problems


def extract_figure_spec(text: str, figure_mode: str = "auto") -> dict[str, Any] | None:
    """确定性抽取：题干 → 图形规格；抽不到返回 None。

    `figure_mode`：`auto` 两类都认；`coordinate` 只认函数；`geometry` 只认几何对象。
    """

    if not text or not text.strip():
        return None
    norm = normalize_math(text)

    functions: list[dict[str, Any]] = []
    points: list[dict[str, Any]] = []
    polygons: list[dict[str, Any]] = []
    segments: list[dict[str, Any]] = []
    circles: list[dict[str, Any]] = []

    if figure_mode in ("auto", "coordinate"):
        functions = _extract_functions(norm)
    if figure_mode in ("auto", "geometry"):
        points = _extract_points(norm)
        labeled = [p for p in points if p.get("label")]
        has_polygon_word = any(word in norm for word in POLYGON_WORDS)
        has_segment_word = any(word in norm for word in SEGMENT_WORDS)
        has_circle_word = any(word in norm for word in CIRCLE_WORDS)
        if has_polygon_word and len(labeled) >= 3:
            polygons.append(
                {
                    "id": "poly1",
                    "points": [[p["x"], p["y"]] for p in labeled[:8]],
                    "label": "",
                    "token": "warning",
                }
            )
        elif has_segment_word and len(labeled) >= 2:
            segments.append(
                {
                    "id": "seg1",
                    "from": [labeled[0]["x"], labeled[0]["y"]],
                    "to": [labeled[1]["x"], labeled[1]["y"]],
                    "label": "",
                    "token": "info",
                }
            )
        if has_circle_word:
            circle = _extract_circle(norm)
            if circle is not None:
                circles.append(circle)

    geometry_count = len(points) + len(polygons) + len(segments) + len(circles)
    if not functions and geometry_count == 0:
        return None

    if functions and geometry_count:
        kind = "hybrid"
    elif functions:
        kind = "coordinate"
    else:
        kind = "geometry"

    intent: dict[str, Any] = {"kind": kind}
    if functions:
        intent["functions"] = functions
    if points:
        intent["points"] = points
    if polygons:
        intent["polygons"] = polygons
    if segments:
        intent["segments"] = segments
    if circles:
        intent["circles"] = circles

    intent, problems = _finalize_intent(intent)
    if problems:
        return None
    return intent


# ---------- 模型兜底 ----------

SYSTEM_PROMPT = (
    "你是中学数学配图助手。根据题干推测需要配的图，只输出 JSON，不要解释。\n"
    "规则：\n"
    "1) 题干里有函数（y=... 或 f(x)=...）就写进 functions，expr 用 x、+ - * / ^、"
    "sin/cos/tan/log/sqrt 这套写法，并把 kind 设为 coordinate；\n"
    "2) 题干里有几何对象（点、线段、多边形、圆）就写进 points/segments/polygons/circles，"
    "kind 设为 geometry；\n"
    "3) 两类都有就设 hybrid；\n"
    "4) 坐标一律用数学坐标（x 向右、y 向上），点写 x、y；\n"
    "5) 推不出来就返回空的 functions 与几何对象数组，不要编造。"
)


async def infer_figure_with_model(
    session: AsyncSession,
    text: str,
    *,
    subject: str = "",
    figure_mode: str = "auto",
    user_id: str = "dev",
) -> dict[str, Any]:
    """问模型要一份图形意图（还没算过）。模型不可用时抛 `AppError`。"""

    orchestrator = make_orchestrator(session, user_id=user_id)
    async with ai_call(
        session,
        task="figure.from_text",
        target_type="figure",
        user_id=user_id,
    ):
        result = await orchestrator.run_structured(
            task="figure.from_text",
            messages=[
                {
                    "role": "system",
                    "content": f"{SYSTEM_PROMPT}学科：{subject or '不限'}。",
                },
                {"role": "user", "content": text},
            ],
            schema=FigureIntentModel,
            json_schema=FIGURE_INTENT_SCHEMA,
            prompt_version="figure-from-text@v1",
            tool_version=engine.TOOL_VERSION,
            max_attempts=2,
            fallback=None,
        )
    spec = result.data.model_dump(exclude_none=True, by_alias=True)
    if figure_mode == "coordinate":
        for key in ("points", "segments", "polygons", "circles"):
            spec.pop(key, None)
    elif figure_mode == "geometry":
        spec.pop("functions", None)
    return spec


async def infer_figure(
    session: AsyncSession,
    text: str,
    *,
    subject: str = "",
    figure_mode: str = "auto",
    user_id: str = "dev",
) -> FigureInference:
    """从题干推一张图：确定性优先，模型兜底，失败如实降级。"""

    deterministic = extract_figure_spec(text, figure_mode)
    if deterministic is not None:
        return FigureInference(spec=deterministic, degraded=False, reason="", source="deterministic")

    try:
        model_spec = await infer_figure_with_model(
            session, text, subject=subject, figure_mode=figure_mode, user_id=user_id
        )
    except AppError as exc:
        return FigureInference(
            spec=None,
            degraded=True,
            reason=f"模型不可用，未能推出图形：{exc.message}",
            source="model",
        )

    model_spec, problems = _finalize_intent(model_spec)
    if problems:
        return FigureInference(
            spec=None,
            degraded=True,
            reason="模型给出的图形没通过确定性校验：" + "；".join(problems[:5]),
            source="model",
            problems=problems,
        )
    return FigureInference(spec=model_spec, degraded=False, reason="", source="model")
