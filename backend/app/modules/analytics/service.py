"""学情域服务：事件采集、掌握度算法、画像、班级看板、干预建议。

掌握度算法（确定性、可复算，不调模型）：
1. 只用**作答类**事件（answer / homework）算掌握度，复习事件不计入样本量，避免刷次数刷分；
2. 每条作答的权重 = 时效衰减 `0.5 ** (天数/30)` × 难度系数（基础 1.0 / 提高 1.2 / 挑战 1.5）；
   难题做对比正确更有说服力；
3. 掌握度 = 100 × Σ(正确 × 权重) / Σ权重，四舍五入到整数；
4. 样本量不足（< 5 条有效作答）时**不给掌握度**（返回 null），宁可说"数据还不够"也不编数字；
5. 趋势 = 最近 3 次作答正确率 − 更早的正确率，差 > 15 分记为上升，< −15 分记为下降。

隐私与红线：**不做排名**——所有输出只面向学生本人与任课教师，不做班级之间的公开排名。
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError, ErrorCode
from app.modules.analytics.models import Intervention, LearningEvent
from app.modules.analytics.schemas import EventIn

MIN_SAMPLE = 5
DECAY_HALF_LIFE_DAYS = 30.0
DIFFICULTY_WEIGHT = {"基础": 1.0, "提高": 1.2, "挑战": 1.5}
ANSWER_TYPES = {"answer", "homework"}
TREND_THRESHOLD = 0.15

# 错因维度 → 干预话术模板（规则生成，不调模型）
SUGGESTION_TEMPLATES = {
    "": "安排该知识点的专项练习，先回顾定义与公式，再做 5 道基础题。",
    "计算错误": "该知识点失分以计算失误为主：限时练 10 道计算题，做完逐题复算。",
    "概念不清": "该知识点失分以概念理解为主：先看一遍讲解，再用自己的话复述一遍定义。",
    "审题不清": "该知识点失分以审题为主：练习圈出题目条件与所求，做完对照题干复述答案。",
    "时间不够": "该知识点失分以速度为主：限时训练，先保证会做的题不丢分。",
    "方法不会": "该知识点失分以方法选择为主：整理常见题型的解法步骤，按题型分类练。",
}


def _utc(dt: datetime | None) -> datetime:
    """统一成 UTC aware（SQLite 取出来可能是 naive）。"""

    if dt is None:
        return datetime.now(timezone.utc)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _weight(event: LearningEvent, now: datetime) -> float:
    age_days = max(0.0, (now - _utc(event.occurred_at)).total_seconds() / 86400.0)
    decay = 0.5 ** (age_days / DECAY_HALF_LIFE_DAYS)
    return decay * DIFFICULTY_WEIGHT.get(event.difficulty, 1.0)


# ---------- 事件采集 ----------

async def ingest_events(session: AsyncSession, events: list[EventIn]) -> dict[str, int]:
    """批量写入学习事件（只追加）。

    带 `idempotency_key` 的事件**去重**：同一个键重复上报会被跳过，
    避免重复上报虚高样本量（样本量直接决定掌握度可不可信）。
    """

    now = datetime.now(timezone.utc)
    keys = [e.idempotency_key for e in events if e.idempotency_key]
    seen: set[str] = set()
    if keys:
        result = await session.execute(
            select(LearningEvent.idempotency_key).where(
                LearningEvent.idempotency_key.in_(keys)
            )
        )
        seen = {row for row in result.scalars().all() if row}

    accepted = 0
    skipped = 0
    local: set[str] = set()
    for item in events:
        key = item.idempotency_key
        if key:
            if key in seen or key in local:
                skipped += 1
                continue
            local.add(key)
        session.add(
            LearningEvent(
                student_id=item.student_id,
                class_id=item.class_id,
                subject=item.subject,
                knowledge_point=item.knowledge_point,
                question_id=item.question_id,
                event_type=item.event_type,
                correct=1 if item.correct else 0,
                difficulty=item.difficulty,
                dimension=item.dimension,
                duration_sec=item.duration_sec,
                score=item.score,
                idempotency_key=key,
                occurred_at=item.occurred_at or now,
                created_at=now,
            )
        )
        accepted += 1
    await session.commit()
    return {"accepted": accepted, "skipped": skipped}


async def list_events(
    session: AsyncSession,
    *,
    student_id: str | None = None,
    class_id: str | None = None,
    subject: str | None = None,
    limit: int = 1000,
) -> list[LearningEvent]:
    stmt = select(LearningEvent).order_by(LearningEvent.occurred_at.desc()).limit(limit)
    if student_id:
        stmt = stmt.where(LearningEvent.student_id == student_id)
    if class_id:
        stmt = stmt.where(LearningEvent.class_id == class_id)
    if subject:
        stmt = stmt.where(LearningEvent.subject == subject)
    result = await session.execute(stmt)
    return list(result.scalars().all())


# ---------- 掌握度 ----------

def _mastery_of(events: list[LearningEvent], now: datetime) -> dict[str, Any]:
    """按知识点算掌握度。events 已是该知识点的作答类事件（按时间升序）。"""

    answers = [e for e in events if e.event_type in ANSWER_TYPES]
    sample = len(answers)
    if sample == 0:
        return {"mastery": None, "sample_size": 0, "trend": "flat", "recent_accuracy": 0.0}

    total_weight = 0.0
    correct_weight = 0.0
    for event in answers:
        w = _weight(event, now)
        total_weight += w
        if event.correct:
            correct_weight += w
    # 样本量不足就不给掌握度：宁可说"数据还不够"，也不给一个不可靠的数字
    mastery = (
        round(100 * correct_weight / total_weight)
        if total_weight and sample >= MIN_SAMPLE
        else None
    )

    recent = answers[-3:]
    earlier = answers[:-3]
    recent_accuracy = sum(e.correct for e in recent) / len(recent) if recent else 0.0
    trend = "flat"
    if earlier:
        earlier_accuracy = sum(e.correct for e in earlier) / len(earlier)
        delta = recent_accuracy - earlier_accuracy
        if delta > TREND_THRESHOLD:
            trend = "up"
        elif delta < -TREND_THRESHOLD:
            trend = "down"

    return {
        "mastery": mastery,
        "sample_size": sample,
        "trend": trend,
        "recent_accuracy": round(recent_accuracy, 3),
    }


async def mastery_items(
    session: AsyncSession, *, student_id: str, subject: str
) -> list[dict[str, Any]]:
    """某学生某学科的知识点掌握度列表。"""

    rows = await list_events(session, student_id=student_id, subject=subject, limit=2000)
    now = datetime.now(timezone.utc)
    grouped: dict[str, list[LearningEvent]] = {}
    for row in rows:
        grouped.setdefault(row.knowledge_point or "未归类", []).append(row)

    items: list[dict[str, Any]] = []
    for knowledge_point, events in grouped.items():
        events = sorted(events, key=lambda e: _utc(e.occurred_at))
        stats = _mastery_of(events, now)
        items.append({"knowledge_point": knowledge_point, **stats})
    items.sort(key=lambda i: (i["mastery"] is None, -(i["mastery"] or 0), i["knowledge_point"]))
    return items


async def student_mastery(
    session: AsyncSession, *, student_id: str, subject: str
) -> dict[str, Any]:
    items = await mastery_items(session, student_id=student_id, subject=subject)
    usable = [i for i in items if i["mastery"] is not None]
    if not usable:
        raise AppError(
            ErrorCode.SAMPLE_INSUFFICIENT,
            f"样本量不足：{subject} 还没有足够的学习记录（每个知识点至少 {MIN_SAMPLE} 条作答）",
            data={"items": items},
        )
    return {
        "student_id": student_id,
        "subject": subject,
        "sample_size": sum(i["sample_size"] for i in items),
        "items": items,
    }


# ---------- 画像 ----------

async def student_profile(
    session: AsyncSession, *, student_id: str, subject: str
) -> dict[str, Any]:
    """优势 / 薄弱 / 建议（规则生成，不调模型）。"""

    items = await mastery_items(session, student_id=student_id, subject=subject)
    usable = [i for i in items if i["mastery"] is not None]
    suggestions: list[str] = []
    if usable:
        ranked = sorted(usable, key=lambda i: i["mastery"] or 0)
        weaknesses = ranked[:3]
        strengths = list(reversed(ranked[-3:]))
        for item in weaknesses:
            point = item["knowledge_point"]
            template = SUGGESTION_TEMPLATES.get("", "")
            suggestions.append(f"「{point}」掌握度 {item['mastery']}%，建议：{template}")
    else:
        strengths = []
        weaknesses = []
        suggestions = []

    return {
        "student_id": student_id,
        "subject": subject,
        "strengths": strengths,
        "weaknesses": weaknesses,
        "suggestions": suggestions,
    }


# ---------- 班级看板 ----------

async def class_mastery(
    session: AsyncSession, *, class_id: str, subject: str, top_n: int = 5
) -> dict[str, Any]:
    """班级知识点掌握度 + 薄弱 Top-N（不做班级之间的排名）。"""

    rows = await list_events(session, class_id=class_id, subject=subject, limit=5000)
    if not rows:
        raise AppError(
            ErrorCode.SAMPLE_INSUFFICIENT, "该班还没有学习记录", data={"class_id": class_id}
        )

    now = datetime.now(timezone.utc)
    by_student: dict[str, dict[str, list[LearningEvent]]] = {}
    for row in rows:
        by_student.setdefault(row.student_id, {}).setdefault(
            row.knowledge_point or "未归类", []
        ).append(row)

    point_mastery: dict[str, list[float]] = {}
    student_count = 0
    for _student, points in by_student.items():
        counted = False
        for knowledge_point, events in points.items():
            stats = _mastery_of(sorted(events, key=lambda e: _utc(e.occurred_at)), now)
            if stats["mastery"] is None:
                continue
            counted = True
            point_mastery.setdefault(knowledge_point, []).append(float(stats["mastery"]))
        if counted:
            student_count += 1

    weak_points = [
        {
            "knowledge_point": kp,
            "mastery": round(sum(values) / len(values)),
            "student_count": len(values),
        }
        for kp, values in point_mastery.items()
    ]
    if not weak_points:
        raise AppError(
            ErrorCode.SAMPLE_INSUFFICIENT,
            f"样本量不足：班级学习记录还不够（每个学生每个知识点至少 {MIN_SAMPLE} 条作答）",
            data={"class_id": class_id},
        )

    weak_points.sort(key=lambda p: p["mastery"])
    average = round(sum(p["mastery"] for p in weak_points) / len(weak_points))
    return {
        "class_id": class_id,
        "subject": subject,
        "student_count": student_count,
        "average_mastery": average,
        "weak_points": weak_points[:top_n],
    }


async def class_errors(
    session: AsyncSession, *, class_id: str, subject: str
) -> dict[str, Any]:
    """错因分布（按归因维度统计答错事件）。"""

    rows = await list_events(session, class_id=class_id, subject=subject, limit=5000)
    wrong = [r for r in rows if r.event_type in ANSWER_TYPES and not r.correct]
    counts: dict[str, int] = {}
    for row in wrong:
        key = row.dimension or "未归因"
        counts[key] = counts.get(key, 0) + 1
    dimensions = [
        {"dimension": key, "count": count, "percent": round(100 * count / len(wrong), 1) if wrong else 0.0}
        for key, count in counts.items()
    ]
    dimensions.sort(key=lambda d: d["count"], reverse=True)
    return {
        "class_id": class_id,
        "subject": subject,
        "total": len(wrong),
        "dimensions": dimensions,
    }


# ---------- 干预建议 ----------

async def create_intervention(
    session: AsyncSession, class_id: str, payload: dict[str, Any]
) -> dict[str, Any]:
    """教师确认后下发干预建议（写入即确认，留痕）。"""

    intervention = Intervention(
        id=uuid.uuid4().hex,
        class_id=class_id,
        student_id=payload.get("student_id", ""),
        knowledge_point=payload.get("knowledge_point", ""),
        suggestion=payload.get("suggestion", ""),
        source="rule",
        status="confirmed",
        confirmed_by=payload.get("confirmed_by", "teacher"),
        confirmed_at=datetime.now(timezone.utc),
    )
    session.add(intervention)
    await session.commit()
    await session.refresh(intervention)
    return intervention_payload(intervention)


async def list_interventions(
    session: AsyncSession, *, class_id: str, status: str | None = None
) -> list[dict[str, Any]]:
    stmt = select(Intervention).order_by(Intervention.created_at.desc())
    if class_id:
        stmt = stmt.where(Intervention.class_id == class_id)
    if status:
        stmt = stmt.where(Intervention.status == status)
    result = await session.execute(stmt)
    return [intervention_payload(row) for row in result.scalars().all()]


def intervention_payload(intervention: Intervention) -> dict[str, Any]:
    return {
        "id": intervention.id,
        "class_id": intervention.class_id,
        "student_id": intervention.student_id,
        "knowledge_point": intervention.knowledge_point,
        "suggestion": intervention.suggestion,
        "source": intervention.source,
        "status": intervention.status,
        "confirmed_by": intervention.confirmed_by,
        "confirmed_at": intervention.confirmed_at.isoformat() if intervention.confirmed_at else "",
        "created_at": intervention.created_at.isoformat() if intervention.created_at else "",
    }


def suggest_for_dimension(dimension: str) -> str:
    """错因维度 → 干预话术。"""

    return SUGGESTION_TEMPLATES.get(dimension, SUGGESTION_TEMPLATES[""])
