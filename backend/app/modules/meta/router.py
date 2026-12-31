"""平台元信息：健康检查、Provider 清单、工具注册表。"""

from __future__ import annotations

from fastapi import APIRouter

from app.core.config import get_config
from app.core.errors import ok
from edagent.llm.registry import get_provider, list_providers
from edagent.tools import CHUNKER_VERSION, RETRIEVER_VERSION
from edagent.tools.function_graph import TOOL_VERSION as FUNCTION_GRAPH_VERSION
from edagent.tools.question_splitter import TOOL_VERSION as QUESTION_SPLITTER_VERSION

router = APIRouter(prefix="/meta", tags=["平台"])

TOOL_REGISTRY = [
    {
        "name": "chunker",
        "version": CHUNKER_VERSION,
        "owner": "A",
        "description": "文本分块，保留字符区间用于出处定位",
        "cost_hint": "cpu",
        "input_schema": {"type": "object", "properties": {"text": {"type": "string"}}},
        "output_schema": {
            "type": "object",
            "properties": {"blocks": {"type": "array", "items": {"type": "object"}}},
        },
    },
    {
        "name": "retriever",
        "version": RETRIEVER_VERSION,
        "owner": "A",
        "description": "关键词召回 + 出处定位（向量接口预留）",
        "cost_hint": "cpu",
        "input_schema": {
            "type": "object",
            "properties": {"query": {"type": "string"}, "top_k": {"type": "integer"}},
        },
        "output_schema": {"type": "object", "properties": {"hits": {"type": "array"}}},
    },
    {
        "name": "function_graph",
        "version": FUNCTION_GRAPH_VERSION,
        "owner": "A（冻结，B 可调用）",
        "description": "表达式 → 绘图指令 graph_spec（点集/零点/顶点/极值）",
        "cost_hint": "cpu",
        "input_schema": {
            "type": "object",
            "properties": {
                "expr": {"type": "string"},
                "xmin": {"type": "number"},
                "xmax": {"type": "number"},
            },
        },
        "output_schema": {"type": "object", "properties": {"points": {"type": "array"}}},
    },
]


@router.get("/health")
async def health():
    """服务健康度：只读检查，不触网。"""

    cfg = get_config()
    return ok(
        {
            "app": cfg.app_name,
            "status": "up",
            "providers": [p["name"] for p in list_providers()],
            "default_provider": cfg.default_provider,
            "tools": [t["name"] for t in TOOL_REGISTRY],
        }
    )


@router.get("/providers")
async def providers():
    """已启用 Provider（不含密钥）。"""

    return ok(list_providers())


@router.post("/providers/{name}/test")
async def test_provider(name: str):
    """连通性测试。"""

    provider = get_provider(name)
    try:
        text = await provider.complete(
            [{"role": "user", "content": "ping"}], json_schema=None
        )
    except Exception as exc:  # noqa: BLE001
        return ok({"provider": name, "reachable": False, "error": str(exc)})
    return ok({"provider": name, "reachable": True, "sample": text[:120]})


@router.get("/tools")
async def tools():
    """标准化工具注册表。"""

    return ok(TOOL_REGISTRY)
