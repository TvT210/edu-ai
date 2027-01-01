"""知识点体系入库（口径冻结：docs/structured/knowledge-graph.json）。

知识点与前置关系以仓库里的 `knowledge-graph.json` 为**唯一事实来源**：
本模块负责把它**幂等**地写进 `knowledge_points` / `knowledge_prereqs`，
供矩阵、归因、计划三个接口共用。

幂等规则：同一个 `id` 只**更新名称 / 维度 / 别名**，不重复插入；
前置关系按 `(point_id, prereq_id)` 去重，缺什么补什么。

红线：**id 一旦发布不再改**（改名加别名），所以这里只做 upsert，不做删除。
"""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import REPO_ROOT
from app.modules.knowledge.models import KnowledgePoint, KnowledgePrereq

GRAPH_PATH = REPO_ROOT / "docs" / "structured" / "knowledge-graph.json"


@lru_cache(maxsize=1)
def load_graph() -> dict[str, Any]:
    """读取知识点体系文件（进程内缓存，文件口径冻结，不需要热更新）。"""

    with GRAPH_PATH.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def graph_points() -> list[dict[str, Any]]:
    return list(load_graph().get("points", []))


def diagnosis_rules() -> list[dict[str, Any]]:
    return list(load_graph().get("diagnosis_rules", []))


def habit_rules() -> list[dict[str, Any]]:
    return list(load_graph().get("habit_rules", []))


def error_dimensions() -> dict[str, str]:
    return dict(load_graph().get("error_dimensions", {}))


def _dump_list(items: list[str]) -> str:
    return json.dumps(items, ensure_ascii=False)


async def ensure_taxonomy(session: AsyncSession) -> None:
    """把知识点体系与前置关系幂等写库（矩阵 / 归因 / 计划接口先调用）。"""

    points = graph_points()
    if not points:
        return

    existing = {
        row.id: row
        for row in (await session.execute(select(KnowledgePoint))).scalars().all()
    }
    for item in points:
        row = existing.get(item["id"])
        if row is None:
            session.add(
                KnowledgePoint(
                    id=item["id"],
                    subject=item.get("subject", "数学"),
                    stage=item.get("stage", "初中"),
                    name=item.get("name", ""),
                    dimension=item.get("dimension", ""),
                    aliases=_dump_list(list(item.get("aliases", []))),
                    keywords=_dump_list(list(item.get("keywords", []))),
                    misconceptions=_dump_list(list(item.get("misconceptions", []))),
                    importance=float(item.get("importance", 1.0)),
                )
            )
        else:
            # 同一个 id 只更新名称 / 维度 / 别名（id 不改，避免历史数据断链）
            row.name = item.get("name", row.name)
            row.dimension = item.get("dimension", row.dimension)
            row.aliases = _dump_list(list(item.get("aliases", [])))

    await session.flush()

    known = {
        (row.point_id, row.prereq_id)
        for row in (await session.execute(select(KnowledgePrereq))).scalars().all()
    }
    valid_ids = {item["id"] for item in points}
    for item in points:
        for prereq_id in item.get("prereq", []):
            if prereq_id not in valid_ids:
                continue
            key = (item["id"], prereq_id)
            if key in known:
                continue
            known.add(key)
            session.add(KnowledgePrereq(point_id=item["id"], prereq_id=prereq_id, kind="hard"))

    await session.commit()


def build_point_index(points: list[KnowledgePoint]) -> dict[str, str]:
    """名称 / 别名 / id → 知识点 id 的索引（做题记录与题库按名称挂靠时要用）。"""

    index: dict[str, str] = {}
    for point in points:
        index[point.id] = point.id
        if point.name:
            index.setdefault(point.name, point.id)
        try:
            aliases = json.loads(point.aliases or "[]")
        except (TypeError, ValueError):
            aliases = []
        if isinstance(aliases, list):
            for alias in aliases:
                if isinstance(alias, str) and alias:
                    index.setdefault(alias, point.id)
    return index


def load_json_list(raw: str) -> list[str]:
    """别名 / 关键词 / 误解这些列存的是 JSON 数组，坏数据按空列表处理。"""

    try:
        value = json.loads(raw or "[]")
    except (TypeError, ValueError):
        return []
    if isinstance(value, list):
        return [item for item in value if isinstance(item, str)]
    return []
