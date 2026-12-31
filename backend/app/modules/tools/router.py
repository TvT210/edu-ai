"""教学工具域路由。

- `POST /tools/function-graph`：由表达式生成绘图指令（可带可调参数 → 可动函数图）；
- `POST /tools/geometry-figure`：由结构化参数生成几何示意图。

两条都是**确定性工具**：模型不参与画图，只在"由题目文字推断表达式"那一步有发言权。
"""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.core.errors import AppError, ErrorCode, ok
from app.modules.tools.geometry import GeometryError, build_geometry_spec
from app.modules.tools.params import ParamError, param_payload, parse_params, substitute
from edagent.tools.function_graph import ExpressionError, build_graph_spec, spec_to_dict

router = APIRouter(prefix="/tools", tags=["教学工具"])


class ParamModel(BaseModel):
    """一个可调参数。"""

    name: str = Field(min_length=1, max_length=32, description="表达式里的标识符，如 a、b")
    value: float = 0.0
    min: float = -10.0
    max: float = 10.0
    step: float = 1.0
    unit: str = Field(default="", max_length=16)


class FunctionGraphRequest(BaseModel):
    expr: str = Field(min_length=1, max_length=200, description="函数表达式，如 x**2 - 3*x + 2")
    xmin: float = -10.0
    xmax: float = 10.0
    label: str = Field(default="", max_length=60)
    samples: int = Field(default=401, ge=51, le=2001)
    params: list[ParamModel] = Field(default_factory=list, max_length=8)


class GeometryRequest(BaseModel):
    """几何图形参数。"""

    kind: str = Field(description="triangle | rectangle | circle | angle | line")
    points: list[dict] = Field(default_factory=list, max_length=8)
    center: dict = Field(default_factory=dict)
    vertex: dict = Field(default_factory=dict)
    radius: float = 0.0
    angle: float = 0.0
    length: float = 4.0
    direction: float = 0.0
    samples: int = Field(default=121, ge=17, le=361)
    label: str = Field(default="", max_length=60)


@router.post("/function-graph")
async def function_graph(req: FunctionGraphRequest):
    """由表达式生成绘图指令（确定性工具，模型不参与画图）。

    带 `params` 时就是**可动函数图**：参数值变 → 重新取图，前端滑块直接用。
    """

    try:
        specs = parse_params([p.model_dump() for p in req.params])
    except ParamError as exc:
        raise AppError(ErrorCode.PARAM_MISSING, str(exc)) from exc

    expr = substitute(req.expr, specs) if specs else req.expr
    try:
        spec = build_graph_spec(
            req.expr if not specs else expr,
            domain=(req.xmin, req.xmax),
            samples=req.samples,
            label=req.label,
        )
    except ExpressionError as exc:
        raise AppError(ErrorCode.EXPR_PARSE_FAILED, str(exc)) from exc

    payload = spec_to_dict(spec)
    # 保留符号表达式：滑块拖动时前端要显示"题目里的那个式子"
    payload["expr"] = req.expr
    payload["params"] = param_payload(specs)
    payload["evaluated_expr"] = expr
    return ok(payload)


@router.post("/geometry-figure")
async def geometry_figure(req: GeometryRequest):
    """由结构化参数生成几何示意图（前端只渲染，不计算）。"""

    try:
        spec = build_geometry_spec(req.model_dump())
    except GeometryError as exc:
        raise AppError(ErrorCode.PARAM_MISSING, str(exc)) from exc
    return ok(spec)
