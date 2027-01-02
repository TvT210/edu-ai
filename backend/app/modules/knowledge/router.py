"""知识矩阵域路由（契约 §6.1）。

6 个接口：
- `GET  /knowledge/points`    知识点列表（含前置关系）
- `GET  /knowledge/graph`     前置关系图（节点带掌握度/样本量/进度）
- `GET  /knowledge/matrix`    个人知识矩阵
- `GET  /knowledge/diagnoses` 归因（为什么做不动）
- `POST /knowledge/plans`     生成预习/复习/习惯计划
- `GET  /knowledge/plans`     已生成的计划列表

隐私红线：**不做排名**——矩阵与归因只面向学生本人与任课教师。
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.core.errors import ok
from app.modules.knowledge import service
from app.modules.knowledge.schemas import PlanCreateRequest

router = APIRouter(prefix="/knowledge", tags=["知识矩阵"])


@router.get("/points")
async def knowledge_points(
    subject: str | None = Query(None),
    stage: str | None = Query(None),
    session: AsyncSession = Depends(get_session),
):
    """知识点列表：id / name / dimension / prereq[] / aliases / importance。"""

    points = await service.list_points(session, subject=subject, stage=stage)
    return ok(points)


@router.get("/graph")
async def knowledge_graph(
    subject: str = Query("数学"),
    student_id: str = Query("dev"),
    session: AsyncSession = Depends(get_session),
):
    """前置关系图：nodes[]（含掌握度、样本量、进度）、edges[]（前置 → 后继）。"""

    return ok(await service.build_graph(session, subject=subject, student_id=student_id))


@router.get("/class-matrix")
async def knowledge_class_matrix(
    class_id: str = Query("class-01"),
    subject: str = Query("数学"),
    top_n: int = Query(5, ge=1, le=20),
    session: AsyncSession = Depends(get_session),
):
    """班级知识矩阵（教师视角）。

    只给班级整体：覆盖率、平均掌握度、薄弱知识点 Top-N、错因分布。
    **不做排名**，也不返回学生个人分数列表。
    """

    return ok(
        await service.build_class_matrix(
            session, class_id=class_id, subject=subject, top_n=top_n
        )
    )


@router.get("/matrix")
async def knowledge_matrix(
    student_id: str = Query("dev"),
    subject: str = Query("数学"),
    dimension: str | None = Query(None),
    session: AsyncSession = Depends(get_session),
):
    """个人知识矩阵：cells[] + summary（覆盖率、薄弱点、优势、平均掌握度）。"""

    matrix = await service.build_matrix(
        session, student_id=student_id, subject=subject, dimension=dimension
    )
    return ok(matrix)


@router.get("/mastery-cache")
async def knowledge_mastery_cache(
    student_id: str = Query("dev"),
    subject: str = Query("数学"),
    ttl_seconds: int = Query(600, ge=60, le=3600),
    session: AsyncSession = Depends(get_session),
):
    """看板直读缓存：新鲜则直读 `knowledge_mastery`，缺失/过期自动回算并刷新。"""

    return ok(
        await service.get_cached_matrix(
            session, student_id=student_id, subject=subject, ttl_seconds=ttl_seconds
        )
    )


@router.get("/diagnoses")
async def knowledge_diagnoses(
    student_id: str = Query("dev"),
    subject: str = Query("数学"),
    session: AsyncSession = Depends(get_session),
):
    """归因：每个失分知识点的候选前置缺口（人话解释 + 置信度）。"""

    return ok(await service.diagnose(session, student_id=student_id, subject=subject))


@router.post("/plans")
async def create_plan(
    req: PlanCreateRequest, session: AsyncSession = Depends(get_session)
):
    """生成学习计划（preview | review | habit），写入后可回读。"""

    kind = req.kind if req.kind in {"preview", "review", "habit"} else "review"
    return ok(
        await service.build_plan(
            session, student_id=req.student_id, subject=req.subject, kind=kind
        )
    )


@router.get("/plans")
async def list_plans(
    student_id: str = Query("dev"),
    kind: str | None = Query(None, description="preview | review | habit"),
    session: AsyncSession = Depends(get_session),
):
    """已生成的学习计划列表。"""

    return ok(await service.list_plans(session, student_id=student_id, kind=kind))
