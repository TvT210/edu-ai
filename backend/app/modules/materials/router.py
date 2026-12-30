"""资料域路由。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.core.errors import ok
from app.modules.materials import service
from app.modules.materials.schemas import (
    AnalysisOut,
    AnalyzeRequest,
    BlockOut,
    MaterialOut,
    SearchHitOut,
    SearchRequest,
)

router = APIRouter(prefix="/materials", tags=["资料"])


@router.post("/upload")
async def upload(
    file: UploadFile = File(...),
    title: str = Form(...),
    subject: str = Form("通用"),
    visibility: str = Form("private"),
    session: AsyncSession = Depends(get_session),
):
    """上传资料原件并解析为可引用的文本块。"""

    material = await service.create_material(
        session, file, title=title, subject=subject, visibility=visibility
    )
    return ok(
        {
            "id": material.id,
            "title": material.title,
            "subject": material.subject,
            "filename": material.filename,
            "size": material.size,
            "sha256": material.sha256,
            "visibility": material.visibility,
            "status": material.status,
            "created_at": material.created_at.isoformat() if material.created_at else "",
        }
    )


@router.get("")
async def list_all(
    subject: str | None = None,
    limit: int = 50,
    session: AsyncSession = Depends(get_session),
):
    """资料列表。"""

    materials = await service.list_materials(session, subject=subject, limit=limit)
    items = [
        MaterialOut(
            id=m.id,
            title=m.title,
            subject=m.subject,
            filename=m.filename,
            size=m.size,
            sha256=m.sha256,
            visibility=m.visibility,
            status=m.status,
            created_at=m.created_at.isoformat() if m.created_at else "",
        )
        for m in materials
    ]
    return ok(items)


@router.get("/search")
async def search(
    q: str = Query(..., min_length=1, max_length=500, description="检索词"),
    subject: str | None = Query(None),
    top_k: int = Query(5, ge=1, le=20),
    session: AsyncSession = Depends(get_session),
):
    """跨资料检索（GET，查询参数），返回带出处定位的片段。"""

    hits = await service.search_materials(session, query=q, subject=subject, top_k=top_k)
    return ok([SearchHitOut(**h) for h in hits])


@router.post("/search")
async def search_post(req: SearchRequest, session: AsyncSession = Depends(get_session)):
    """跨资料检索（POST，JSON 体），与 GET 等价。"""

    hits = await service.search_materials(
        session, query=req.q, subject=req.subject, top_k=req.top_k
    )
    return ok([SearchHitOut(**h) for h in hits])


@router.get("/{material_id}")
async def detail(material_id: str, session: AsyncSession = Depends(get_session)):
    """资料详情。"""

    material = await service.get_material(session, material_id)
    return ok(
        {
            "id": material.id,
            "title": material.title,
            "subject": material.subject,
            "filename": material.filename,
            "size": material.size,
            "sha256": material.sha256,
            "visibility": material.visibility,
            "status": material.status,
            "created_at": material.created_at.isoformat() if material.created_at else "",
        }
    )


@router.get("/{material_id}/blocks")
async def blocks(material_id: str, session: AsyncSession = Depends(get_session)):
    """解析出的文本块（引用定位的最小单位）。"""

    rows = await service.get_blocks(session, material_id)
    return ok(
        [
            BlockOut(
                idx=r.idx, page=r.page, text=r.text, char_start=r.char_start, char_end=r.char_end
            )
            for r in rows
        ]
    )


@router.post("/{material_id}/analyze")
async def analyze(
    material_id: str, req: AnalyzeRequest, session: AsyncSession = Depends(get_session)
):
    """AI 整理：摘要 + 知识点 + 疑难点（结构化校验后入库）。"""

    analysis = await service.analyze_material(session, material_id, provider_name=req.provider)
    return ok(service.analysis_payload(analysis))


@router.get("/{material_id}/analyses")
async def analyses(material_id: str, session: AsyncSession = Depends(get_session)):
    """历史整理结果（含模型与 Prompt 版本）。"""

    rows = await service.list_analyses(session, material_id)
    return ok([service.analysis_payload(a) for a in rows])
