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
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import REPO_ROOT, get_config
from app.core.errors import AppError, ErrorCode
from app.modules.ai.moderation import screen_input
from app.modules.ai.service import ai_call, make_orchestrator
from app.modules.materials.models import Material, MaterialAnalysis, MaterialBlock
from app.modules.materials.schemas import (
    CHAT_PROMPT_VERSION,
    CHAT_SYSTEM_PROMPT,
    PROMPT_VERSION,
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
            return "\n\n".join((page.extract_text() or "") for page in reader.pages)
        except AppError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise AppError(ErrorCode.PARSE_FAILED, f"PDF 解析失败：{exc}") from exc
    raise AppError(
        ErrorCode.UNSUPPORTED_FORMAT,
        f"暂不支持的文件格式：{suffix}（当前支持 {', '.join(sorted(SUPPORTED_SUFFIXES))}）",
    )


async def create_material(
    session: AsyncSession, file: UploadFile, *, title: str, subject: str, visibility: str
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
    )
    session.add(material)
    for block in blocks:
        session.add(
            MaterialBlock(
                material_id=material_id,
                idx=block.index,
                page=1,
                text=block.text,
                char_start=block.char_start,
                char_end=block.char_end,
            )
        )
    await session.commit()
    await session.refresh(material)
    return material


async def list_materials(
    session: AsyncSession, *, subject: str | None = None, limit: int = 50
) -> list[Material]:
    stmt = select(Material).order_by(Material.created_at.desc()).limit(limit)
    if subject:
        stmt = stmt.where(Material.subject == subject)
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

    orchestrator = make_orchestrator(session)
    async with ai_call(
        session,
        task="materials.analyze",
        target_type="material_analysis",
        target_id=material_id,
    ):
        result = await orchestrator.run_structured(
            task="materials.analyze",
            messages=[
                {
                    "role": "system",
                    "content": "你是中学学习资料分析助手，只依据原文作答，输出严格遵循给定 JSON 结构。",
                },
                {
                    "role": "user",
                    "content": f"资料标题：{material.title}\n学科：{material.subject}\n\n原文开始\n{excerpt}\n原文结束",
                },
            ],
            schema=SummaryModel,
            json_schema=SUMMARY_SCHEMA,
            prompt_version=PROMPT_VERSION,
            tool_version=CHUNKER_VERSION,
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
        prompt_version=PROMPT_VERSION,
        tool_version=f"{CHUNKER_VERSION}+{CITATION_VERSION}",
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


# ---------- 基于资料问答（流式） ----------

async def prepare_chat(
    session: AsyncSession, material_id: str, *, question: str, top_k: int
) -> tuple[Material, list, list[MaterialBlock]]:
    """检索与提问相关的片段；命中为空时上层直接给出兜底回答，不调模型。"""

    material = await get_material(session, material_id)
    blocks = await get_blocks(session, material_id)
    hits = search_blocks(question, blocks, top_k=top_k)
    return material, hits, blocks


def build_chat_messages(hits: list, question: str) -> list[dict[str, str]]:
    """把命中片段拼成带序号的上下文，让模型能标注 [n] 引用。"""

    context = "\n\n".join(f"[{i}] {h.text}" for i, h in enumerate(hits, start=1))
    return [
        {"role": "system", "content": CHAT_SYSTEM_PROMPT},
        {
            "role": "user",
            "content": f"【资料片段】\n{context}\n\n【问题】\n{question}",
        },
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
