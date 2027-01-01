"""图片批改路由（契约 §3.1）。

- `POST /grading/images`：上传作业照片 → 立刻返回任务 id，后台批改；
- `GET /grading/images/{id}`：查结果（只本人可见，老师可见）；
- `GET /grading/images`：本人的历史列表。
"""

from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, Query, Request, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import current_user
from app.core.db import get_session
from app.core.errors import ok
from app.modules.grading import images

image_router = APIRouter(prefix="/grading", tags=["图片批改"])


@image_router.post("/images")
async def upload_image(
    request: Request,
    background_tasks: BackgroundTasks,
    image: UploadFile = File(...),
    subject: str = Form(default="数学"),
    grade: str = Form(default=""),
    session: AsyncSession = Depends(get_session),
):
    """上传作业照片并排队批改（后台跑，接口立刻返回）。"""

    user = current_user(request)
    data = await image.read()
    row = await images.create_image_grading(
        session,
        student_id=user.user_id,
        data=data,
        filename=image.filename or "homework.jpg",
        mime=(image.content_type or "").lower(),
        subject=subject,
        grade=grade,
    )
    # 后台任务要另开 session（请求结束后请求 session 就关了）
    background_tasks.add_task(images.run_image_grading, row.id)
    return ok({"id": row.id, "status": row.status})


@image_router.get("/images/{grading_id}")
async def image_result(
    grading_id: str,
    request: Request,
    session: AsyncSession = Depends(get_session),
):
    """取图片批改结果（只本人或老师可见）。"""

    user = current_user(request)
    row = await images.get_image_grading(
        session, grading_id, user.user_id, is_teacher=user.is_teacher
    )
    return ok(
        {
            "id": row.id,
            "status": row.status,
            "subject": row.subject,
            "grade": row.grade,
            "error": row.error,
            "created_at": row.created_at.isoformat() if row.created_at else "",
            "result": images.result_payload(row) if row.status == "done" else {},
        }
    )


@image_router.get("/images")
async def image_list(
    request: Request,
    limit: int = Query(default=20, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
):
    """本人的图片批改历史。"""

    user = current_user(request)
    rows = await images.list_image_gradings(session, user.user_id, limit=limit)
    return ok(images.list_payload(rows))
