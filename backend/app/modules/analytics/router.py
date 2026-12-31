"""学情域路由。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.core.errors import ok
from app.modules.analytics import service
from app.modules.analytics.schemas import (
    ClassErrorsOut,
    ClassMasteryOut,
    EventsRequest,
    InterventionRequest,
    MasteryOut,
    ProfileOut,
)

router = APIRouter(prefix="", tags=["学情"])


@router.post("/learning-events")
async def learning_events(req: EventsRequest, session: AsyncSession = Depends(get_session)):
    """批量采集学习事件（作答 / 复习 / 作业提交）。

    带 `idempotency_key` 的事件去重：重复上报同一条会被跳过（`skipped` 计数），
    避免虚高样本量导致掌握度失真。
    """

    result = await service.ingest_events(session, req.events)
    return ok(result)


@router.get("/students/me/mastery")
async def my_mastery(
    subject: str = Query("数学"),
    student_id: str = Query("dev"),
    session: AsyncSession = Depends(get_session),
):
    """个人知识点掌握度（样本不足返回 60001）。"""

    return ok(await service.student_mastery(session, student_id=student_id, subject=subject))


@router.get("/students/me/profile")
async def my_profile(
    subject: str = Query("数学"),
    student_id: str = Query("dev"),
    session: AsyncSession = Depends(get_session),
):
    """个人画像：优势 / 薄弱 / 建议（只给自己看，不做排名）。"""

    return ok(await service.student_profile(session, student_id=student_id, subject=subject))


@router.get("/classes/{class_id}/mastery")
async def class_mastery(
    class_id: str,
    subject: str = Query("数学"),
    top_n: int = Query(5, ge=1, le=20),
    session: AsyncSession = Depends(get_session),
):
    """班级掌握度与薄弱知识点 Top-N。"""

    return ok(await service.class_mastery(session, class_id=class_id, subject=subject, top_n=top_n))


@router.get("/classes/{class_id}/errors")
async def class_errors(
    class_id: str,
    subject: str = Query("数学"),
    session: AsyncSession = Depends(get_session),
):
    """班级错因分布。"""

    return ok(await service.class_errors(session, class_id=class_id, subject=subject))


@router.post("/classes/{class_id}/interventions")
async def create_intervention(
    class_id: str, req: InterventionRequest, session: AsyncSession = Depends(get_session)
):
    """教师确认后下发干预建议（写入即确认，留痕）。"""

    payload = req.model_dump()
    return ok(await service.create_intervention(session, class_id, payload))


@router.get("/classes/{class_id}/interventions")
async def list_interventions(
    class_id: str,
    status: str | None = Query(None, description="proposed | confirmed"),
    session: AsyncSession = Depends(get_session),
):
    """干预建议列表。"""

    rows = await service.list_interventions(session, class_id=class_id, status=status)
    return ok(rows)
