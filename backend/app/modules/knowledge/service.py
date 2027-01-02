"""知识矩阵域服务：矩阵、归因、预习/复习/习惯三类计划。

口径冻结（docs/api-contract.md §6.1 + docs/structured/knowledge-graph.json）：

1. **掌握度**沿用学情域同一套算法（时效衰减 × 难度系数、样本 < 5 不给数、趋势），
   本模块**不另立一套**——直接调用 `app.modules.analytics.service` 的算法入口，
   只把"按知识点分组"换成"按矩阵知识点分组"（同一题可能挂在多个知识点上）。
2. **进度** = 该知识点下题库可用题数里的已练题数（题库侧覆盖度，不是学生自述）。
3. **等级** `level`：`mastery ≥ 85` 熟练 / `≥ 60` 入门 / `> 0` 薄弱 /
   `null` 样本不足 / `0` 未开始。其中"未开始"= 一条作答都没有（samples=0），
   "薄弱"= 样本充足但掌握度不足（含 0 分：做过但全错比"没开始"更贴近事实）。
4. **归因**四步：定位失分知识点 → 沿 prereq 回溯 2 层 → 错因维度交叉验证 → 出人话结论。
   **红线：样本不足的前置点不下结论**（confidence=low，reason 里提示"先补样本"）。
5. **计划**三类：预习（前置链）、复习（前置优先 / 薄弱优先 / 遗忘加权）、习惯（错因维度驱动）。

隐私：**不做排名**——输出只面向学生本人与任课教师。
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.analytics import service as analytics_service
from app.modules.analytics.models import LearningEvent
from app.modules.exam.models import Question
from app.modules.knowledge import taxonomy
from app.modules.knowledge.models import (
    KnowledgeDiagnosis,
    KnowledgeMastery,
    KnowledgePoint,
    KnowledgePrereq,
    QuestionTag,
    StudyPlan,
)

# 学情域的常量与算法（同一套口径，不另立）
MIN_SAMPLE = analytics_service.MIN_SAMPLE
ANSWER_TYPES = analytics_service.ANSWER_TYPES

# 等级
LEVEL_PROFICIENT = "proficient"  # 熟练
LEVEL_BASIC = "basic"  # 入门
LEVEL_WEAK = "weak"  # 薄弱
LEVEL_INSUFFICIENT = "insufficient"  # 样本不足
LEVEL_NOT_STARTED = "not_started"  # 未开始

# 归因回溯层数
PREREQ_DEPTH = 2
# 诊断阈值：掌握度低于该值算"失分知识点"
WEAK_THRESHOLD = 60
# 置信度阈值：样本量
HIGH_SAMPLE = 10
# 计划排序里的优先级
PRIORITY_HIGH = "high"
PRIORITY_MEDIUM = "medium"
PRIORITY_LOW = "low"

DUE_HIGH = "建议 2 天内"
DUE_MEDIUM = "建议本周内"
DUE_LOW = "开课前"

# 计划条目类型
PLAN_PREVIEW = "preview"
PLAN_REVIEW = "review"
PLAN_HABIT = "habit"

# 错因维度 → 图形化动作（看哪种图）
FIGURE_ACTIONS = {
    "数形结合": "把「{name}」画成图（草图即可），把关键点和已知条件标在图上再动笔",
    "几何": "看一遍「{name}」的典型图形，把已知条件与结论分别标出来",
    "函数": "把「{name}」的图象画在坐标系里，标出顶点、交点与对称轴",
    "统计": "把「{name}」的数据整理成表格或条形图，再看结论",
    "运算": "把「{name}」的每一步单独写一行，算完回代检验一次",
    "代数": "把「{name}」的条件写成式子，再一步步化简",
    "证明与推理": "把「{name}」的条件抄成已知/求证两栏，再想辅助线",
}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def level_of(mastery: float | None) -> str:
    """等级分档（契约 §6.1 冻结口径，逐档对齐）。

    `≥85` 熟练 / `≥60` 入门 / `>0` 薄弱 / `0` 未开始 / `null` 样本不足。
    阶梯只看掌握度这一个量：样本不足时后端不给数（`mastery=None`），
    一律记"样本不足"，不拿别的档位冒充。

    "一次都没练过"（`samples == 0`）由单元格里的 `samples` 表达，
    前端据此另给"还没开始"的说法，不占用等级档位。

    注意：归因与复习计划判"薄弱点"用的不是这个标签，而是 `is_weak_cell`
    （掌握度低 **且** 样本足）——掌握度 0 的点在阶梯里是"未开始"，
    但同样要管，否则全错的知识点会漏掉。
    """

    if mastery is None:
        return LEVEL_INSUFFICIENT
    if mastery >= 85:
        return LEVEL_PROFICIENT
    if mastery >= 60:
        return LEVEL_BASIC
    if mastery > 0:
        return LEVEL_WEAK
    return LEVEL_NOT_STARTED


def is_weak_cell(cell: dict[str, Any]) -> bool:
    """是否是"薄弱点"（掌握度低且样本足）——归因与复习计划都按这个口径。"""

    return (
        cell["mastery"] is not None
        and cell["samples"] >= MIN_SAMPLE
        and cell["mastery"] < WEAK_THRESHOLD
    )


# ---------- 基础数据 ----------

async def _load_points(session: AsyncSession) -> list[KnowledgePoint]:
    rows = (await session.execute(select(KnowledgePoint))).scalars().all()
    return list(rows)


async def _load_prereqs(session: AsyncSession) -> list[KnowledgePrereq]:
    rows = (await session.execute(select(KnowledgePrereq))).scalars().all()
    return list(rows)


async def _load_questions(session: AsyncSession, subject: str | None) -> list[Question]:
    stmt = select(Question)
    if subject:
        stmt = stmt.where(Question.subject == subject)
    rows = (await session.execute(stmt)).scalars().all()
    return list(rows)


async def _load_tags(session: AsyncSession) -> list[QuestionTag]:
    rows = (await session.execute(select(QuestionTag))).scalars().all()
    return list(rows)


def _prereq_maps(
    prereqs: list[KnowledgePrereq],
) -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    """返回（点 → 其前置点，前置点 → 依赖它的点）。"""

    forward: dict[str, list[str]] = {}
    backward: dict[str, list[str]] = {}
    for row in prereqs:
        forward.setdefault(row.point_id, []).append(row.prereq_id)
        backward.setdefault(row.prereq_id, []).append(row.point_id)
    return forward, backward


def _ancestors(
    point_id: str, forward: dict[str, list[str]], depth: int = PREREQ_DEPTH
) -> list[tuple[str, int]]:
    """沿 prereq 向上回溯（返回 (前置点 id, 距离)），距离 1 表示直接前置。"""

    out: list[tuple[str, int]] = []
    seen = {point_id}
    frontier = [(point_id, 0)]
    for level in range(1, depth + 1):
        nxt: list[tuple[str, int]] = []
        for current, _ in frontier:
            for prereq_id in forward.get(current, []):
                if prereq_id in seen:
                    continue
                seen.add(prereq_id)
                out.append((prereq_id, level))
                nxt.append((prereq_id, level))
        frontier = nxt
        if not frontier:
            break
    return out


def _questions_by_point(
    questions: list[Question],
    tags: list[QuestionTag],
    index: dict[str, str],
) -> tuple[dict[str, set[str]], dict[str, list[str]], dict[str, list[str]]]:
    """题目按知识点归集（多标签优先，单标签兜底）。

    返回（点 → 题号集合，题号 → 知识点 id 列表，题号 → 标签列表）。
    """

    point_questions: dict[str, set[str]] = {}
    question_points: dict[str, list[str]] = {}
    question_tags: dict[str, list[str]] = {}

    valid_ids = {q.id for q in questions}

    for tag in tags:
        if tag.question_id not in valid_ids:
            continue
        if tag.tag_type == "point":
            question_points.setdefault(tag.question_id, []).append(tag.point_id)
        else:
            question_tags.setdefault(tag.question_id, []).append(tag.point_id)

    for question in questions:
        # 单标签兜底：questions.knowledge_point 存知识点 id 或名称
        resolved = index.get(question.knowledge_point or "")
        if resolved:
            question_points.setdefault(question.id, []).append(resolved)

    for question_id, point_ids in question_points.items():
        for point_id in point_ids:
            point_questions.setdefault(point_id, set()).add(question_id)

    return point_questions, question_points, question_tags


# ---------- 知识点与图 ----------

async def list_points(
    session: AsyncSession, *, subject: str | None = None, stage: str | None = None
) -> list[dict[str, Any]]:
    """知识点列表（含前置点与别名）。"""

    await taxonomy.ensure_taxonomy(session)
    rows = await _load_points(session)
    forward, _ = _prereq_maps(await _load_prereqs(session))

    items: list[dict[str, Any]] = []
    for point in rows:
        if subject and point.subject != subject:
            continue
        if stage and point.stage != stage:
            continue
        items.append(
            {
                "id": point.id,
                "name": point.name,
                "subject": point.subject,
                "stage": point.stage,
                "dimension": point.dimension,
                "aliases": taxonomy.load_json_list(point.aliases),
                "keywords": taxonomy.load_json_list(point.keywords),
                "importance": point.importance,
                "prereq": forward.get(point.id, []),
            }
        )
    items.sort(key=lambda item: (item["dimension"], item["id"]))
    return items


async def build_graph(
    session: AsyncSession, *, subject: str, student_id: str
) -> dict[str, Any]:
    """前置关系图：节点带掌握度/样本量/进度，边为「前置 → 后继」。"""

    await taxonomy.ensure_taxonomy(session)
    matrix = await build_matrix(session, student_id=student_id, subject=subject)
    cells = {cell["point_id"]: cell for cell in matrix["cells"]}
    forward, _ = _prereq_maps(await _load_prereqs(session))

    nodes: list[dict[str, Any]] = []
    for cell in matrix["cells"]:
        nodes.append(
            {
                "id": cell["point_id"],
                "name": cell["name"],
                "dimension": cell["dimension"],
                "mastery": cell["mastery"],
                "samples": cell["samples"],
                "progress": cell["progress"],
                "level": cell["level"],
            }
        )

    edges: list[dict[str, str]] = []
    for point_id, prereq_ids in forward.items():
        for prereq_id in prereq_ids:
            if point_id not in cells or prereq_id not in cells:
                continue
            edges.append({"from": prereq_id, "to": point_id})

    return {
        "subject": subject,
        "student_id": student_id,
        "nodes": nodes,
        "edges": edges,
        "summary": matrix["summary"],
    }


# ---------- 矩阵 ----------

async def build_class_matrix(
    session: AsyncSession,
    *,
    class_id: str,
    subject: str,
    top_n: int = 5,
) -> dict[str, Any]:
    """班级知识矩阵（教师视角）。

    隐私红线：只给**班级整体**——覆盖率、平均掌握度、薄弱知识点 Top-N、错因分布。
    **不做排名**，也不出现任何学生个人的分数列表。
    """

    await taxonomy.ensure_taxonomy(session)

    all_points = await _load_points(session)
    points = [p for p in all_points if p.subject == subject]
    points.sort(key=lambda p: (p.dimension, p.id))

    index = taxonomy.build_point_index(all_points)
    rows = await analytics_service.list_events(
        session, class_id=class_id, subject=subject, limit=5000
    )
    now = _now()

    # 每个学生 × 知识点各自的掌握度（学情域同一套口径）
    by_student: dict[str, dict[str, list[Any]]] = {}
    for row in rows:
        resolved = index.get(row.knowledge_point or "")
        if not resolved:
            continue
        by_student.setdefault(row.student_id, {}).setdefault(resolved, []).append(row)

    point_stats: dict[str, list[dict[str, Any]]] = {}
    for _student, point_map in by_student.items():
        for point_id, events in point_map.items():
            events = sorted(events, key=lambda e: e.occurred_at or now)
            stats = analytics_service._mastery_of(events, now)
            if stats["mastery"] is None:
                continue
            point_stats.setdefault(point_id, []).append(stats)

    cells: list[dict[str, Any]] = []
    for point in points:
        stats_list = point_stats.get(point.id, [])
        if stats_list:
            mastery = round(sum(float(s["mastery"]) for s in stats_list) / len(stats_list), 1)
            samples = sum(int(s["sample_size"]) for s in stats_list)
            level = level_of(mastery)
        else:
            mastery = None
            samples = 0
            level = LEVEL_INSUFFICIENT
        cells.append(
            {
                "point_id": point.id,
                "name": point.name,
                "dimension": point.dimension,
                "mastery": mastery,
                "samples": samples,
                "student_count": len(stats_list),
                "level": level,
            }
        )

    usable = [c for c in cells if c["mastery"] is not None]
    weak_points = sorted(
        (c for c in usable if c["mastery"] < WEAK_THRESHOLD),
        key=lambda c: (c["mastery"], c["point_id"]),
    )[:top_n]

    # 错因维度分布（班级整体，不展开到学生）
    wrong = [r for r in rows if r.event_type in ANSWER_TYPES and not r.correct]
    counts: dict[str, int] = {}
    for row in wrong:
        key = row.dimension or ""
        if not key:
            continue
        counts[key] = counts.get(key, 0) + 1
    dimensions = [
        {
            "dimension": key,
            "count": count,
            "percent": round(count / len(wrong) * 100, 1) if wrong else 0.0,
        }
        for key, count in counts.items()
    ]
    dimensions.sort(key=lambda d: d["count"], reverse=True)

    return {
        "class_id": class_id,
        "subject": subject,
        "student_count": len(by_student),
        "cells": cells,
        "summary": {
            "total_points": len(cells),
            "covered_points": sum(1 for c in cells if c["student_count"] > 0),
            "coverage": round(
                sum(1 for c in cells if c["student_count"] > 0) / len(cells), 4
            )
            if cells
            else 0.0,
            "average_mastery": round(
                sum(float(c["mastery"]) for c in usable) / len(usable), 1
            )
            if usable
            else None,
            "weak_points": weak_points,
            "weak_point_count": sum(1 for c in usable if c["mastery"] < WEAK_THRESHOLD),
            "error_total": len(wrong),
            "error_dimensions": dimensions,
        },
    }


async def build_matrix(
    session: AsyncSession,
    *,
    student_id: str,
    subject: str,
    dimension: str | None = None,
) -> dict[str, Any]:
    """个性化知识矩阵：掌握度 × 学习进度 × 多标签。"""

    await taxonomy.ensure_taxonomy(session)

    all_points = await _load_points(session)
    points = [p for p in all_points if p.subject == subject]
    if dimension:
        points = [p for p in points if p.dimension == dimension]
    points.sort(key=lambda p: (p.dimension, p.id))

    index = taxonomy.build_point_index(all_points)
    forward, backward = _prereq_maps(await _load_prereqs(session))

    questions = await _load_questions(session, subject)
    tags = await _load_tags(session)
    point_questions, question_points, question_tags = _questions_by_point(
        questions, tags, index
    )

    # 题库可用题：被拒的题不算可用（题目先审后用，拒稿不进矩阵）
    usable = {q.id: q for q in questions if q.status != "rejected"}

    events = await analytics_service.list_events(
        session, student_id=student_id, subject=subject, limit=5000
    )
    # 学情域算法要求事件按时间升序（趋势取最近 3 次）
    events = sorted(
        events,
        key=lambda e: e.occurred_at or datetime.min.replace(tzinfo=timezone.utc),
    )

    # 事件 → 知识点（知识点名/别名/id 都认；多标签题兜底）
    point_events: dict[str, list[Any]] = {}
    answered_questions: set[str] = set()
    for event in events:
        if event.event_type in ANSWER_TYPES and event.question_id:
            answered_questions.add(event.question_id)
        resolved = index.get(event.knowledge_point or "")
        if resolved:
            point_events.setdefault(resolved, []).append(event)
        else:
            for point_id in question_points.get(event.question_id, []):
                point_events.setdefault(point_id, []).append(event)

    now = _now()
    points_by_id = {p.id: p for p in all_points}
    cells: list[dict[str, Any]] = []
    for point in points:
        events_of_point = point_events.get(point.id, [])
        stats = analytics_service._mastery_of(events_of_point, now)
        mastery = stats["mastery"]
        samples = int(stats["sample_size"])

        bank = {qid for qid in point_questions.get(point.id, set()) if qid in usable}
        exercised = len(bank & answered_questions)
        progress = round(exercised / len(bank), 4) if bank else 0.0

        tags_out = _cell_tags(
            point=point,
            bank=bank,
            usable=usable,
            question_tags=question_tags,
            point_questions=point_questions,
            points_by_id=points_by_id,
            events=events_of_point,
        )

        correct = sum(
            1 for e in events_of_point if e.correct and e.event_type in ANSWER_TYPES
        )

        cells.append(
            {
                "point_id": point.id,
                "name": point.name,
                "dimension": point.dimension,
                "stage": point.stage,
                "importance": point.importance,
                "mastery": mastery,
                "samples": samples,
                "correct": correct,
                "exercised": exercised,
                "available": len(bank),
                "progress": progress,
                "progress_percent": int(round(progress * 100)),
                "level": level_of(mastery),
                "started": samples > 0,
                "trend": stats["trend"],
                "recent_accuracy": stats["recent_accuracy"],
                "tags": tags_out,
                "prereq": forward.get(point.id, []),
                "dependents": backward.get(point.id, []),
                "keywords": taxonomy.load_json_list(point.keywords),
                "misconceptions": taxonomy.load_json_list(point.misconceptions),
            }
        )

    await _persist_mastery(session, student_id=student_id, subject=subject, cells=cells)

    summary = _summarize(cells)
    return {
        "student_id": student_id,
        "subject": subject,
        "dimension": dimension or "",
        "cells": cells,
        "summary": summary,
        "generated_at": now.isoformat(),
    }


def _cell_tags(
    *,
    point: KnowledgePoint,
    bank: set[str],
    usable: dict[str, Question],
    question_tags: dict[str, list[str]],
    point_questions: dict[str, set[str]],
    points_by_id: dict[str, KnowledgePoint],
    events: list[Any],
) -> list[str]:
    """单元格的多标签：关联知识点名 + 题型 + 难度 + 错因维度。"""

    out: list[str] = []

    def push(value: str) -> None:
        if value and value not in out:
            out.append(value)

    # 关联知识点（多标签题库挂上来的其他知识点）
    push(point.name)
    for question_id in sorted(bank):
        for other in sorted(point_questions.get(question_id, set())):
            if other == point.id:
                continue
            other_point = points_by_id.get(other)
            push(other_point.name if other_point else other)

    # 题型 + 难度
    for question_id in sorted(bank):
        question = usable.get(question_id)
        if not question:
            continue
        push(question.question_type)
        push(question.difficulty)

    # 技能 / 错因维度标签
    for question_id in sorted(bank):
        for label in question_tags.get(question_id, []):
            push(label)

    # 错因维度（来自错题事件）
    for event in events:
        if event.correct or event.event_type not in ANSWER_TYPES:
            continue
        push(event.dimension or "")

    return out


def _summarize(cells: list[dict[str, Any]]) -> dict[str, Any]:
    total = len(cells)
    covered = sum(1 for c in cells if c["samples"] > 0)
    usable = [c for c in cells if c["mastery"] is not None]
    # 薄弱点用"掌握度低且样本足"口径（与归因、复习计划一致），
    # 不直接数 level 标签——掌握度 0 的点在阶梯里是"未开始"，但同样要管。
    weak = sum(1 for c in cells if is_weak_cell(c))
    strong = sum(1 for c in cells if c["level"] == LEVEL_PROFICIENT)
    basic = sum(1 for c in cells if c["level"] == LEVEL_BASIC)
    insufficient = sum(1 for c in cells if c["level"] == LEVEL_INSUFFICIENT)
    average = round(sum(c["mastery"] for c in usable) / len(usable), 1) if usable else None
    average_progress = (
        round(sum(c["progress"] for c in cells) / total, 4) if total else 0.0
    )
    return {
        "total_points": total,
        "covered_points": covered,
        "coverage": round(covered / total, 4) if total else 0.0,
        "coverage_percent": int(round(covered / total * 100)) if total else 0,
        "weak_points": weak,
        "basic_points": basic,
        "strong_points": strong,
        "insufficient_points": insufficient,
        "untouched_points": sum(1 for c in cells if c["samples"] <= 0),
        "average_mastery": average,
        "average_progress": average_progress,
    }


async def _persist_mastery(
    session: AsyncSession,
    *,
    student_id: str,
    subject: str,
    cells: list[dict[str, Any]],
) -> None:
    """矩阵单元缓存（按学生 × 知识点 upsert，便于看板与计划直接读）。"""

    existing = {
        (row.student_id, row.point_id): row
        for row in (
            await session.execute(
                select(KnowledgeMastery).where(KnowledgeMastery.student_id == student_id)
            )
        )
        .scalars()
        .all()
    }
    now = _now()
    for cell in cells:
        key = (student_id, cell["point_id"])
        row = existing.get(key)
        if row is None:
            row = KnowledgeMastery(
                student_id=student_id, point_id=cell["point_id"], subject=subject
            )
            session.add(row)
            existing[key] = row
        row.mastery = cell["mastery"]
        row.samples = cell["samples"]
        row.correct = cell["correct"]
        row.exercised = cell["exercised"]
        row.available = cell["available"]
        row.level = cell["level"]
        row.updated_at = now
    await session.commit()


async def get_cached_matrix(
    session: AsyncSession,
    *,
    student_id: str,
    subject: str,
    ttl_seconds: int = 600,
) -> dict[str, Any]:
    """看板直读缓存（O-17）：缓存新鲜则直接读 `knowledge_mastery`，

    否则回算一次完整矩阵（顺带刷新缓存）再读。
    口径与 `build_matrix` 完全一致：直接复用它写下的缓存行，不另立算法。
    """

    await taxonomy.ensure_taxonomy(session)
    ttl = max(60, min(ttl_seconds, 3600))
    points = [p for p in await _load_points(session) if p.subject == subject]
    point_index = {p.id: p for p in points}

    async def _read_rows() -> list[KnowledgeMastery]:
        stmt = select(KnowledgeMastery).where(
            KnowledgeMastery.student_id == student_id,
            KnowledgeMastery.subject == subject,
        )
        return list((await session.execute(stmt)).scalars().all())

    def _payload(rows: list[KnowledgeMastery], cache_hit: bool) -> dict[str, Any]:
        by_id = {row.point_id: row for row in rows}
        now = _now()
        cells = []
        for point in points:
            row = by_id.get(point.id)
            samples = int(row.samples) if row else 0
            exercised = int(row.exercised) if row else 0
            available = int(row.available) if row else 0
            cells.append(
                {
                    "point_id": point.id,
                    "name": point.name,
                    "dimension": point.dimension,
                    "mastery": row.mastery if row else None,
                    "samples": samples,
                    "correct": int(row.correct) if row else 0,
                    "exercised": exercised,
                    "available": available,
                    "progress": round(exercised / available, 4) if available else 0.0,
                    "level": row.level if row else LEVEL_INSUFFICIENT,
                }
            )
        return {
            "student_id": student_id,
            "subject": subject,
            "source": "cache",
            "cache_hit": cache_hit,
            "generated_at": max(
                (r.updated_at for r in rows), default=now
            ).isoformat(),
            "cells": cells,
            "summary": _summarize(
                [
                    {
                        "mastery": c["mastery"],
                        "samples": c["samples"],
                        "level": c["level"],
                        "progress": c["progress"],
                    }
                    for c in cells
                ]
            ),
        }

    rows = await _read_rows()
    now = _now()
    threshold = now - timedelta(seconds=ttl)
    # 用 created_at（入库时间）判断是否有新事件；回补历史 occurred_at 的作答也能被识别
    newest_event_at = (
        await session.execute(
            select(func.max(LearningEvent.created_at)).where(
                LearningEvent.student_id == student_id,
                LearningEvent.subject == subject,
            )
        )
    ).scalar()
    if newest_event_at is not None and newest_event_at.tzinfo is None:
        newest_event_at = newest_event_at.replace(tzinfo=timezone.utc)
    oldest_cache = (
        min(
            row.updated_at.replace(tzinfo=row.updated_at.tzinfo or timezone.utc)
            for row in rows
            if row.updated_at is not None
        )
        if rows
        else None
    )
    fresh = (
        len(rows) == len(point_index)
        and all(row.point_id in point_index for row in rows)
        and all(
            row.updated_at is not None
            and row.updated_at.replace(tzinfo=row.updated_at.tzinfo or timezone.utc)
            >= threshold
            for row in rows
        )
        and (newest_event_at is None or oldest_cache is None or newest_event_at <= oldest_cache)
    )
    if fresh:
        return _payload(rows, True)

    await build_matrix(session, student_id=student_id, subject=subject)
    return _payload(await _read_rows(), False)


# ---------- 归因 ----------

async def diagnose(
    session: AsyncSession, *, student_id: str, subject: str
) -> dict[str, Any]:
    """归因：失分知识点 → 候选前置缺口（人话解释 + 置信度）。"""

    await taxonomy.ensure_taxonomy(session)

    matrix = await build_matrix(session, student_id=student_id, subject=subject)
    cells = {cell["point_id"]: cell for cell in matrix["cells"]}
    forward, _ = _prereq_maps(await _load_prereqs(session))
    rules = taxonomy.diagnosis_rules()

    events = await analytics_service.list_events(
        session, student_id=student_id, subject=subject, limit=5000
    )
    index = taxonomy.build_point_index(await _load_points(session))

    # 失分知识点：掌握度低且样本足
    failing = [
        cell
        for cell in matrix["cells"]
        if cell["mastery"] is not None
        and cell["samples"] >= MIN_SAMPLE
        and cell["mastery"] < WEAK_THRESHOLD
    ]

    items: list[dict[str, Any]] = []
    records: list[dict[str, Any]] = []

    for cell in failing:
        point_id = cell["point_id"]
        # 该知识点上的错因维度（交叉验证用）
        wrong_dimensions: dict[str, int] = {}
        for event in events:
            if event.correct or event.event_type not in ANSWER_TYPES:
                continue
            if index.get(event.knowledge_point or "") != point_id:
                continue
            key = event.dimension or ""
            if not key:
                continue
            wrong_dimensions[key] = wrong_dimensions.get(key, 0) + 1

        candidates: dict[str, dict[str, Any]] = {}

        # 步骤 2：沿 prereq 向上回溯 2 层，找薄弱的前置点
        for ancestor_id, distance in _ancestors(point_id, forward):
            ancestor = cells.get(ancestor_id)
            if not ancestor:
                continue
            # 一次都没做过的点不是"薄弱"，而是"未开始"——归预习计划管，不下归因结论
            if ancestor["samples"] <= 0:
                continue
            is_weak = (
                ancestor["mastery"] is not None
                and ancestor["samples"] >= MIN_SAMPLE
                and ancestor["mastery"] < WEAK_THRESHOLD
            )
            is_insufficient = ancestor["samples"] < MIN_SAMPLE
            if not (is_weak or is_insufficient):
                continue
            candidates[ancestor_id] = {
                "cause_point_id": ancestor_id,
                "distance": distance,
                "rule_id": "",
                "reason": _prereq_reason(cell, ancestor, is_weak),
                "confidence": _confidence_of(ancestor, is_weak),
                "boosted": False,
            }

        # 步骤 3：错因维度交叉验证 → 命中规则的 suspect_points 优先级提升
        for rule in rules:
            if rule.get("when_point") != point_id:
                continue
            hit = [
                dim
                for dim in rule.get("error_dimensions", [])
                if dim in wrong_dimensions
            ]
            if not hit:
                continue
            for suspect_id in rule.get("suspect_points", []):
                suspect = cells.get(suspect_id)
                if not suspect:
                    continue
                is_weak = (
                    suspect["mastery"] is not None
                    and suspect["samples"] >= MIN_SAMPLE
                    and suspect["mastery"] < WEAK_THRESHOLD
                )
                is_insufficient = suspect["samples"] < MIN_SAMPLE
                if not (is_weak or is_insufficient):
                    continue
                confidence = _confidence_of(suspect, is_weak)
                if is_insufficient:
                    confidence = "low"
                reason = rule.get("reason", "")
                if is_insufficient:
                    reason = f"{reason}（目前「{suspect['name']}」只有 {suspect['samples']} 条作答，样本不足，先补样本再判断）"
                existing = candidates.get(suspect_id)
                if existing is None:
                    candidates[suspect_id] = {
                        "cause_point_id": suspect_id,
                        "distance": 1,
                        "rule_id": rule.get("id", ""),
                        "reason": reason,
                        "confidence": confidence,
                        "boosted": True,
                    }
                else:
                    existing["rule_id"] = rule.get("id", "") or existing["rule_id"]
                    existing["reason"] = reason or existing["reason"]
                    existing["confidence"] = confidence
                    existing["boosted"] = True

        causes = sorted(
            candidates.values(),
            key=lambda item: (
                not item["boosted"],
                {"high": 0, "medium": 1, "low": 2}[item["confidence"]],
                item["distance"],
                item["cause_point_id"],
            ),
        )
        causes_out = [
            {
                "cause_point_id": cause["cause_point_id"],
                "cause_name": cells.get(cause["cause_point_id"], {}).get("name", ""),
                "reason": cause["reason"],
                "confidence": cause["confidence"],
                "rule_id": cause["rule_id"],
            }
            for cause in causes
        ]

        items.append(
            {
                "point_id": point_id,
                "name": cell["name"],
                "dimension": cell["dimension"],
                "level": cell["level"],
                "mastery": cell["mastery"],
                "samples": cell["samples"],
                "causes": causes_out,
            }
        )
        for cause in causes_out:
            records.append(
                {
                    "point_id": point_id,
                    "cause_point_id": cause["cause_point_id"],
                    "reason": cause["reason"],
                    "confidence": cause["confidence"],
                    "rule_id": cause["rule_id"],
                }
            )

    await _persist_diagnoses(
        session, student_id=student_id, subject=subject, records=records
    )

    return {
        "student_id": student_id,
        "subject": subject,
        "items": items,
        "generated_at": _now().isoformat(),
    }


def _prereq_reason(
    failing: dict[str, Any], ancestor: dict[str, Any], is_weak: bool
) -> str:
    if is_weak:
        return (
            f"「{ancestor['name']}」是「{failing['name']}」的前置："
            f"后者掌握度只有 {failing['mastery']}%，而前置点也只有 {ancestor['mastery']}%"
            f"（{ancestor['samples']} 条作答），先把前置补上再回头做后面的题更省力"
        )
    return (
        f"「{ancestor['name']}」是「{failing['name']}」的前置，但目前只有 "
        f"{ancestor['samples']} 条作答，样本不足，先补样本再判断是不是这里的缺口"
    )


def _confidence_of(cell: dict[str, Any], is_weak: bool) -> str:
    """置信度由样本量决定；样本不足一律 low（不下结论）。"""

    if cell["samples"] < MIN_SAMPLE:
        return "low"
    if not is_weak:
        return "low"
    if cell["samples"] >= HIGH_SAMPLE:
        return "high"
    return "medium"


async def _persist_diagnoses(
    session: AsyncSession,
    *,
    student_id: str,
    subject: str,
    records: list[dict[str, Any]],
) -> None:
    """归因入库：同一 (student, point, cause) 覆盖刷新。"""

    existing = (
        (
            await session.execute(
                select(KnowledgeDiagnosis).where(
                    KnowledgeDiagnosis.student_id == student_id,
                    KnowledgeDiagnosis.subject == subject,
                )
            )
        )
        .scalars()
        .all()
    )
    index: dict[tuple[str, str], KnowledgeDiagnosis] = {}
    for row in existing:
        index[(row.point_id, row.cause_point_id)] = row

    keep: set[tuple[str, str]] = set()
    now = _now()
    for record in records:
        key = (record["point_id"], record["cause_point_id"])
        keep.add(key)
        row = index.get(key)
        if row is None:
            row = KnowledgeDiagnosis(
                student_id=student_id,
                subject=subject,
                point_id=record["point_id"],
                cause_point_id=record["cause_point_id"],
            )
            session.add(row)
            index[key] = row
        row.reason = record["reason"]
        row.confidence = record["confidence"]
        row.rule_id = record["rule_id"]
        row.created_at = now

    for key, row in index.items():
        if key not in keep:
            await session.delete(row)

    await session.commit()


# ---------- 计划 ----------

async def build_plan(
    session: AsyncSession, *, student_id: str, subject: str, kind: str
) -> dict[str, Any]:
    """生成三类计划之一（预习 / 复习 / 习惯调整），并写入 study_plans。"""

    await taxonomy.ensure_taxonomy(session)

    if kind == PLAN_PREVIEW:
        items = await _preview_items(session, student_id=student_id, subject=subject)
    elif kind == PLAN_REVIEW:
        items = await _review_items(session, student_id=student_id, subject=subject)
    elif kind == PLAN_HABIT:
        items = await _habit_items(session, student_id=student_id, subject=subject)
    else:
        items = []

    plan = StudyPlan(
        id=uuid.uuid4().hex,
        student_id=student_id,
        subject=subject,
        kind=kind,
        items=json.dumps(items, ensure_ascii=False),
        created_at=_now(),
    )
    session.add(plan)
    await session.commit()
    await session.refresh(plan)

    return {
        "id": plan.id,
        "student_id": student_id,
        "subject": subject,
        "kind": kind,
        "items": items,
        "created_at": plan.created_at.isoformat() if plan.created_at else "",
    }


async def _plan_context(
    session: AsyncSession, *, student_id: str, subject: str
) -> dict[str, Any]:
    matrix = await build_matrix(session, student_id=student_id, subject=subject)
    forward, backward = _prereq_maps(await _load_prereqs(session))
    all_points = await _load_points(session)
    points = {p.id: p for p in all_points}
    questions = await _load_questions(session, subject)
    tags = await _load_tags(session)
    index = taxonomy.build_point_index(all_points)
    point_questions, question_points, question_tags = _questions_by_point(
        questions, tags, index
    )
    events = await analytics_service.list_events(
        session, student_id=student_id, subject=subject, limit=5000
    )
    return {
        "matrix": matrix,
        "cells": {cell["point_id"]: cell for cell in matrix["cells"]},
        "forward": forward,
        "backward": backward,
        "points": points,
        "questions": questions,
        "point_questions": point_questions,
        "question_points": question_points,
        "question_tags": question_tags,
        "events": events,
        "index": index,
    }


def _last_practice_at(events: list[Any]) -> datetime | None:
    times = [e.occurred_at for e in events if e.occurred_at]
    if not times:
        return None
    return max(times)


def _days_since(moment: datetime | None, now: datetime) -> float:
    if moment is None:
        return 999.0
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return max(0.0, (now - moment).total_seconds() / 86400.0)


def _point_actions(
    point_id: str, ctx: dict[str, Any], *, times: int = 3
) -> list[str]:
    """给一个知识点生成可执行动作（重做哪类题 / 看哪种图 / 复习哪个公式）。"""

    cell = ctx["cells"].get(point_id)
    point = ctx["points"].get(point_id)
    if not cell or not point:
        return []

    actions: list[str] = []

    keywords = cell.get("keywords") or []
    if keywords:
        actions.append(
            f"复习「{point.name}」的核心公式与定义：{ '、'.join(keywords[:3]) }，合上书默写一遍"
        )

    available = cell.get("available", 0)
    if available:
        actions.append(
            f"重做 {min(times, available)} 道「{point.name}」的题（先做基础难度），做完逐题对照解析"
        )
    else:
        actions.append(f"先找 2 道「{point.name}」的典型题看解析，标出每一步用到的知识点")

    template = FIGURE_ACTIONS.get(point.dimension)
    if template:
        actions.append(template.format(name=point.name))

    misconceptions = cell.get("misconceptions") or []
    if misconceptions:
        actions.append(f"重点避开常见坑：{misconceptions[0]}")

    return actions


async def _preview_items(
    session: AsyncSession, *, student_id: str, subject: str
) -> list[dict[str, Any]]:
    """预习：还没开始 / 样本不足、但后面要学的知识点 → 它的前置链。"""

    ctx = await _plan_context(session, student_id=student_id, subject=subject)
    cells = ctx["cells"]
    forward = ctx["forward"]
    backward = ctx["backward"]
    now = _now()

    items: list[dict[str, Any]] = []
    for point_id, cell in cells.items():
        if cell["samples"] >= MIN_SAMPLE:
            continue
        chain = _ancestors(point_id, forward)
        if not chain:
            continue
        gaps = [
            (ancestor_id, distance)
            for ancestor_id, distance in chain
            if cells.get(ancestor_id, {}).get("mastery") is None
            or cells[ancestor_id]["mastery"] < WEAK_THRESHOLD
        ]
        if not gaps:
            continue

        # 后面要学：已经有作答的后继点（先做过后续题，被前置卡住）
        blocked = [
            dependent
            for dependent in backward.get(point_id, [])
            if cells.get(dependent, {}).get("samples", 0) >= MIN_SAMPLE
        ]
        importance = cell.get("importance", 1.0)
        if blocked or importance >= 0.9:
            priority = PRIORITY_HIGH
            due = DUE_HIGH
        elif len(gaps) >= 2:
            priority = PRIORITY_MEDIUM
            due = DUE_MEDIUM
        else:
            priority = PRIORITY_LOW
            due = DUE_LOW

        gap_names = "、".join(cells.get(gid, {}).get("name", gid) for gid, _ in gaps)
        reason = (
            f"「{cell['name']}」还没练够（{cell['samples']} 条作答），"
            f"它的前置链上「{gap_names}」也还没过关；先把前置补上，后面这题会顺很多"
        )
        if blocked:
            reason += "；你已经在这个知识点的后继题上失分，前置补齐能直接提分"

        point_ids = [point_id] + [gid for gid, _ in gaps]
        actions: list[str] = []
        for gap_id, _ in gaps:
            actions.extend(_point_actions(gap_id, ctx, times=2))
        actions.append(f"预习「{cell['name']}」时先圈出要用到的前置（{'、'.join(gap_names)}）")

        items.append(
            {
                "type": PLAN_PREVIEW,
                "title": f"预习「{cell['name']}」前先补 {len(gaps)} 个前置",
                "reason": reason,
                "point_ids": point_ids,
                "point_names": [cells.get(pid, {}).get("name", pid) for pid in point_ids],
                "actions": actions,
                "priority": priority,
                "due_hint": due,
                "prereq_count": len(gaps),
            }
        )

    order = {PRIORITY_HIGH: 0, PRIORITY_MEDIUM: 1, PRIORITY_LOW: 2}
    items.sort(
        key=lambda item: (
            order[item["priority"]],
            -item["prereq_count"],
            item["point_ids"][0],
        )
    )
    return items[:10]


async def _review_items(
    session: AsyncSession, *, student_id: str, subject: str
) -> list[dict[str, Any]]:
    """复习：薄弱点 + 归因出的前置缺口，按「前置优先 / 薄弱优先 / 遗忘加权」排序。"""

    ctx = await _plan_context(session, student_id=student_id, subject=subject)
    cells = ctx["cells"]
    diagnosis = await diagnose(session, student_id=student_id, subject=subject)
    now = _now()

    prereq_gaps: dict[str, dict[str, Any]] = {}
    for item in diagnosis["items"]:
        for cause in item["causes"]:
            gap_id = cause["cause_point_id"]
            if gap_id not in cells:
                continue
            record = prereq_gaps.setdefault(
                gap_id,
                {
                    "gap_id": gap_id,
                    "blocks": [],
                    "reason": cause["reason"],
                    "confidence": cause["confidence"],
                    "rule_id": cause["rule_id"],
                },
            )
            record["blocks"].append(item["point_id"])
            if cause["confidence"] == "high" or (
                cause["confidence"] == "medium" and record["confidence"] != "high"
            ):
                record["confidence"] = cause["confidence"]

    entries: list[dict[str, Any]] = []

    # 前置缺口优先
    for gap_id, record in prereq_gaps.items():
        cell = cells.get(gap_id)
        if not cell:
            continue
        blocks = [b for b in record["blocks"] if b != gap_id]
        actions = _point_actions(gap_id, ctx)
        if record["rule_id"]:
            actions.append(
                f"按归因规则 {record['rule_id']} 专项练一题同类题，验证补完是否见效"
            )
        stale_days = _days_since(
            _last_practice_at(
                [e for e in ctx["events"] if _event_belongs_to(ctx, e, gap_id)]
            ),
            now,
        )
        entries.append(
            {
                # 前置优先 → 置信度高优先 → 薄弱优先（掌握度低优先）→ 遗忘加权
                "sort_key": (
                    0,
                    {"high": 0, "medium": 1, "low": 2}[record["confidence"]],
                    0 if cell["mastery"] is not None else 1,
                    cell["mastery"] if cell["mastery"] is not None else 0,
                    -stale_days,
                    gap_id,
                ),
                "item": {
                    "type": PLAN_REVIEW,
                    "title": f"先补前置「{cell['name']}」",
                    "reason": (
                        f"{record['reason'].rstrip('。')}；它卡着 "
                        f"{'、'.join(cells.get(b, {}).get('name', b) for b in blocks) or '后续知识点'}"
                    ),
                    "point_ids": [gap_id],
                    "point_names": [cell["name"]],
                    "actions": actions,
                    "priority": PRIORITY_HIGH
                    if record["confidence"] == "high"
                    else PRIORITY_MEDIUM,
                    "due_hint": DUE_HIGH if record["confidence"] == "high" else DUE_MEDIUM,
                    "confidence": record["confidence"],
                },
            }
        )

    # 薄弱点（已经在"前置缺口"里出现过的就不再重复列）
    for point_id, cell in cells.items():
        if not is_weak_cell(cell) or point_id in prereq_gaps:
            continue
        last = _last_practice_at(
            [e for e in ctx["events"] if _event_belongs_to(ctx, e, point_id)]
        )
        stale_days = _days_since(last, now)
        priority = PRIORITY_HIGH if stale_days >= 14 else PRIORITY_MEDIUM
        due = DUE_HIGH if stale_days >= 14 else DUE_MEDIUM
        entries.append(
            {
                "sort_key": (
                    1,
                    cell["mastery"] if cell["mastery"] is not None else 0,
                    -stale_days,
                    point_id,
                ),
                "item": {
                    "type": PLAN_REVIEW,
                    "title": f"复习「{cell['name']}」",
                    "reason": (
                        f"掌握度 {cell['mastery']}%（{cell['samples']} 条作答），"
                        + (
                            f"最近 {int(stale_days)} 天没练，遗忘风险高"
                            if stale_days < 999
                            else "还没有练习记录"
                        )
                    ),
                    "point_ids": [point_id],
                    "point_names": [cell["name"]],
                    "actions": _point_actions(point_id, ctx),
                    "priority": priority,
                    "due_hint": due,
                    "confidence": "",
                },
            }
        )

    entries.sort(key=lambda entry: entry["sort_key"])
    return [entry["item"] for entry in entries][:10]


def _event_belongs_to(ctx: dict[str, Any], event: Any, point_id: str) -> bool:
    """事件是否属于该知识点（按知识点名/别名/id 或多标签判定）。"""

    resolved = ctx["index"].get(event.knowledge_point or "")
    if resolved:
        return resolved == point_id
    return point_id in ctx["question_points"].get(event.question_id, [])


async def _habit_items(
    session: AsyncSession, *, student_id: str, subject: str
) -> list[dict[str, Any]]:
    """习惯调整：由错因维度分布驱动（不是知识点）。"""

    ctx = await _plan_context(session, student_id=student_id, subject=subject)
    events = ctx["events"]
    rules = taxonomy.habit_rules()

    wrong = [e for e in events if e.event_type in ANSWER_TYPES and not e.correct]
    total = len(wrong)
    if not total:
        return []

    counts: dict[str, int] = {}
    for event in wrong:
        key = event.dimension or ""
        if not key:
            continue
        counts[key] = counts.get(key, 0) + 1

    items: list[dict[str, Any]] = []
    for dimension, count in counts.items():
        percent = round(count / total * 100, 1)
        matched = [rule for rule in rules if rule.get("error_dimension") == dimension]
        # 该维度失分最集中的知识点（供界面提示，不展开成排名）
        point_ids: list[str] = []
        for event in wrong:
            if (event.dimension or "") != dimension:
                continue
            for point_id in ctx["cells"]:
                if _event_belongs_to(ctx, event, point_id):
                    if point_id not in point_ids:
                        point_ids.append(point_id)
                    break
        if matched:
            for rule in matched:
                actions = [rule.get("suggestion", "")]
                actions.append(
                    f"连续 3 天在错题本里筛出「{dimension}」的题，每题写清错在哪一步"
                )
                items.append(
                    {
                        "type": PLAN_HABIT,
                        "title": f"改掉「{dimension}」这类失分（{rule.get('category', '习惯')}）",
                        "reason": (
                            f"你的错题里「{dimension}」占 {percent}%（{count}/{total} 条），"
                            f"这类失分靠流程和习惯改，比多刷题更省力"
                        ),
                        "point_ids": point_ids[:5],
                        "point_names": [
                            ctx["cells"][pid]["name"]
                            for pid in point_ids[:5]
                            if pid in ctx["cells"]
                        ],
                        "actions": actions,
                        "priority": PRIORITY_HIGH if percent >= 30 else PRIORITY_MEDIUM,
                        "due_hint": DUE_HIGH if percent >= 30 else DUE_MEDIUM,
                        "dimension": dimension,
                        "percent": percent,
                        "rule_id": rule.get("id", ""),
                    }
                )
        else:
            items.append(
                {
                    "type": PLAN_HABIT,
                    "title": f"关注「{dimension}」这类失分",
                    "reason": (
                        f"你的错题里「{dimension}」占 {percent}%（{count}/{total} 条），"
                        f"先把它单独记下来，找出反复出错的题"
                    ),
                    "point_ids": point_ids[:5],
                    "point_names": [
                        ctx["cells"][pid]["name"]
                        for pid in point_ids[:5]
                        if pid in ctx["cells"]
                    ],
                    "actions": [
                        f"把「{dimension}」的错题单独抄一页，写清楚是哪一步没想通",
                        "连续一周每天回看这一页，删掉已经解决的",
                    ],
                    "priority": PRIORITY_MEDIUM,
                    "due_hint": DUE_MEDIUM,
                    "dimension": dimension,
                    "percent": percent,
                    "rule_id": "",
                }
            )

    items.sort(key=lambda item: (-item["percent"], item["title"]))
    return items[:8]


async def list_plans(
    session: AsyncSession, *, student_id: str, kind: str | None = None
) -> list[dict[str, Any]]:
    """已生成的计划列表（items 反序列化成数组）。"""

    stmt = select(StudyPlan).where(StudyPlan.student_id == student_id)
    if kind:
        stmt = stmt.where(StudyPlan.kind == kind)
    stmt = stmt.order_by(StudyPlan.created_at.desc())
    rows = (await session.execute(stmt)).scalars().all()

    out: list[dict[str, Any]] = []
    for row in rows:
        try:
            items = json.loads(row.items or "[]")
        except (TypeError, ValueError):
            items = []
        if not isinstance(items, list):
            items = []
        out.append(
            {
                "id": row.id,
                "student_id": row.student_id,
                "subject": row.subject,
                "kind": row.kind,
                "items": items,
                "created_at": row.created_at.isoformat() if row.created_at else "",
            }
        )
    return out
