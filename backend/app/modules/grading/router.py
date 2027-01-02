"""作业与批改域路由（契约 §3）。

原属 B 线，2026-12-31 起由 A 代做；路径与字段以 `docs/api-contract.md` §3 为准。
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import current_user
from app.core.db import get_session
from app.core.errors import AppError, ErrorCode, ok
from app.modules.grading import service
from app.modules.grading.schemas import (
    AssignmentCreate,
    RedoRequest,
    ReviewRequest,
    SubmissionCreate,
)

assignments_router = APIRouter(prefix="/assignments", tags=["作业与批改"])
grading_tasks_router = APIRouter(prefix="/grading-tasks", tags=["作业与批改"])
grading_results_router = APIRouter(prefix="/grading-results", tags=["作业与批改"])
error_book_router = APIRouter(prefix="/error-book", tags=["作业与批改"])


# ---------- 作业 ----------

@assignments_router.post("")
async def create_assignment(
    req: AssignmentCreate,
    request: Request,
    session: AsyncSession = Depends(get_session),
):
    """布置作业（题目做快照，之后题库变动不影响已布置的作业）。"""

    user = current_user(request)
    if not user.can_manage:
        raise AppError(ErrorCode.FORBIDDEN, "只有教师可以布置作业", http_status=403)
    assignment = await service.create_assignment(
        session, req.model_dump(), teacher_id=user.user_id
    )
    items = await service.list_assignment_items(session, assignment.id)
    return ok(
        {
            "id": assignment.id,
            "title": assignment.title,
            "subject": assignment.subject,
            "class_id": assignment.class_id,
            "full_score": assignment.full_score,
            "status": assignment.status,
            "items": [
                {
                    "item_no": item.item_no,
                    "question_type": item.question_type,
                    "stem": item.stem,
                    "full_score": item.full_score,
                    "knowledge_point": item.knowledge_point,
                }
                for item in items
            ],
            "created_at": assignment.created_at.isoformat() if assignment.created_at else "",
        }
    )


@assignments_router.get("")
async def list_assignments(
    class_id: str | None = Query(None),
    subject: str | None = Query(None),
    limit: int = Query(50, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
):
    """作业列表（摘要）：可按班级、学科筛选，不含题目与标准答案。"""

    return ok(
        await service.list_assignments(
            session, class_id=class_id, subject=subject, limit=limit
        )
    )


@assignments_router.get("/{assignment_id}")
async def assignment_detail(
    assignment_id: str, session: AsyncSession = Depends(get_session)
):
    """作业详情（不含标准答案，学生端不外泄答案）。"""

    assignment = await service.get_assignment(session, assignment_id)
    items = await service.list_assignment_items(session, assignment_id)
    return ok(
        {
            "id": assignment.id,
            "title": assignment.title,
            "subject": assignment.subject,
            "class_id": assignment.class_id,
            "full_score": assignment.full_score,
            "status": assignment.status,
            "items": [
                {
                    "item_no": item.item_no,
                    "question_type": item.question_type,
                    "stem": item.stem,
                    "options": item.options,
                    "full_score": item.full_score,
                    "knowledge_point": item.knowledge_point,
                    "difficulty": item.difficulty,
                }
                for item in items
            ],
            "created_at": assignment.created_at.isoformat() if assignment.created_at else "",
        }
    )


@assignments_router.post("/{assignment_id}/submissions")
async def submit(
    assignment_id: str,
    req: SubmissionCreate,
    request: Request,
    session: AsyncSession = Depends(get_session),
):
    """提交作答：生成批改任务并同步判分（幂等键重复直接拒绝）。"""

    user = current_user(request)
    assignment = await service.get_assignment(session, assignment_id)
    submission, task = await service.submit_and_grade(
        session,
        assignment,
        student_id=user.user_id,
        answers=req.answers,
        idempotency_key=req.idempotency_key,
    )
    return ok(
        {
            "submission_id": submission.id,
            "grading_task_id": task.id,
            "status": task.status,
            "progress": task.progress,
        }
    )


# ---------- 批改任务与结果 ----------

@grading_tasks_router.get("/{task_id}")
async def task_status(task_id: str, session: AsyncSession = Depends(get_session)):
    """批改任务状态（状态、进度、是否降级）。"""

    task = await session.get(service.GradingTask, task_id)
    if task is None:
        raise AppError(ErrorCode.NOT_FOUND, f"批改任务不存在：{task_id}", http_status=404)
    return ok(service.task_payload(task))


@grading_tasks_router.get("/{task_id}/result")
async def task_result(task_id: str, session: AsyncSession = Depends(get_session)):
    """批改结果：总分、客观题明细、主观题参考分与区间。"""

    task = await session.get(service.GradingTask, task_id)
    if task is None:
        raise AppError(ErrorCode.NOT_FOUND, f"批改任务不存在：{task_id}", http_status=404)
    result = await service.get_result_by_task(session, task_id)
    details = await service.list_details(session, result.id)
    items = await service.list_assignment_items(session, result.assignment_id)
    submission = await session.get(service.Submission, result.submission_id)
    answers = {}
    if submission is not None:
        import json

        answers = json.loads(submission.answers or "{}")
    return ok(service.result_payload(result, details, items, answers))


@grading_tasks_router.get("/{task_id}/details")
async def task_details(task_id: str, session: AsyncSession = Depends(get_session)):
    """逐步评分依据：评分要点 + 命中证据 + 规则编号。

    `details` 是汇总口径（同一题同一要点只取一条，teacher > ai > rule）；
    `history` 保留全部记录（含复核前的原始记录），复核留痕不被覆盖。
    """

    task = await session.get(service.GradingTask, task_id)
    if task is None:
        raise AppError(ErrorCode.NOT_FOUND, f"批改任务不存在：{task_id}", http_status=404)
    result = await service.get_result_by_task(session, task_id)
    rows = await service.list_details(session, result.id)
    return ok(
        {
            "result_id": result.id,
            "details": service.dedupe_details(rows),
            "history": [service.detail_payload(row) for row in rows],
        }
    )


@grading_results_router.post("/{result_id}/review")
async def review(
    result_id: str,
    req: ReviewRequest,
    request: Request,
    session: AsyncSession = Depends(get_session),
):
    """教师复核：新增 teacher 记录留痕，正式成绩以复核为准。"""

    user = current_user(request)
    if not user.can_manage:
        raise AppError(ErrorCode.FORBIDDEN, "只有教师可以复核成绩", http_status=403)
    result = await service.get_result(session, result_id)
    payload = req.model_dump()
    payload.setdefault("reviewer", user.user_id)
    if not payload.get("reviewer"):
        payload["reviewer"] = user.user_id
    result = await service.review_result(session, result, payload)
    details = await service.list_details(session, result.id)
    items = await service.list_assignment_items(session, result.assignment_id)
    return ok(service.result_payload(result, details, items))


# ---------- 错题本 ----------

@error_book_router.get("")
async def list_errors(
    request: Request,
    knowledge_point: str | None = Query(None),
    status: str | None = Query(None, description="待订正 | 订正中 | 已订正"),
    session: AsyncSession = Depends(get_session),
):
    """错题列表（只看本人数据）。"""

    user = current_user(request)
    rows = await service.list_error_book(
        session, user.user_id, knowledge_point=knowledge_point, status=status
    )
    return ok([service.error_book_payload(row) for row in rows])


@error_book_router.post("/{error_id}/redo")
async def redo(
    error_id: str,
    req: RedoRequest,
    request: Request,
    session: AsyncSession = Depends(get_session),
):
    """错题重做：记一条重做记录，答对则标记订正完成。"""

    user = current_user(request)
    error = await session.get(service.ErrorBookItem, error_id)
    if error is None:
        raise AppError(ErrorCode.NOT_FOUND, f"错题不存在：{error_id}", http_status=404)
    if error.student_id and error.student_id != user.user_id and not user.can_manage:
        raise AppError(ErrorCode.FORBIDDEN, "只能重做本人的错题", http_status=403)
    error, record = await service.redo_error(session, error, user.user_id, req.answer)
    return ok(
        {
            "error": service.error_book_payload(error),
            "redo": {
                "id": record.id,
                "answer": record.answer,
                "correct": bool(record.correct),
                "created_at": record.created_at.isoformat() if record.created_at else "",
            },
        }
    )
