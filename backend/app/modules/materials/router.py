"""资料域路由。"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import CurrentUser, current_user
from app.core.db import get_session, get_session_factory
from app.core.errors import AppError, ok
from app.modules.materials import service
from app.modules.materials.schemas import (
    AnalysisOut,
    AnalyzeRequest,
    BlockOut,
    ChatRequest,
    MaterialOut,
    SearchHitOut,
    SearchRequest,
    ShareRequest,
    SplitRequest,
)

router = APIRouter(prefix="/materials", tags=["资料"])


def sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@router.post("/upload")
async def upload(
    file: UploadFile = File(...),
    title: str = Form(...),
    subject: str = Form("通用"),
    visibility: str = Form("private"),
    session: AsyncSession = Depends(get_session),
    user: CurrentUser = Depends(current_user),
):
    """上传资料原件并解析为可引用的文本块。"""

    material = await service.create_material(
        session,
        file,
        title=title,
        subject=subject,
        visibility=visibility,
        created_by=user.user_id,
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
    include_deleted: bool = False,
    session: AsyncSession = Depends(get_session),
):
    """资料列表（软删除的默认不出现）。"""

    materials = await service.list_materials(
        session, subject=subject, limit=limit, include_deleted=include_deleted
    )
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


@router.post("/{material_id}/split-questions")
async def split_questions(
    material_id: str,
    req: SplitRequest,
    session: AsyncSession = Depends(get_session),
    user: CurrentUser = Depends(current_user),
):
    """从资料里切出题目（可选直接入库为待审草稿）。"""

    result = await service.split_material_questions(
        session,
        material_id,
        import_to_bank=req.import_to_bank,
        created_by=user.user_id,
    )
    return ok(result)


@router.post("/{material_id}/share")
async def share(
    material_id: str,
    req: ShareRequest,
    session: AsyncSession = Depends(get_session),
    user: CurrentUser = Depends(current_user),
):
    """共享资料（范围仅限私有/班级/学科，不提供公开选项）。"""

    result = await service.share_material(
        session, material_id, scope=req.scope, target_id=req.target_id, user=user
    )
    return ok(result)


@router.get("/{material_id}/shares")
async def shares(material_id: str, session: AsyncSession = Depends(get_session)):
    """共享历史（谁、何时、共享给谁）。"""

    return ok(await service.list_shares(session, material_id))


@router.delete("/{material_id}")
async def delete_material(
    material_id: str,
    session: AsyncSession = Depends(get_session),
    user: CurrentUser = Depends(current_user),
):
    """软删除资料（原件与解析结果保留，可恢复）。"""

    return ok(await service.soft_delete_material(session, material_id, user=user))


@router.post("/{material_id}/restore")
async def restore_material(
    material_id: str,
    session: AsyncSession = Depends(get_session),
    user: CurrentUser = Depends(current_user),
):
    """恢复被软删除的资料。"""

    return ok(await service.restore_material(session, material_id, user=user))


@router.post("/{material_id}/chat")
async def chat(
    material_id: str,
    req: ChatRequest,
    session: AsyncSession = Depends(get_session),
):
    """基于资料问答：SSE 流式回答 + 引用片段。

    引用分两层：
    1. `sources`：检索命中的原文片段（带 `char_start`/`char_end`），确定性、可回溯；
    2. `citations`：模型在回答里用「」引用的原文，经逐字校验通过才给定位；
       校验不通过的引用不给出处，只在 `unverified_quotes` 里报数量。
    """

    # 输入闸门与存在性检查放在流式开始前，失败直接走统一响应体
    await service.screen_input(
        session,
        text=req.question,
        target_type="material_chat",
        target_id=material_id,
        task="materials.chat",
    )
    await service.get_material(session, material_id)

    async def event_stream() -> AsyncIterator[str]:
        async with get_session_factory()() as s:
            material, hits, blocks = await service.prepare_chat(
                s, material_id, question=req.question, top_k=req.top_k
            )
            sources = service.chat_sources(material, hits)

            if not hits:
                answer = "资料里没有找到与问题相关的内容，换个说法或补充资料再问。"
                yield sse("delta", {"text": answer})
                yield sse("done", {"ok": True, "answer": answer, "sources": [], "citations": []})
                return

            yield sse("progress", {"stage": "retrieve", "percent": 40, "hits": len(hits)})
            template = await service.get_prompt(s, "materials.chat")
            orchestrator = service.make_orchestrator(s)
            parts: list[str] = []
            try:
                async with service.ai_call(
                    s, task="materials.chat", target_type="material_chat", target_id=material_id
                ):
                    async for piece in orchestrator.stream_text(
                        task="materials.chat",
                        messages=service.build_chat_messages(hits, req.question, template),
                        prompt_version=template.version,
                        provider_name=req.provider,
                    ):
                        parts.append(piece)
                        yield sse("delta", {"text": piece})
                answer = "".join(parts)
                citations, unverified = service.verify_answer_citations(answer, blocks)
                yield sse(
                    "done",
                    {
                        "ok": True,
                        "answer": answer,
                        "sources": sources,
                        "citations": citations,
                        "unverified_quotes": unverified,
                    },
                )
            except AppError as exc:
                yield sse("error", {"code": exc.code, "message": exc.message})
            except Exception as exc:  # noqa: BLE001
                yield sse("error", {"code": 90001, "message": str(exc)})

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
