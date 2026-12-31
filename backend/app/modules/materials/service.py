"""资料域服务：上传解析、AI 整理分析、检索。

规则：
- 原件只增不改，解析与整理都是派生数据；
- AI 结论必须经 JSON Schema 校验后才入库，并保留原文定位（evidence）；
- evidence 入库前逐字校验：无法在原文定位的结论直接剔除，不留无据结论；
- Provider 不可用时抛 90001，由接口层决定是否降级（当前不静默降级）。
"""

from __future__ import annotations

import hashlib
import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import REPO_ROOT, get_config
from app.core.errors import AppError, ErrorCode
from app.modules.ai.moderation import screen_input
from app.modules.ai.prompts import get_prompt
from app.modules.ai.service import ai_call, make_orchestrator
from app.modules.materials.models import (
    Material,
    MaterialAnalysis,
    MaterialBlock,
    MaterialShare,
)
from app.modules.materials.schemas import (
    SUMMARY_SCHEMA,
    SummaryModel,
)
from edagent.tools.chunker import TOOL_VERSION as CHUNKER_VERSION
from edagent.tools.chunker import split_blocks
from edagent.tools.citation import TOOL_VERSION as CITATION_VERSION
from edagent.tools.citation import locate
from edagent.tools.citation import verify as verify_citations
from edagent.tools.retriever import TOOL_VERSION as RETRIEVER_VERSION
from edagent.tools.retriever import search_blocks

TEXT_SUFFIXES = {".txt", ".md", ".markdown", ".csv"}
PDF_SUFFIXES = {".pdf"}
SUPPORTED_SUFFIXES = TEXT_SUFFIXES | PDF_SUFFIXES

MAX_ANALYSIS_CHARS = 6000
DEFAULT_SCORE = 3.0  # 切题时原文没有分值时的兜底分值

EVIDENCE_FIELDS = ("knowledge_points", "difficult_points")

# 模型在回答里用「」引用的原文片段
_QUOTE_RE = re.compile(r"「([^」]{2,})」")


def _apply_citations(parsed: SummaryModel, blocks: list[MaterialBlock]) -> dict:
    """逐字校验 evidence：无法在原文定位的要点直接剔除，并给出校验摘要。

    资料不臆造是红线——宁可少一条结论，也不留一条没有原文依据的结论。
    """

    payload = parsed.model_dump()
    dropped: list[dict] = []
    verified_count = 0

    for field in EVIDENCE_FIELDS:
        kept: list[dict] = []
        for point in payload.get(field, []):
            citations, unverified = verify_citations(point.get("evidence") or [], blocks)
            if not citations:
                dropped.append(
                    {
                        "field": field,
                        "name": point.get("name") or point.get("point") or "",
                        "reason": "evidence_not_in_source",
                        "quotes": unverified,
                    }
                )
                continue
            verified_count += len(citations)
            point["evidence"] = [c.quote for c in citations]
            point["citations"] = [c.as_dict() for c in citations]
            if unverified:
                point["unverified_evidence"] = unverified
            kept.append(point)
        payload[field] = kept

    payload["citation_check"] = {
        "verified": verified_count,
        "dropped": len(dropped),
        "dropped_points": dropped,
        "tool_version": CITATION_VERSION,
    }
    return payload


def _upload_dir() -> Path:
    """上传目录：相对路径以仓库根为基准（绝对路径直接使用）。"""

    cfg = get_config()
    path = Path(cfg.storage.upload_dir)
    if not path.is_absolute():
        path = (REPO_ROOT / path).resolve()
    path.mkdir(parents=True, exist_ok=True)
    return path


def _read_text(content: bytes, suffix: str) -> str:
    if suffix in TEXT_SUFFIXES:
        for encoding in ("utf-8", "utf-8-sig", "gbk"):
            try:
                return content.decode(encoding)
            except UnicodeDecodeError:
                continue
        raise AppError(ErrorCode.PARSE_FAILED, "文本编码无法识别（仅支持 UTF-8 / GBK）")
    if suffix in PDF_SUFFIXES:
        try:
            from pypdf import PdfReader
            import io

            reader = PdfReader(io.BytesIO(content))
            pages: list[str] = []
            for page in reader.pages:
                try:
                    # layout 模式保留版面空白（多栏、缩进），版面还原的近似做法
                    text = page.extract_text(extraction_mode="layout") or ""
                except Exception:  # noqa: BLE001
                    text = page.extract_text() or ""
                pages.append(text)
            # 页之间用 \f 分隔：分块时块不会跨页，并带上真实页码
            return "\f".join(pages)
        except AppError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise AppError(ErrorCode.PARSE_FAILED, f"PDF 解析失败：{exc}") from exc
    raise AppError(
        ErrorCode.UNSUPPORTED_FORMAT,
        f"暂不支持的文件格式：{suffix}（当前支持 {', '.join(sorted(SUPPORTED_SUFFIXES))}）",
    )


async def create_material(
    session: AsyncSession,
    file: UploadFile,
    *,
    title: str,
    subject: str,
    visibility: str,
    created_by: str = "dev",
) -> Material:
    suffix = Path(file.filename or "upload.txt").suffix.lower()
    if suffix not in SUPPORTED_SUFFIXES:
        raise AppError(
            ErrorCode.UNSUPPORTED_FORMAT,
            f"暂不支持的文件格式：{suffix or '未知'}（当前支持 {', '.join(sorted(SUPPORTED_SUFFIXES))}）",
        )

    content = await file.read()
    max_bytes = get_config().storage.max_file_mb * 1024 * 1024
    if len(content) > max_bytes:
        raise AppError(ErrorCode.FILE_TOO_LARGE, f"文件超过 {get_config().storage.max_file_mb}MB 上限")

    material_id = uuid.uuid4().hex
    text = _read_text(content, suffix)

    # 输入闸门：命中安全策略直接拒绝，原件不落盘
    await screen_input(
        session,
        text=text,
        target_type="material",
        target_id=material_id,
        task="materials.upload",
    )

    stored = _upload_dir() / f"{material_id}{suffix}"
    stored.write_bytes(content)
    blocks = split_blocks(text)

    material = Material(
        id=material_id,
        title=title,
        subject=subject,
        filename=file.filename or stored.name,
        stored_path=str(stored),
        sha256=hashlib.sha256(content).hexdigest(),
        size=len(content),
        visibility=visibility,
        status="parsed",
        created_by=created_by,
    )
    session.add(material)
    for block in blocks:
        session.add(
            MaterialBlock(
                material_id=material_id,
                idx=block.index,
                page=block.page,
                text=block.text,
                char_start=block.char_start,
                char_end=block.char_end,
            )
        )
    await session.commit()
    await session.refresh(material)
    return material


async def list_materials(
    session: AsyncSession,
    *,
    subject: str | None = None,
    limit: int = 50,
    include_deleted: bool = False,
) -> list[Material]:
    stmt = select(Material).order_by(Material.created_at.desc()).limit(limit)
    if subject:
        stmt = stmt.where(Material.subject == subject)
    if not include_deleted:
        # 软删除的默认不出现
        stmt = stmt.where(Material.deleted_at.is_(None))
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def get_material(session: AsyncSession, material_id: str) -> Material:
    material = await session.get(Material, material_id)
    if material is None:
        raise AppError(ErrorCode.NOT_FOUND, f"资料不存在：{material_id}", http_status=404)
    return material


async def get_blocks(session: AsyncSession, material_id: str) -> list[MaterialBlock]:
    stmt = (
        select(MaterialBlock)
        .where(MaterialBlock.material_id == material_id)
        .order_by(MaterialBlock.idx)
    )
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def analyze_material(
    session: AsyncSession, material_id: str, *, provider_name: str | None = None
) -> MaterialAnalysis:
    """AI 整理：摘要 + 知识点 + 疑难点。

    走编排层：结构化校验 → 失败自动修复重试 → 调用留痕。
    本场景**不降级**——资料整理的结论必须来自模型，模型不可用时直接报 90001，
    不允许用空结果冒充整理成功。
    入库前再做引用逐字校验：找不到原文依据的要点剔除（见 `_apply_citations`）。
    """

    material = await get_material(session, material_id)
    blocks = await get_blocks(session, material_id)
    if not blocks:
        raise AppError(ErrorCode.PARSE_FAILED, "该资料没有可分析的文本块")

    excerpt = "\n\n".join(b.text for b in blocks)[:MAX_ANALYSIS_CHARS]

    template = await get_prompt(session, "materials.summary")
    orchestrator = make_orchestrator(session, user_id=material.created_by)
    async with ai_call(
        session,
        task="materials.analyze",
        target_type="material_analysis",
        target_id=material_id,
        user_id=material.created_by,
    ):
        result = await orchestrator.run_structured(
            task="materials.analyze",
            messages=[
                {"role": "system", "content": template.system},
                {
                    "role": "user",
                    "content": template.render_user(
                        title=material.title, subject=material.subject, excerpt=excerpt
                    ),
                },
            ],
            schema=SummaryModel,
            json_schema=SUMMARY_SCHEMA,
            prompt_version=template.version,
            tool_version=template.tool_version,
            provider_name=provider_name,
            max_attempts=2,
            fallback=None,
        )

    parsed: SummaryModel = result.data
    payload = _apply_citations(parsed, blocks)
    analysis = MaterialAnalysis(
        id=uuid.uuid4().hex,
        material_id=material_id,
        type="summarize",
        provider=result.provider,
        model=result.model,
        prompt_version=template.version,
        tool_version=template.tool_version,
        status="done",
        result=json.dumps(payload, ensure_ascii=False),
    )
    session.add(analysis)
    await session.commit()
    await session.refresh(analysis)
    return analysis


async def list_analyses(session: AsyncSession, material_id: str) -> list[MaterialAnalysis]:
    stmt = (
        select(MaterialAnalysis)
        .where(MaterialAnalysis.material_id == material_id)
        .order_by(MaterialAnalysis.created_at.desc())
    )
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def search_materials(
    session: AsyncSession, *, query: str, subject: str | None = None, top_k: int = 5
) -> list[dict]:
    materials = await list_materials(session, subject=subject, limit=200)
    hits: list[dict] = []
    for material in materials:
        blocks = await get_blocks(session, material.id)
        if not blocks:
            continue
        for hit in search_blocks(query, blocks, top_k=top_k):
            hits.append(
                {
                    "material_id": material.id,
                    "material_title": material.title,
                    "block_index": hit.block_index,
                    "text": hit.text,
                    "score": hit.score,
                    "char_start": hit.char_start,
                    "char_end": hit.char_end,
                    "tool_version": RETRIEVER_VERSION,
                }
            )
    hits.sort(key=lambda h: h["score"], reverse=True)
    return hits[:top_k]


def analysis_payload(analysis: MaterialAnalysis) -> dict:
    return {
        "id": analysis.id,
        "material_id": analysis.material_id,
        "type": analysis.type,
        "provider": analysis.provider,
        "model": analysis.model,
        "prompt_version": analysis.prompt_version,
        "tool_version": analysis.tool_version,
        "status": analysis.status,
        "result": json.loads(analysis.result) if analysis.result else {},
        "created_at": analysis.created_at.isoformat() if analysis.created_at else "",
    }


# ---------- 共享与软删除 ----------

def _check_owner(material: Material, user) -> None:
    """只有上传者或教师能改动这份资料的共享/删除状态。"""

    if material.created_by != user.user_id and not user.can_manage:
        raise AppError(
            ErrorCode.FORBIDDEN,
            "只有资料上传者或教师可以操作这份资料",
            http_status=403,
        )


async def share_material(
    session: AsyncSession, material_id: str, *, scope: str, target_id: str, user
) -> dict[str, Any]:
    """共享资料。

    未成年人保护：**范围只有私有 / 班级 / 学科**，不提供"公开到互联网"的选项；
    共享记录只增不改，便于追溯"这份资料被谁共享给了谁"。
    """

    material = await get_material(session, material_id)
    if material.deleted_at is not None:
        raise AppError(ErrorCode.NOT_FOUND, "资料已删除", http_status=404)
    _check_owner(material, user)

    if scope == "class" and not target_id:
        raise AppError(ErrorCode.PARAM_MISSING, "共享到班级需要提供班级 id")
    if scope == "subject" and not target_id:
        raise AppError(ErrorCode.PARAM_MISSING, "共享到学科需要提供学科名")

    material.visibility = scope
    share = MaterialShare(
        id=uuid.uuid4().hex,
        material_id=material.id,
        scope=scope,
        target_id=target_id,
        shared_by=user.user_id,
    )
    session.add(share)
    await session.commit()
    await session.refresh(material)

    return {
        "material_id": material.id,
        "visibility": material.visibility,
        "scope": scope,
        "target_id": target_id,
        "shared_by": user.user_id,
        "share_id": share.id,
        "created_at": share.created_at.isoformat() if share.created_at else "",
    }


async def list_shares(session: AsyncSession, material_id: str) -> list[dict[str, Any]]:
    stmt = (
        select(MaterialShare)
        .where(MaterialShare.material_id == material_id)
        .order_by(MaterialShare.created_at.desc())
    )
    result = await session.execute(stmt)
    return [
        {
            "id": row.id,
            "scope": row.scope,
            "target_id": row.target_id,
            "shared_by": row.shared_by,
            "created_at": row.created_at.isoformat() if row.created_at else "",
        }
        for row in result.scalars().all()
    ]


async def soft_delete_material(session: AsyncSession, material_id: str, *, user) -> dict[str, Any]:
    """软删除：原件与解析结果都保留（只增不改），只是从列表里隐藏。"""

    material = await get_material(session, material_id)
    _check_owner(material, user)
    if material.deleted_at is None:
        material.deleted_at = datetime.now(timezone.utc)
        material.deleted_by = user.user_id
        material.visibility = "deleted"
        await session.commit()
        await session.refresh(material)
    return {
        "id": material.id,
        "deleted": True,
        "deleted_at": material.deleted_at.isoformat() if material.deleted_at else "",
        "deleted_by": material.deleted_by,
        "visibility": material.visibility,
    }


async def restore_material(session: AsyncSession, material_id: str, *, user) -> dict[str, Any]:
    """恢复软删除的资料（原件一直在，不需要重建）。"""

    material = await get_material(session, material_id)
    _check_owner(material, user)
    if material.deleted_at is not None:
        material.deleted_at = None
        material.deleted_by = ""
        material.visibility = "private"
        await session.commit()
        await session.refresh(material)
    return {
        "id": material.id,
        "deleted": False,
        "visibility": material.visibility,
    }


# ---------- 切题 ----------

async def split_material_questions(
    session: AsyncSession,
    material_id: str,
    *,
    import_to_bank: bool = False,
    created_by: str = "dev",
) -> dict[str, Any]:
    """从资料里切出题目；`import_to_bank=True` 时入库为**待补答案的草稿**。

    切出来的题原文里没有答案，所以：
    - 入库允许缺答案（`allow_missing_answer`），状态仍是 `draft`；
    - 审题通过前必须补齐答案，否则审题会被拒（见 `exam.service.review_question`）。
    """

    from app.modules.exam.schemas import QuestionCreate
    from app.modules.exam.service import create_question
    from edagent.tools.question_splitter import TOOL_VERSION as SPLITTER_VERSION
    from edagent.tools.question_splitter import split_questions

    material = await get_material(session, material_id)
    blocks = await get_blocks(session, material_id)
    if not blocks:
        raise AppError(ErrorCode.PARSE_FAILED, "该资料没有可切分的文本")

    text = "\n\n".join(b.text for b in blocks)
    questions = split_questions(text)

    imported: list[str] = []
    if import_to_bank:
        for item in questions:
            question = await create_question(
                session,
                QuestionCreate(
                    subject=material.subject,
                    knowledge_point="",
                    question_type=item.question_type,
                    stem=item.stem,
                    options=[
                        {"key": o.key, "text": o.text} for o in item.options
                    ],
                    answer="",
                    analysis="",
                    full_score=item.score or DEFAULT_SCORE,
                    difficulty="基础",
                    created_by=created_by,
                ),
                source="import",
                tool_version=SPLITTER_VERSION,
                allow_missing_answer=True,
            )
            imported.append(question.id)

    return {
        "material_id": material_id,
        "count": len(questions),
        "questions": [q.as_dict() for q in questions],
        "imported": imported,
        "default_score": DEFAULT_SCORE,
        "note": "原文里没有答案，入库为待审草稿；补齐答案并审题通过后才能进卷",
    }


# ---------- 基于资料问答（流式） ----------

async def prepare_chat(
    session: AsyncSession, material_id: str, *, question: str, top_k: int
) -> tuple[Material, list, list[MaterialBlock]]:
    """检索与提问相关的片段；命中为空时上层直接给出兜底回答，不调模型。"""

    material = await get_material(session, material_id)
    blocks = await get_blocks(session, material_id)
    hits = search_blocks(question, blocks, top_k=top_k)
    return material, hits, blocks


def build_chat_messages(hits: list, question: str, template) -> list[dict[str, str]]:
    """把命中片段拼成带序号的上下文，让模型能标注 [n] 引用。"""

    context = "\n\n".join(f"[{i}] {h.text}" for i, h in enumerate(hits, start=1))
    return [
        {"role": "system", "content": template.system},
        {"role": "user", "content": template.render_user(context=context, question=question)},
    ]


def chat_sources(material: Material, hits: list) -> list[dict]:
    """检索命中片段（带原文定位），作为回答的确定性引用。"""

    return [
        {
            "material_id": material.id,
            "material_title": material.title,
            "block_index": h.block_index,
            "char_start": h.char_start,
            "char_end": h.char_end,
            "score": h.score,
            "text": h.text,
            "tool_version": RETRIEVER_VERSION,
        }
        for h in hits
    ]


def verify_answer_citations(answer: str, blocks: list[MaterialBlock]) -> tuple[list[dict], list[str]]:
    """模型引用「」里的原文逐字校验：定位不到的引用不给出处，只报数量。"""

    citations: list[dict] = []
    unverified: list[str] = []
    for quote in _QUOTE_RE.findall(answer or ""):
        found = locate(quote, blocks)
        if found is None:
            unverified.append(quote)
        else:
            citations.append(found.as_dict())
    return citations, unverified
