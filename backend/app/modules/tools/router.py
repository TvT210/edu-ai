"""教学工具域路由（当前只落函数图绘图指令，其余待开发）。"""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.core.errors import AppError, ErrorCode, ok
from edagent.tools.function_graph import ExpressionError, build_graph_spec, spec_to_dict

router = APIRouter(prefix="/tools", tags=["教学工具"])


class FunctionGraphRequest(BaseModel):
    expr: str = Field(min_length=1, max_length=200, description="函数表达式，如 x**2 - 3*x + 2")
    xmin: float = -10.0
    xmax: float = 10.0
    label: str = Field(default="", max_length=60)
    samples: int = Field(default=401, ge=51, le=2001)


@router.post("/function-graph")
async def function_graph(req: FunctionGraphRequest):
    """由表达式生成绘图指令（确定性工具，模型不参与画图）。"""

    try:
        spec = build_graph_spec(
            req.expr,
            domain=(req.xmin, req.xmax),
            samples=req.samples,
            label=req.label,
        )
    except ExpressionError as exc:
        raise AppError(ErrorCode.EXPR_PARSE_FAILED, str(exc)) from exc
    return ok(spec_to_dict(spec))
