"""作业与批改域服务。

流程：布置作业 → 学生提交 → 生成批改任务 → 判分（客观题走确定性工具，
主观题走 AI 参考分，模型不可用则降级为规则分）→ 出结果与逐步依据 →
教师复核（新增 teacher 记录留痕）→ 错题本入库与重做。

红线：
- **AI 判分需复核**：主观题参考分一律 `pending_review=true`，正式成绩以复核为准；
- **依据可回溯**：每处得分都有要点、命中证据与规则编号；
  模型给的证据必须**逐字**来自学生作答，否则该要点按未命中处理；
- **工具优先于模型**：客观题一律走确定性工具，模型不参与。
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError, ErrorCode
from app.modules.ai.service import ai_call, make_orchestrator
from app.modules.grading import grader
from app.modules.grading.models import (
    Assignment,
    AssignmentItem,
    ErrorBookItem,
    ErrorRedo,
    GradingDetail,
    GradingResult,
    GradingTask,
    Submission,
)

GRADING_TOOL_VERSION = "grading-rules@1.0.0"
SUBJECTIVE_PROMPT_NAME = "grading.subjective"
SCORE_RANGE_RATIO = 0.2

_REPO_ROOT = Path(__file__).resolve().parents[4]
_SUBJECTIVE_SCHEMA_PATH = _REPO_ROOT / "docs" / "structured" / "grading-subjective.schema.json"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:16]}"


def _loads(raw: str, fallback: Any) -> Any:
    if not raw:
        return fallback
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return fallback


# ---------- 作业 ----------

async def create_assignment(
    session: AsyncSession, payload: dict[str, Any], teacher_id: str
) -> Assignment:
    """布置作业（题目在布置时做快照，之后题库变动不影响已布置的作业）。"""

    assignment = Assignment(
        id=_new_id("assign"),
        title=payload.get("title", ""),
        subject=payload.get("subject", "数学"),
        class_id=payload.get("class_id", ""),
        teacher_id=teacher_id,
        status="published",
        full_score=0.0,
    )
    session.add(assignment)

    total = 0.0
    for index, item in enumerate(payload.get("items", []), start=1):
        points = item.get("points") or []
        options = item.get("options") or []
        row = AssignmentItem(
            assignment_id=assignment.id,
            item_no=index,
            question_id=item.get("question_id", ""),
            question_type=item.get("question_type", "single_choice"),
            stem=item.get("stem", ""),
            options=json.dumps(options, ensure_ascii=False),
            answer=item.get("answer", ""),
            knowledge_point=item.get("knowledge_point", ""),
            difficulty=item.get("difficulty", "基础"),
            full_score=float(item.get("full_score", 0) or 0),
            points=json.dumps(points, ensure_ascii=False),
            aliases=json.dumps(item.get("aliases") or [], ensure_ascii=False),
            unit=item.get("unit", ""),
            tol=float(item.get("tol", 0.001) or 0.001),
        )
        total += row.full_score
        session.add(row)

    assignment.full_score = total
    await session.commit()
    return assignment


async def list_assignments(
    session: AsyncSession,
    *,
    class_id: str | None = None,
    subject: str | None = None,
    limit: int = 50,
) -> list[dict[str, Any]]:
    """作业摘要列表（只给布置信息，不含题目与标准答案）。"""

    stmt = select(Assignment)
    if class_id:
        stmt = stmt.where(Assignment.class_id == class_id)
    if subject:
        stmt = stmt.where(Assignment.subject == subject)
    stmt = stmt.order_by(Assignment.created_at.desc(), Assignment.id).limit(
        min(max(limit, 1), 100)
    )
    rows = list((await session.execute(stmt)).scalars().all())
    ids = [row.id for row in rows]
    counts: dict[str, int] = {}
    if ids:
        count_rows = (
            await session.execute(
                select(AssignmentItem.assignment_id, func.count(AssignmentItem.id))
                .where(AssignmentItem.assignment_id.in_(ids))
                .group_by(AssignmentItem.assignment_id)
            )
        ).all()
        counts = {aid: int(total) for aid, total in count_rows}
    return [
        {
            "id": row.id,
            "title": row.title,
            "subject": row.subject,
            "class_id": row.class_id,
            "full_score": row.full_score,
            "status": row.status,
            "item_count": counts.get(row.id, 0),
            "created_at": row.created_at.isoformat() if row.created_at else "",
        }
        for row in rows
    ]


async def get_assignment(session: AsyncSession, assignment_id: str) -> Assignment:
    assignment = await session.get(Assignment, assignment_id)
    if assignment is None:
        raise AppError(ErrorCode.NOT_FOUND, f"作业不存在：{assignment_id}", http_status=404)
    return assignment


async def list_assignment_items(session: AsyncSession, assignment_id: str) -> list[AssignmentItem]:
    stmt = (
        select(AssignmentItem)
        .where(AssignmentItem.assignment_id == assignment_id)
        .order_by(AssignmentItem.item_no)
    )
    return list((await session.execute(stmt)).scalars().all())


# ---------- 提交与判分 ----------

async def submit_and_grade(
    session: AsyncSession,
    assignment: Assignment,
    student_id: str,
    answers: dict[str, str],
    idempotency_key: str | None,
) -> tuple[Submission, GradingTask]:
    """提交作答并生成批改任务（判分同步跑完，任务状态直接可读）。"""

    if idempotency_key:
        stmt = select(Submission).where(Submission.idempotency_key == idempotency_key)
        existing = (await session.execute(stmt)).scalars().first()
        if existing is not None:
            raise AppError(
                ErrorCode.DUPLICATE_SUBMISSION,
                "该提交已存在（幂等键重复）",
                data={"submission_id": existing.id},
            )

    submission = Submission(
        id=_new_id("sub"),
        assignment_id=assignment.id,
        student_id=student_id,
        answers=json.dumps(answers, ensure_ascii=False),
        idempotency_key=idempotency_key,
        status="submitted",
    )
    task = GradingTask(
        id=_new_id("gtask"),
        submission_id=submission.id,
        assignment_id=assignment.id,
        student_id=student_id,
        status="running",
        progress=0,
    )
    session.add_all([submission, task])
    await session.commit()

    result = await run_grading(session, assignment, submission, task, student_id)
    return submission, result


async def run_grading(
    session: AsyncSession,
    assignment: Assignment,
    submission: Submission,
    task: GradingTask,
    student_id: str,
) -> GradingTask:
    """判分主流程：客观题走工具，主观题走 AI（不可用则降级）。"""

    items = await list_assignment_items(session, assignment.id)
    answers = _loads(submission.answers, {})
    result = GradingResult(
        id=_new_id("gres"),
        task_id=task.id,
        assignment_id=assignment.id,
        submission_id=submission.id,
        student_id=student_id,
        subject=assignment.subject,
        total_score=0.0,
        full_score=assignment.full_score,
    )
    session.add(result)

    degraded = False
    degrade_reason = ""
    total = 0.0
    details: list[GradingDetail] = []
    subjective_items: list[dict[str, Any]] = []

    for item in items:
        answer = answers.get(str(item.item_no), "")
        if item.question_type == "subjective":
            points = _loads(item.points, [])
            subjective_items.append(
                {
                    "item_no": item.item_no,
                    "stem": item.stem,
                    "points": points,
                    "answer": answer,
                    "full_score": item.full_score,
                }
            )
            continue

        grade = grader.grade_objective(
            question_type=item.question_type,
            student_answer=answer,
            standard_answer=item.answer,
            full_score=item.full_score,
            tol=item.tol,
            aliases=_loads(item.aliases, []),
            unit=item.unit,
        )
        total += grade.score
        details.append(
            GradingDetail(
                result_id=result.id,
                item_no=item.item_no,
                point=_objective_point_text(item),
                hit=1 if grade.hit else 0,
                evidence=answer,
                score=grade.score,
                full_score=item.full_score,
                rule_id=grade.rule_id,
                source="rule",
            )
        )

    # 主观题：走 AI 参考分；模型不可用则降级为规则分
    ai_provider = ""
    ai_model = ""
    if subjective_items:
        scored, is_degraded, reason, provider_info = await _score_subjective(
            session, assignment, subjective_items, student_id
        )
        degraded = degraded or is_degraded
        degrade_reason = degrade_reason or reason
        ai_provider, ai_model = provider_info
        for entry in scored:
            total += entry["reference_score"]
            details.extend(
                GradingDetail(
                    result_id=result.id,
                    item_no=entry["item_no"],
                    point=point["point"],
                    hit=1 if point["hit"] else 0,
                    evidence=point["evidence"],
                    score=point["score"],
                    full_score=point["full_score"],
                    rule_id="R-SUBJ-01",
                    source="ai" if not is_degraded else "rule",
                )
                for point in entry["points"]
            )

    result.total_score = round(total, 2)
    result.degraded = 1 if degraded else 0
    result.degrade_reason = degrade_reason
    result.ai_provider = ai_provider
    result.ai_model = ai_model

    task.status = "done"
    task.progress = 100
    task.degraded = 1 if degraded else 0
    task.degrade_reason = degrade_reason
    task.finished_at = _now()
    submission.status = "graded"

    session.add_all(details)
    await session.commit()

    await _write_error_book(session, assignment, items, answers, result, student_id)
    await _report_learning_events(session, assignment, items, answers, result, student_id)
    return task


def _objective_point_text(item: AssignmentItem) -> str:
    """客观题的"要点"文案：说清判的是什么。"""

    label = {
        "single_choice": "选项与标准答案一致",
        "multi_choice": "多选按规则判分（全对 / 少选无错选得一半 / 有错选不得分）",
        "numeric": "数值在容差内",
        "fill_blank": "填空与标准答案一致",
        "expression": "表达式形式等价",
    }.get(item.question_type, "按规则判分")
    return f"{label}（{GRADING_TOOL_VERSION}）"


# ---------- 主观题 ----------

def _load_subjective_schema() -> dict[str, Any]:
    """读冻结的 JSON Schema（去掉非标准的说明字段）。"""

    if not _SUBJECTIVE_SCHEMA_PATH.exists():
        return {}
    data = json.loads(_SUBJECTIVE_SCHEMA_PATH.read_text(encoding="utf-8"))
    data.pop("$schema", None)
    data.pop("x-usage", None)
    return data


def _score_range(score: float, full_score: float) -> list[float]:
    """参考分区间：r = 满分 × 0.2，四舍五入到 0.5。"""

    radius = round(full_score * SCORE_RANGE_RATIO * 2) / 2
    return [max(0.0, round(score - radius, 2)), min(full_score, round(score + radius, 2))]


def _verify_evidence(evidence: str, answer: str) -> tuple[bool, str]:
    """证据必须逐字来自学生作答，否则按未命中处理。"""

    text = (evidence or "").strip()
    if not text:
        return False, ""
    if text in answer:
        return True, text
    # 允许模型改了空白与全角，但取回的仍然是原文片段
    norm_evidence = grader.normalize_text(text)
    norm_answer = grader.normalize_text(answer)
    if norm_evidence and norm_evidence in norm_answer:
        return True, text
    return False, ""


async def _score_subjective(
    session: AsyncSession,
    assignment: Assignment,
    items: list[dict[str, Any]],
    student_id: str,
) -> tuple[list[dict[str, Any]], bool, str, tuple[str, str]]:
    """对主观题给参考分。

    返回 (逐题结果, 是否降级, 降级原因, (provider, 模型名))。
    模型不可用时走 `grader.grade_subjective_by_rule` 的降级规则分。
    """

    from app.modules.ai.prompts import get_prompt

    template = await get_prompt(session, SUBJECTIVE_PROMPT_NAME)
    results: list[dict[str, Any]] = []
    degraded = False
    degrade_reason = ""
    ai_provider = ""
    ai_model = ""

    for item in items:
        points = item["points"]
        answer = item["answer"]
        full_score = float(item["full_score"])
        scored_points: list[dict[str, Any]] = []
        item_degraded = False
        reason = ""

        if answer.strip():
            prompt_points = "\n".join(
                f"- {p['point']}（满分 {p['score']} 分）" for p in points
            )
            orchestrator = make_orchestrator(session, user_id=student_id)
            try:
                async with ai_call(
                    session,
                    task="grading.subjective",
                    target_type="grading_result",
                    target_id=item["item_no"],
                    user_id=student_id,
                ):
                    run = await orchestrator.run_structured(
                        task="grading.subjective",
                        messages=[
                            {"role": "system", "content": template.system},
                            {
                                "role": "user",
                                "content": template.render_user(
                                    subject=assignment.subject,
                                    stem=item["stem"],
                                    points=prompt_points,
                                    answer=answer,
                                ),
                            },
                        ],
                        schema=_SubjectiveModel,
                        json_schema=_load_subjective_schema() or None,
                        prompt_version=template.version,
                        tool_version=GRADING_TOOL_VERSION,
                        fallback=lambda: _SubjectiveModel(
                            score=0.0,
                            score_range=[0.0, full_score],
                            points=[],
                            pending_review=True,
                        ),
                    )
                model_points = run.data.points
                ai_provider = run.provider or ai_provider
                ai_model = run.model or ai_model
                if len(model_points) != len(points):
                    # 模型没按要点逐条给 → 当作不可用，走降级规则分
                    item_degraded = True
                    reason = "模型输出与评分要点数量不一致，改用降级规则分"
                    model_points = []
                for index, point in enumerate(points):
                    matched = model_points[index] if index < len(model_points) else None
                    hit = bool(matched.hit) if matched else False
                    evidence = matched.evidence if matched else ""
                    score = float(matched.score) if matched else 0.0
                    ok, verbatim = _verify_evidence(evidence, answer)
                    if hit and not ok:
                        # 证据不是原文 → 该要点按未命中处理（依据可回溯优先）
                        hit = False
                        score = 0.0
                        evidence = ""
                    if not hit:
                        score = 0.0
                        evidence = ""
                    scored_points.append(
                        {
                            # 要点原文一律取自题目（模型回写的 point 只作兜底），
                            # 这样"依据"永远指向题目本身，不受模型措辞影响
                            "point": point["point"] or (matched.point if matched else ""),
                            "hit": hit,
                            "evidence": verbatim,
                            "score": score,
                            "full_score": float(point["score"]),
                        }
                    )
                if run.degraded:
                    item_degraded = True
                    reason = "模型不可用，主观题只给降级规则分"
            except AppError:
                raise
            except Exception as exc:  # noqa: BLE001  模型侧异常一律降级，不静默失败
                item_degraded = True
                reason = f"模型调用失败（{type(exc).__name__}），主观题只给降级规则分"

        if item_degraded or not scored_points:
            scored_points = []
            rule_points = grader.grade_subjective_by_rule(points, answer)
            for point, rule in zip(points, rule_points, strict=False):
                hit, verbatim = _verify_evidence(rule["evidence"], answer)
                scored_points.append(
                    {
                        "point": point["point"],
                        "hit": hit,
                        "evidence": verbatim,
                        "score": float(point["score"]) if hit else 0.0,
                        "full_score": float(point["score"]),
                    }
                )
            item_degraded = True
            reason = reason or "模型不可用，主观题只给降级规则分"

        total = round(sum(p["score"] for p in scored_points), 2)
        results.append(
            {
                "item_no": item["item_no"],
                "points": scored_points,
                "reference_score": total,
                "score_range": _score_range(total, full_score),
                "pending_review": True,
            }
        )
        degraded = degraded or item_degraded
        degrade_reason = degrade_reason or reason

    # 参考分出自哪个 provider / 模型（留痕，界面上要写明）
    provider_info = (ai_provider, ai_model)

    return results, degraded, degrade_reason, provider_info


class _SubjectivePoint(BaseModel):
    """模型对单条要点的判断。

    `point` 允许缺省：要点原文以**题目**为准，模型只回答"命中没有、证据是哪句、给几分"，
    输出更短、更不容易跑偏（推理型模型常自作主张改写要点）。
    """

    point: str = ""
    hit: bool = False
    evidence: str = ""
    score: float = 0.0


class _SubjectiveModel(BaseModel):
    """AI 主观题输出（结构对齐 `docs/structured/grading-subjective.schema.json`）。"""

    score: float
    score_range: list[float]
    points: list[_SubjectivePoint]
    pending_review: bool = True


# ---------- 错题本 ----------

async def _write_error_book(
    session: AsyncSession,
    assignment: Assignment,
    items: list[AssignmentItem],
    answers: dict[str, str],
    result: GradingResult,
    student_id: str,
) -> None:
    """错题入库：只收客观题错题（主观题由教师复核后才算正式错题）。"""

    for item in items:
        if item.question_type == "subjective":
            continue
        answer = answers.get(str(item.item_no), "")
        grade = grader.grade_objective(
            question_type=item.question_type,
            student_answer=answer,
            standard_answer=item.answer,
            full_score=item.full_score,
            tol=item.tol,
            aliases=_loads(item.aliases, []),
            unit=item.unit,
        )
        if grade.hit:
            continue
        session.add(
            ErrorBookItem(
                id=_new_id("err"),
                student_id=student_id,
                subject=assignment.subject,
                knowledge_point=item.knowledge_point,
                question=item.stem,
                answer=item.answer,
                source=f"{assignment.title} / 第 {item.item_no} 题",
                wrong_reason=grade.reason,
                difficulty=item.difficulty,
                status="待订正",
                redo_count=0,
                result_id=result.id,
            )
        )
    await session.commit()


async def _report_learning_events(
    session: AsyncSession,
    assignment: Assignment,
    items: list[AssignmentItem],
    answers: dict[str, str],
    result: GradingResult,
    student_id: str,
) -> None:
    """把批改结果写进学习事件（学情域据此算掌握度）。

    幂等键 = `grading:{结果ID}:{题号}`，重复调用不会把样本量刷高。
    """

    from app.modules.analytics.schemas import EventIn
    from app.modules.analytics.service import ingest_events

    events: list[EventIn] = []
    for item in items:
        answer = answers.get(str(item.item_no), "")
        if item.question_type == "subjective":
            correct = 1 if answer.strip() else 0
        else:
            grade = grader.grade_objective(
                question_type=item.question_type,
                student_answer=answer,
                standard_answer=item.answer,
                full_score=item.full_score,
                tol=item.tol,
                aliases=_loads(item.aliases, []),
                unit=item.unit,
            )
            correct = 1 if grade.hit else 0
        events.append(
            EventIn(
                student_id=student_id,
                class_id=assignment.class_id,
                subject=assignment.subject,
                knowledge_point=item.knowledge_point,
                question_id=item.question_id or str(item.item_no),
                event_type="homework",
                idempotency_key=f"grading:{result.id}:{item.item_no}"[:64],
                correct=bool(correct),
                difficulty=item.difficulty,
                score=0.0,
            )
        )
    if not events:
        return
    try:
        await ingest_events(session, events)
    except Exception:  # noqa: BLE001  学情上报失败不影响判分结果
        return


async def list_error_book(
    session: AsyncSession,
    student_id: str,
    knowledge_point: str | None = None,
    status: str | None = None,
) -> list[ErrorBookItem]:
    stmt = select(ErrorBookItem).where(ErrorBookItem.student_id == student_id)
    if knowledge_point:
        stmt = stmt.where(ErrorBookItem.knowledge_point == knowledge_point)
    if status:
        stmt = stmt.where(ErrorBookItem.status == status)
    stmt = stmt.order_by(ErrorBookItem.created_at.desc())
    return list((await session.execute(stmt)).scalars().all())


async def redo_error(
    session: AsyncSession, error: ErrorBookItem, student_id: str, answer: str
) -> tuple[ErrorBookItem, ErrorRedo]:
    """错题重做：记一条重做记录，答对则标记订正完成。"""

    correct = _answer_matches(error, answer)
    record = ErrorRedo(
        error_id=error.id,
        student_id=student_id,
        answer=answer,
        correct=1 if correct else 0,
    )
    error.redo_count += 1
    if correct:
        error.status = "已订正"
    else:
        error.status = "订正中"
    session.add(record)
    await session.commit()
    return error, record


def _answer_matches(error: ErrorBookItem, answer: str) -> bool:
    """错题重做判定：能按题型判就按题型判，否则按归一文本比。"""

    text = (answer or "").strip()
    if not text:
        return False
    standard = (error.answer or "").strip()
    if grader.normalize_unit(text) == grader.normalize_unit(standard):
        return True
    try:
        value = grader.to_float(text)
        expected = grader.to_float(standard)
    except ValueError:
        value = expected = None
    if value is not None and expected is not None:
        return abs(value - expected) <= 0.001
    return False


# ---------- 载荷 ----------

def detail_payload(row: GradingDetail) -> dict[str, Any]:
    return {
        "item_no": row.item_no,
        "point": row.point,
        "hit": bool(row.hit),
        "evidence": row.evidence,
        "score": row.score,
        "full_score": row.full_score,
        "rule_id": row.rule_id,
        "source": row.source,
    }


async def get_result(session: AsyncSession, result_id: str) -> GradingResult:
    result = await session.get(GradingResult, result_id)
    if result is None:
        raise AppError(ErrorCode.NOT_FOUND, f"批改结果不存在：{result_id}", http_status=404)
    return result


async def get_result_by_task(session: AsyncSession, task_id: str) -> GradingResult:
    """按批改任务取结果。"""

    stmt = select(GradingResult).where(GradingResult.task_id == task_id)
    result = (await session.execute(stmt)).scalars().first()
    if result is None:
        raise AppError(ErrorCode.NOT_FOUND, f"批改结果不存在：task={task_id}", http_status=404)
    return result


async def list_details(session: AsyncSession, result_id: str) -> list[GradingDetail]:
    stmt = (
        select(GradingDetail)
        .where(GradingDetail.result_id == result_id)
        .order_by(GradingDetail.item_no, GradingDetail.id)
    )
    return list((await session.execute(stmt)).scalars().all())


_SOURCE_PRIORITY = {"teacher": 3, "ai": 2, "rule": 1}


def dedupe_details(rows: list[GradingDetail]) -> list[dict[str, Any]]:
    """同一 (题号, 要点) 只取一条：优先级 teacher > ai > rule。

    复核记录与原记录不重复计分，但原记录仍在 `history` 里保留。
    """

    best: dict[tuple[int, str], GradingDetail] = {}
    for row in rows:
        key = (row.item_no, row.point)
        current = best.get(key)
        if current is None or _SOURCE_PRIORITY.get(row.source, 0) > _SOURCE_PRIORITY.get(
            current.source, 0
        ):
            best[key] = row
    return [detail_payload(row) for row in sorted(best.values(), key=lambda r: (r.item_no, r.id))]


def result_payload(
    result: GradingResult,
    details: list[GradingDetail],
    items: list[AssignmentItem],
    answers: dict[str, str] | None = None,
) -> dict[str, Any]:
    """批改结果载荷：总分、客观题明细、主观题参考分与区间、复核信息。"""

    answers = answers or {}
    picked = dedupe_details(details)
    by_item: dict[int, list[dict[str, Any]]] = {}
    for detail in picked:
        by_item.setdefault(detail["item_no"], []).append(detail)

    objective: list[dict[str, Any]] = []
    subjective: list[dict[str, Any]] = []
    for item in items:
        entry_details = by_item.get(item.item_no, [])
        if item.question_type == "subjective":
            score = round(sum(d["score"] for d in entry_details), 2)
            full = item.full_score
            reference = score
            reviewed = bool(result.reviewed_at) and result.reviewer != ""
            subjective.append(
                {
                    "item_no": item.item_no,
                    "stem": item.stem,
                    "reference_score": reference,
                    "score_range": _score_range(reference, full),
                    "pending_review": not reviewed,
                    "review": (
                        {
                            "final_score": result.final_score,
                            "comment": result.review_comment,
                            "reviewer": result.reviewer,
                            "reviewed_at": result.reviewed_at.isoformat()
                            if result.reviewed_at
                            else "",
                        }
                        if reviewed
                        else None
                    ),
                }
            )
        else:
            score = round(sum(d["score"] for d in entry_details), 2)
            objective.append(
                {
                    "item_no": item.item_no,
                    "stem": item.stem,
                    "answer": item.answer,
                    "student_answer": answers.get(str(item.item_no), ""),
                    "score": score,
                    "full_score": item.full_score,
                    "correct": score >= item.full_score > 0,
                    "rule_id": entry_details[0]["rule_id"] if entry_details else "",
                }
            )

    total = result.final_score if result.final_score is not None else result.total_score
    return {
        "id": result.id,
        "assignment_id": result.assignment_id,
        "submission_id": result.submission_id,
        "task_id": result.task_id,
        "student_id": result.student_id,
        "subject": result.subject,
        "total_score": total,
        "full_score": result.full_score,
        "degraded": bool(result.degraded),
        "degrade_reason": result.degrade_reason,
        "ai_provider": result.ai_provider,
        "ai_model": result.ai_model,
        "objective": objective,
        "subjective": subjective,
        "review": (
            {
                "final_score": result.final_score,
                "comment": result.review_comment,
                "reviewer": result.reviewer,
                "reviewed_at": result.reviewed_at.isoformat() if result.reviewed_at else "",
            }
            if result.reviewed_at
            else None
        ),
        "created_at": result.created_at.isoformat() if result.created_at else "",
    }


def task_payload(task: GradingTask) -> dict[str, Any]:
    return {
        "id": task.id,
        "submission_id": task.submission_id,
        "assignment_id": task.assignment_id,
        "student_id": task.student_id,
        "status": task.status,
        "progress": task.progress,
        "degraded": bool(task.degraded),
        "degrade_reason": task.degrade_reason,
        "created_at": task.created_at.isoformat() if task.created_at else "",
        "finished_at": task.finished_at.isoformat() if task.finished_at else "",
    }


def error_book_payload(row: ErrorBookItem) -> dict[str, Any]:
    return {
        "id": row.id,
        "student_id": row.student_id,
        "subject": row.subject,
        "knowledge_point": row.knowledge_point,
        "question": row.question,
        "answer": row.answer,
        "source": row.source,
        "wrong_reason": row.wrong_reason,
        "difficulty": row.difficulty,
        "status": row.status,
        "redo_count": row.redo_count,
        "created_at": row.created_at.isoformat() if row.created_at else "",
    }


# ---------- 教师复核 ----------

async def review_result(
    session: AsyncSession,
    result: GradingResult,
    payload: dict[str, Any],
) -> GradingResult:
    """教师复核：新增 `source=teacher` 记录留痕，原记录不覆盖。"""

    reviewer = payload.get("reviewer", "teacher")
    comment = payload.get("comment", "")
    item_scores = payload.get("items") or []

    if item_scores:
        rows = await list_details(session, result.id)
        latest: dict[int, list[GradingDetail]] = {}
        for row in rows:
            if row.source == "teacher":
                continue
            latest.setdefault(row.item_no, []).append(row)
        for entry in item_scores:
            item_no = int(entry["item_no"])
            candidates = latest.get(item_no) or []
            point = candidates[0].point if candidates else f"第 {item_no} 题（教师复核）"
            full_score = candidates[0].full_score if candidates else 0.0
            session.add(
                GradingDetail(
                    result_id=result.id,
                    item_no=item_no,
                    point=point,
                    hit=1 if float(entry["score"]) >= full_score > 0 else 0,
                    evidence="",
                    score=float(entry["score"]),
                    full_score=full_score,
                    rule_id="R-SUBJ-01",
                    source="teacher",
                )
            )
        final_score = round(sum(float(e["score"]) for e in item_scores), 2)
    else:
        final_score = payload.get("final_score")
        final_score = result.total_score if final_score is None else float(final_score)

    result.final_score = final_score
    result.review_comment = comment
    result.reviewer = reviewer
    result.reviewed_at = _now()
    await session.commit()
    return result
