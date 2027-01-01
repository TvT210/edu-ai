"""复合制图域：引擎（确定性计算）+ 服务（从题干推图）+ 路由。

- `engine`：图形规格 → 算好的图（采样、零点、关键点、交点、刻度与坐标轴建议、校验）；
- `service`：题干 → 图形规格（确定性抽取优先，模型兜底，失败如实降级）；
- `router`：`POST /tools/figure`、`POST /tools/figure/from-text`。

对外稳定入口：

```python
from app.modules.figure import engine, service, router
from app.modules.figure.engine import build_figure, validate_figure
```

`build_figure(spec)` 接受**未计算过的意图 spec**（只有表达式 / 点 / 几何对象），
负责把图算齐；`validate_figure(spec)` 返回问题列表，空列表表示通过。
"""

from app.modules.figure import engine, service
from app.modules.figure.router import figure_router, figure_routes, router

__all__ = [
    "engine",
    "service",
    "router",
    "figure_router",
    "figure_routes",
]
