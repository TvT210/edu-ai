"""组卷与题库域路由。"""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, Query
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.core.errors import ErrorCode, error_response, ok
from app.modules.exam import service
from app.modules.exam.schemas import (
    ComposeRequest,
    ExportRequest,
    GenerateRequest,
    QuestionCreate,
    ReviewRequest,
)

questions_router = APIRouter(prefix="/questions", tags=["题库"])
papers_router = APIRouter(prefix="/papers", tags=["组卷"])
exports_router = APIRouter(prefix="/exports", tags=["组卷"])


# ---------- 题库 ----------

@questions_router.get("")
async def list_questions(
    subject: str | None = None,
    status: str | None = Query(None, description="draft | reviewed | rejected"),
    question_type: str | None = None,
    knowledge_point: str | None = None,
    limit: int = Query(100, ge=1, le=500),
    session: AsyncSession = Depends(get_session),
):
    """题库列表（可按学科、状态、题型、知识点筛选）。"""

    rows = await service.list_questions(
        session,
        subject=subject,
        status=status,
        question_type=question_type,
        knowledge_point=knowledge_point,
        limit=limit,
    )
    return ok([service.question_payload(q) for q in rows])


@questions_router.post("")
async def create_question(req: QuestionCreate, session: AsyncSession = Depends(get_session)):
    """录入一道题（入库即待审）。"""

    question = await service.create_question(session, req)
    return ok(service.question_payload(question))


@questions_router.post("/generate")
async def generate(req: GenerateRequest, session: AsyncSession = Depends(get_session)):
    """AI 出题：结构化输出 → 逐题自检 → 入库为待审（不合格的题不入库）。"""

    result = await service.generate_questions(session, req, provider_name=req.provider)
    return ok(result)


@questions_router.get("/{question_id}")
async def question_detail(question_id: str, session: AsyncSession = Depends(get_session)):
    """题目详情（含解析、知识点、难度、审题状态）。"""

    question = await service.get_question(session, question_id)
    return ok(service.question_payload(question))


@questions_router.get("/{question_id}/selfcheck")
async def selfcheck(question_id: str, session: AsyncSession = Depends(get_session)):
    """题目自检：答案自洽 / 查重 / 难度 / 分值（确定性，不调模型）。"""

    return ok(await service.selfcheck_question(session, question_id))


@questions_router.post("/{question_id}/review")
async def review(question_id: str, req: ReviewRequest, session: AsyncSession = Depends(get_session)):
    """教师审题：通过后可组卷，退回则不可用；每次审题留痕。"""

    question, record = await service.review_question(session, question_id, req)
    return ok({"question": service.question_payload(question), "review": record})


# ---------- 组卷 ----------

@papers_router.get("")
async def list_papers(
    subject: str | None = None,
    limit: int = Query(50, ge=1, le=200),
    session: AsyncSession = Depends(get_session),
):
    """试卷草稿列表。"""

    from sqlalchemy import select

    from app.modules.exam.models import Paper

    stmt = select(Paper).order_by(Paper.created_at.desc()).limit(limit)
    if subject:
        stmt = stmt.where(Paper.subject == subject)
    result = await session.execute(stmt)
    rows = list(result.scalars().all())
    return ok(
        [
            {
                "id": p.id,
                "title": p.title,
                "subject": p.subject,
                "status": p.status,
                "total_score": p.total_score,
                "created_at": p.created_at.isoformat() if p.created_at else "",
            }
            for p in rows
        ]
    )


@papers_router.post("/compose")
async def compose(req: ComposeRequest, session: AsyncSession = Depends(get_session)):
    """按配比组卷（只用已审题；配比不足直接报错，不凑数）。"""

    paper = await service.compose_paper(session, req)
    return ok(await service.paper_payload(session, paper))


@papers_router.get("/{paper_id}")
async def paper_detail(paper_id: str, session: AsyncSession = Depends(get_session)):
    """试卷草稿预览（题号、分值、题干摘要）。"""

    paper = await service.get_paper(session, paper_id)
    return ok(await service.paper_payload(session, paper))


@papers_router.post("/{paper_id}/export")
async def export(paper_id: str, req: ExportRequest, session: AsyncSession = Depends(get_session)):
    """导出试卷（docx / md），返回下载地址。"""

    result = await service.export_paper(
        session, paper_id, fmt=req.format, include_answers=req.include_answers
    )
    return ok(result)


# ---------- 导出文件下载 ----------

@exports_router.get("/{filename}")
async def download(filename: str):
    """下载导出的试卷文件（只允许访问导出目录内的文件）。"""

    if Path(filename).name != filename or not filename.endswith((".docx", ".md")):
        return error_response(ErrorCode.PARAM_MISSING, "非法的导出文件名", 400)
    path = service.export_dir() / filename
    if not path.exists():
        return error_response(ErrorCode.NOT_FOUND, f"文件不存在：{filename}", 404)
    return FileResponse(path)
