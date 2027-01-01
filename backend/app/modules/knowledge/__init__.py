"""知识矩阵域（个人化学情矩阵 + 预习/复习/习惯计划）。

- `models.py`：ORM（知识点、前置关系、多标签、矩阵单元、归因、计划）；
- `taxonomy.py`：从 `docs/structured/knowledge-graph.json` 幂等入库知识点体系；
- `service.py`：矩阵、归因、三类计划；
- `schemas.py`：请求/响应模型；
- `router.py`：契约 §6.1 的 6 个接口。
"""

from app.modules.knowledge import models  # noqa: F401  确保模型注册到 Base.metadata
from app.modules.knowledge.router import router as knowledge_router

__all__ = ["knowledge_router"]
