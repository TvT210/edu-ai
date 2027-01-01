"""复合制图路由（契约 §5 教学工具域）。

- `POST /tools/figure`：一份图形规格 → 算好的图；
- `POST /tools/figure/from-text`：题干 → 推断出的图（确定性优先，模型兜底）。

路由挂载说明：`main.py` 已注册 `tools_router`（前缀 `/tools`），这里把图路由并入它，
避免改动 `main.py`。同时导出带 `/tools` 前缀的 `figure_router`，将来若要在 `main.py`
单独注册，请用它（`app.include_router(figure_router, prefix=cfg.api_prefix)`）。
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.core.errors import AppError, ErrorCode, ok
from app.modules.figure import engine
from app.modules.figure.schemas import FigureFromTextRequest, FigureRequest
from app.modules.figure.service import infer_figure

#: 图路由（自带 `/tools` 前缀）：`/tools/figure`、`/tools/figure/from-text`
router = APIRouter(prefix="/tools", tags=["教学工具"])

#: 别名：与 `router` 同一个对象，语义上更明确
figure_router = router
#: 兼容旧名（同一对象）
figure_routes = router


@router.post("/figure")
async def figure(req: FigureRequest):
    """把一份图形规格算成可直接渲染的图。

    `validate`（默认 true）：规格没过确定性校验就返回 `code=10001`，并给出逐条原因；
    关掉它则照算不误，但 `problems` 里仍会带着问题清单。
    """

    spec = req.to_spec()
    problems = engine.validate_figure(spec)
    if req.validate_spec and problems:
        raise AppError(
            ErrorCode.PARAM_MISSING,
            "图形规格未通过校验：" + "；".join(problems[:5]),
            data={"problems": problems},
        )
    return ok(engine.build_figure(spec))


@router.post("/figure/from-text")
async def figure_from_text(
    req: FigureFromTextRequest,
    session: AsyncSession = Depends(get_session),
):
    """从题干推一张图。

    先走确定性抽取（函数式、点坐标、几何描述），抽不到才问模型；
    无论哪条路，返回前都过一遍 `validate_figure`。
    推不出来时如实返回 `code=10002`，`data` 里带 `degraded=true` 与原因，**不给半成品图**。
    """

    inference = await infer_figure(
        session,
        req.text,
        subject=req.subject,
        figure_mode=req.figure_mode,
    )
    if inference.spec is None:
        raise AppError(
            ErrorCode.NOT_FOUND,
            inference.reason or "无法从题干推出图形",
            data={
                "figure": None,
                "degraded": True,
                "reason": inference.reason,
                "problems": inference.problems,
            },
        )
    return ok(
        {
            "figure": engine.build_figure(inference.spec),
            "spec": inference.spec,
            "degraded": inference.degraded,
            "reason": inference.reason,
            "source": inference.source,
        }
    )
