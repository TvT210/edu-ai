"""组卷与题库域路由。"""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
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


@questions_router.post("/extract-pdf")
async def extract_pdf(
    file: UploadFile = File(...),
    subject: str = Form("物理"),
    use_ai: bool = Form(True),
    session: AsyncSession = Depends(get_session),
):
    """PDF 题目提取与标准化（预览，不落库）：规则切题 + AI 结构化整理 + 质量审计。"""

    from app.modules.exam.ai_import import prepare_pdf_items

    pdf_bytes = await file.read()
    if not pdf_bytes.startswith(b"%PDF"):
        from app.core.errors import AppError

        raise AppError(ErrorCode.PARSE_FAILED, "仅支持 PDF 文件导入")
    return ok(
        await prepare_pdf_items(session, pdf_bytes, subject=subject, use_ai=use_ai)
    )


@questions_router.post("/import-pdf")
async def import_pdf(
    file: UploadFile = File(...),
    subject: str = Form("物理"),
    material_id: str = Form(""),
    created_by: str = Form("dev"),
    use_ai: bool = Form(False),
    session: AsyncSession = Depends(get_session),
):
    """一次导入 PDF 试卷：切题 → AI 标准化（可选）→ 复校 → 去重 → 原图无损抽取与题号绑定。

    `use_ai=true` 时走 AI 提取与标准化（题干/选项/答案/解析/知识点），模型不可用或单题不合格
    自动回退规则结果；默认 `false` 保持纯规则导入。
    """

    from app.modules.exam.importer import import_pdf_questions, import_pdf_questions_ai

    pdf_bytes = await file.read()
    if use_ai:
        result = await import_pdf_questions_ai(
            session,
            pdf_bytes,
            subject=subject,
            material_id=material_id,
            created_by=created_by,
            user_id=created_by,
        )
    else:
        result = await import_pdf_questions(
            session,
            pdf_bytes,
            subject=subject,
            material_id=material_id,
            created_by=created_by,
        )
    return ok(result)


@questions_router.post("/import-docx")
async def import_docx(
    file: UploadFile = File(...),
    subject: str = Form("物理"),
    material_id: str = Form(""),
    created_by: str = Form("dev"),
    session: AsyncSession = Depends(get_session),
):
    """一次导入 DOCX 试卷：切题 → 标准化 → 去重 → 内嵌原图无损抽取与题号绑定。"""

    from app.modules.exam.importer import import_docx_questions

    docx_bytes = await file.read()
    result = await import_docx_questions(
        session,
        docx_bytes,
        subject=subject,
        material_id=material_id,
        created_by=created_by,
    )
    return ok(result)


@questions_router.get("/matrix")
async def matrix(session: AsyncSession = Depends(get_session)):
    """题库矩阵统计（学科/题型/难度/知识点/配图数），组卷直查、零模型调用。"""

    return ok(await service.question_matrix(session))


@questions_router.get("/audit")
async def audit_bank(
    subject: str | None = None,
    limit: int = Query(500, ge=1, le=2000),
    session: AsyncSession = Depends(get_session),
):
    """题库错误校验巡检：漏公式 / 漏选项 / 漏图 / 题图绑定问题汇总。"""

    from app.modules.exam import audit as audit_service

    return ok(await audit_service.audit_bank(session, subject=subject, limit=limit))


@questions_router.get("/{question_id}")
async def question_detail(question_id: str, session: AsyncSession = Depends(get_session)):
    """题目详情（含解析、知识点、难度、审题状态）。"""

    question = await service.get_question(session, question_id)
    return ok(service.question_payload(question))


@questions_router.get("/{question_id}/selfcheck")
async def selfcheck(question_id: str, session: AsyncSession = Depends(get_session)):
    """题目自检：答案自洽 / 查重 / 难度 / 分值（确定性，不调模型）。"""

    return ok(await service.selfcheck_question(session, question_id))


@questions_router.post("/{question_id}/explain")
async def explain(
    question_id: str,
    with_figure: bool = Query(True, description="是否同时生成配图"),
    session: AsyncSession = Depends(get_session),
):
    """题目解析：结构化讲解（答案/思路/步骤/易错点）+ 自动配图（文字转图）。

    配图走 figure-spec@2.0 的 diagram 规格，经确定性校验后才返回；校验不过则去掉图并说明原因。
    """

    from app.modules.exam import explain as explain_service

    question = await service.get_question(session, question_id)
    return ok(await explain_service.explain_question(session, question, with_figure=with_figure))


@questions_router.post("/{question_id}/review")
async def review(question_id: str, req: ReviewRequest, session: AsyncSession = Depends(get_session)):
    """教师审题：通过后可组卷，退回则不可用；每次审题留痕。"""

    question, record = await service.review_question(session, question_id, req)
    return ok({"question": service.question_payload(question), "review": record})


@questions_router.get("/{question_id}/images")
async def list_question_images(question_id: str, session: AsyncSession = Depends(get_session)):
    """题目原图资产列表（原字节、原像素尺寸，含下载地址）。"""

    return ok(await service.question_images(session, question_id))


question_image_router = APIRouter(prefix="/question-images", tags=["题库图片"])


@question_image_router.get("/{image_id}/raw")
async def download_question_image(image_id: str, session: AsyncSession = Depends(get_session)):
    """下载题库原图（按原始格式与原始字节返回，不做缩放或重编码）。"""

    path, filename = await service.question_image_file(session, image_id)
    return FileResponse(
        path,
        media_type=_image_media_type(path.suffix),
        headers={"Content-Disposition": f'inline; filename="{filename}"'},
    )


def _image_media_type(ext: str) -> str:
    mapping = {
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".gif": "image/gif",
        ".webp": "image/webp",
        ".bmp": "image/bmp",
        ".tiff": "image/tiff",
    }
    return mapping.get(ext.lower(), "application/octet-stream")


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
