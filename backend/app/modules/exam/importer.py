"""试卷 PDF 一次解析导入题库：切题 → 标准化 → 校验/去重 → 原图无损抽取与绑定。

一次读题、反复复用：导入后组卷只读结构化题库，不再让模型重读原卷。
"""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError, ErrorCode
from app.modules.exam.images import (
    bind_question_numbers,
    make_question_image,
    question_image_payload,
    scan_number_anchors,
)
from app.modules.exam.models import Question, QuestionImage
from app.modules.exam.schemas import OptionIn, QuestionCreate
from app.modules.exam.service import create_question
from edagent.tools.pdf_images import TOOL_VERSION as PDF_IMAGES_VERSION
from edagent.tools.pdf_images import extract_page_texts, extract_pdf_images
from edagent.tools.question_normalizer import TOOL_VERSION as NORMALIZER_VERSION
from edagent.tools.question_normalizer import normalize_question
from edagent.tools.question_splitter import TOOL_VERSION as SPLITTER_VERSION
from edagent.tools.question_splitter import split_questions

DEFAULT_SCORE = 3.0


async def import_pdf_questions(
    session: AsyncSession,
    pdf_bytes: bytes,
    *,
    subject: str = "物理",
    material_id: str = "",
    created_by: str = "dev",
    source: str = "import",
    require_answer: bool = False,
) -> dict[str, Any]:
    """导入一份 PDF 试卷；返回题目与图片资产报告。"""

    if not pdf_bytes or not pdf_bytes.startswith(b"%PDF"):
        raise AppError(ErrorCode.PARSE_FAILED, "仅支持 PDF 文件导入")

    pages = extract_page_texts(pdf_bytes)
    text = "\n\n".join(page_text for _, page_text in pages)
    split = split_questions(text)
    if not split:
        raise AppError(ErrorCode.PARSE_FAILED, "未能从 PDF 中识别出题号（扫描件需先 OCR）")

    existing = set(
        (
            await session.execute(
                select(Question.source_hash).where(Question.subject == subject)
            )
        ).scalars()
    )

    imported: list[str] = []
    rejected: list[dict[str, Any]] = []
    duplicates: list[str] = []
    number_to_id: dict[str, str] = {}
    batch_hashes: set[str] = set()

    for item in split:
        norm = normalize_question(
            item.stem,
            subject=subject,
            options=[{"key": o.key, "text": o.text} for o in item.options],
            question_type=item.question_type,
            full_score=item.score or DEFAULT_SCORE,
            require_answer=require_answer,
        )
        if norm.problems:
            rejected.append(
                {"number": item.number, "stem": norm.stem, "problems": norm.problems}
            )
            continue
        if norm.fingerprint in existing or norm.fingerprint in batch_hashes:
            duplicates.append(item.number)
            continue
        batch_hashes.add(norm.fingerprint)

        try:
            question = await create_question(
                session,
                QuestionCreate(
                    subject=subject,
                    knowledge_point="",
                    question_type=norm.question_type,
                    stem=norm.stem,
                    options=[OptionIn(key=o["key"], text=o["text"]) for o in norm.options],
                    answer="",
                    analysis="",
                    full_score=norm.score or DEFAULT_SCORE,
                    difficulty="基础",
                    created_by=created_by,
                ),
                source=source,
                tool_version=f"{SPLITTER_VERSION}+{NORMALIZER_VERSION}",
                allow_missing_answer=not require_answer,
            )
        except AppError as exc:
            rejected.append(
                {"number": item.number, "stem": norm.stem, "problems": [str(exc)]}
            )
            continue
        question.source_hash = norm.fingerprint
        await session.commit()
        await session.refresh(question)
        imported.append(question.id)
        number_to_id[item.number] = question.id

    # 原图无损抽取并按坐标绑定题号
    images = extract_pdf_images(pdf_bytes)
    anchors = scan_number_anchors(pdf_bytes)
    bound = bind_question_numbers(images, anchors)
    image_payloads: list[dict[str, Any]] = []
    bound_count = 0
    paths_by_question: dict[str, list[str]] = {}

    for img in images:
        number = bound.get((img.page_no, img.xref), "")
        question_id = number_to_id.get(number, "")
        if question_id:
            bound_count += 1
        row, rel_path = make_question_image(
            img,
            material_id=material_id,
            question_id=question_id,
            question_number=number,
        )
        session.add(row)
        payload = question_image_payload(row)
        image_payloads.append(payload)
        if question_id:
            paths_by_question.setdefault(question_id, []).append(rel_path)
    if image_payloads:
        await session.commit()

    # 把原图相对路径回写到题目，读题时无需再关联扫描
    if paths_by_question:
        rows = (
            await session.execute(
                select(Question).where(Question.id.in_(paths_by_question))
            )
        ).scalars()
        for question in rows:
            question.image_paths = json.dumps(
                paths_by_question[question.id], ensure_ascii=False
            )
        await session.commit()

    return {
        "subject": subject,
        "material_id": material_id,
        "count": len(split),
        "imported": imported,
        "rejected": rejected,
        "duplicates": duplicates,
        "images": {
            "extracted": len(images),
            "saved": len(image_payloads),
            "bound": bound_count,
            "unbound": len(image_payloads) - bound_count,
            "items": image_payloads,
            "tool_version": PDF_IMAGES_VERSION,
            "note": "原始图像字节流无损保存，保留原像素尺寸与原格式",
        },
        "note": "切题与配图一次完成；草稿需补齐答案并审题通过后才能进卷",
    }


# ---------- 通用文本入库（PDF / DOCX / 正文共用切题→标准化→去重） ----------


async def _ingest_questions_from_text(
    session: AsyncSession,
    text: str,
    *,
    subject: str,
    created_by: str,
    source: str,
    require_answer: bool,
) -> dict[str, Any]:
    split = split_questions(text)
    if not split:
        raise AppError(ErrorCode.PARSE_FAILED, "未能从文本中识别出题号（扫描件需先 OCR）")

    existing = set(
        (
            await session.execute(
                select(Question.source_hash).where(Question.subject == subject)
            )
        ).scalars()
    )
    imported: list[str] = []
    rejected: list[dict[str, Any]] = []
    duplicates: list[str] = []
    number_to_id: dict[str, str] = {}
    batch_hashes: set[str] = set()

    for item in split:
        norm = normalize_question(
            item.stem,
            subject=subject,
            options=[{"key": o.key, "text": o.text} for o in item.options],
            question_type=item.question_type,
            full_score=item.score or DEFAULT_SCORE,
            require_answer=require_answer,
        )
        if norm.problems:
            rejected.append({"number": item.number, "stem": norm.stem, "problems": norm.problems})
            continue
        if norm.fingerprint in existing or norm.fingerprint in batch_hashes:
            duplicates.append(item.number)
            continue
        batch_hashes.add(norm.fingerprint)

        try:
            question = await create_question(
                session,
                QuestionCreate(
                    subject=subject,
                    knowledge_point="",
                    question_type=norm.question_type,
                    stem=norm.stem,
                    options=[OptionIn(key=o["key"], text=o["text"]) for o in norm.options],
                    answer="",
                    analysis="",
                    full_score=norm.score or DEFAULT_SCORE,
                    difficulty="基础",
                    created_by=created_by,
                ),
                source=source,
                tool_version=f"{SPLITTER_VERSION}+{NORMALIZER_VERSION}",
                allow_missing_answer=not require_answer,
            )
        except AppError as exc:
            rejected.append(
                {"number": item.number, "stem": norm.stem, "problems": [str(exc)]}
            )
            continue
        question.source_hash = norm.fingerprint
        await session.commit()
        await session.refresh(question)
        imported.append(question.id)
        number_to_id[item.number] = question.id

    return {
        "count": len(split),
        "imported": imported,
        "rejected": rejected,
        "duplicates": duplicates,
        "number_to_id": number_to_id,
    }


async def _save_extracted_images(
    session: AsyncSession,
    images: list[Any],
    anchors: list[Any],
    number_to_id: dict[str, str],
    *,
    material_id: str = "",
) -> dict[str, Any]:
    from app.modules.exam.images import NumberAnchor

    norm_anchors = [
        a if isinstance(a, NumberAnchor) else NumberAnchor(page_no=int(a[0]), y=float(a[1]), number=str(a[2]))
        for a in anchors
    ]
    bound = bind_question_numbers(images, norm_anchors)
    image_payloads: list[dict[str, Any]] = []
    bound_count = 0
    paths_by_question: dict[str, list[str]] = {}

    for img in images:
        number = bound.get((img.page_no, img.xref), "")
        question_id = number_to_id.get(number, "")
        if question_id:
            bound_count += 1
        row, rel_path = make_question_image(
            img,
            material_id=material_id,
            question_id=question_id,
            question_number=number,
        )
        session.add(row)
        payload = question_image_payload(row)
        image_payloads.append(payload)
        if question_id:
            paths_by_question.setdefault(question_id, []).append(rel_path)
    if image_payloads:
        await session.commit()

    if paths_by_question:
        rows = (
            await session.execute(select(Question).where(Question.id.in_(paths_by_question)))
        ).scalars()
        for question in rows:
            question.image_paths = json.dumps(paths_by_question[question.id], ensure_ascii=False)
        await session.commit()

    return {
        "extracted": len(images),
        "saved": len(image_payloads),
        "bound": bound_count,
        "unbound": len(image_payloads) - bound_count,
        "items": image_payloads,
    }


async def import_docx_questions(
    session: AsyncSession,
    docx_bytes: bytes,
    *,
    subject: str = "物理",
    material_id: str = "",
    created_by: str = "dev",
    source: str = "import",
    require_answer: bool = False,
) -> dict[str, Any]:
    """导入一份 DOCX 试卷：切题→标准化→去重→内嵌图片原始字节流无损抽取与绑定。"""

    from edagent.tools.docx_images import (
        TOOL_VERSION as DOCX_IMAGES_VERSION,
    )
    from edagent.tools.docx_images import (
        extract_docx_images,
        extract_docx_texts,
        scan_docx_number_anchors,
    )

    if not docx_bytes or not docx_bytes.startswith(b"PK"):
        raise AppError(ErrorCode.PARSE_FAILED, "仅支持 DOCX 文件导入")

    text = "\n\n".join(t for _, t in extract_docx_texts(docx_bytes))
    ingest = await _ingest_questions_from_text(
        session, text, subject=subject, created_by=created_by, source=source,
        require_answer=require_answer,
    )
    images = extract_docx_images(docx_bytes)
    anchors = scan_docx_number_anchors(docx_bytes)
    image_report = await _save_extracted_images(
        session, images, anchors, ingest["number_to_id"], material_id=material_id
    )
    image_report["tool_version"] = DOCX_IMAGES_VERSION
    image_report["note"] = "原始图像字节流无损保存，保留原像素尺寸与原格式"
    return {
        "subject": subject,
        "material_id": material_id,
        "count": ingest["count"],
        "imported": ingest["imported"],
        "rejected": ingest["rejected"],
        "duplicates": ingest["duplicates"],
        "images": image_report,
        "note": "切题与配图一次完成；草稿需补齐答案并审题通过后才能进卷",
    }


async def import_text_questions(
    session: AsyncSession,
    text: str,
    *,
    subject: str = "物理",
    created_by: str = "dev",
    source: str = "import-text",
    require_answer: bool = False,
) -> dict[str, Any]:
    """导入试卷纯文本（无原图）：切题→标准化→去重；标记需补原图的题。"""

    ingest = await _ingest_questions_from_text(
        session, text, subject=subject, created_by=created_by, source=source,
        require_answer=require_answer,
    )
    return {
        "subject": subject,
        "count": ingest["count"],
        "imported": ingest["imported"],
        "rejected": ingest["rejected"],
        "duplicates": ingest["duplicates"],
        "images": {"extracted": 0, "saved": 0, "bound": 0, "unbound": 0,
                   "note": "纯文本导入无原图字节流，需补原件以保留原大小配图"},
        "note": "切题一次完成；草稿需补齐答案并审题通过后才能进卷",
    }


# ---------- PDF AI 提取与标准化导入 ----------

async def import_pdf_questions_ai(
    session: AsyncSession,
    pdf_bytes: bytes,
    *,
    subject: str = "物理",
    material_id: str = "",
    created_by: str = "dev",
    source: str = "import-ai",
    use_ai: bool = True,
    user_id: str = "dev",
    require_answer: bool = False,
) -> dict[str, Any]:
    """PDF 试卷入库（AI 提取 + 规则复校）：题干/选项/答案/解析/知识点/图片。

    AI 不可用或单题输出不合格时会自动回退规则切题结果，不阻断整卷导入。
    """

    from app.modules.exam.ai_import import prepare_pdf_items
    from edagent.tools.pdf_images import extract_pdf_images
    from app.modules.exam.images import scan_number_anchors

    if not pdf_bytes or not pdf_bytes.startswith(b"%PDF"):
        raise AppError(ErrorCode.PARSE_FAILED, "仅支持 PDF 文件导入")

    prepared = await prepare_pdf_items(
        session, pdf_bytes, subject=subject, use_ai=use_ai, user_id=user_id
    )

    existing = set(
        (await session.execute(select(Question.source_hash).where(Question.subject == subject))).scalars()
    )
    imported: list[str] = []
    rejected: list[dict[str, Any]] = []
    duplicates: list[str] = []
    number_to_id: dict[str, str] = {}
    batch_hashes: set[str] = set()
    audits: list[dict[str, Any]] = []

    for item in prepared["items"]:
        problems = list(item.get("problems") or [])
        if problems:
            rejected.append({"number": item["number"], "stem": item["stem"], "problems": problems})
            continue
        if item["fingerprint"] in existing or item["fingerprint"] in batch_hashes:
            duplicates.append(item["number"])
            continue
        batch_hashes.add(item["fingerprint"])
        try:
            question = await create_question(
                session,
                QuestionCreate(
                    subject=subject,
                    knowledge_point=item.get("knowledge_point") or "",
                    question_type=item["question_type"],
                    stem=item["stem"],
                    options=[OptionIn(key=o["key"], text=o["text"]) for o in item["options"]],
                    answer=item.get("answer") or "",
                    analysis=item.get("analysis") or "",
                    full_score=item.get("score") or DEFAULT_SCORE,
                    difficulty=item.get("difficulty") or "基础",
                    created_by=created_by,
                ),
                source=source,
                tool_version=prepared["tool_version"],
                allow_missing_answer=not require_answer,
            )
        except AppError as exc:
            rejected.append({"number": item["number"], "stem": item["stem"], "problems": [str(exc)]})
            continue
        question.source_hash = item["fingerprint"]
        await session.commit()
        await session.refresh(question)
        imported.append(question.id)
        number_to_id[item["number"]] = question.id
        audits.append(
            {
                "id": question.id,
                "number": item["number"],
                "ai_used": item.get("ai_used", False),
                "quality_notes": item.get("quality_notes") or [],
                "passed": item["audit"]["passed"],
                "issues": item["audit"]["issues"],
            }
        )

    images = extract_pdf_images(pdf_bytes)
    anchors = scan_number_anchors(pdf_bytes)
    image_report = await _save_extracted_images(
        session, images, anchors, number_to_id, material_id=material_id
    )
    return {
        "subject": subject,
        "material_id": material_id,
        "count": len(prepared["items"]),
        "imported": imported,
        "rejected": rejected,
        "duplicates": duplicates,
        "audits": audits,
        "audit_summary": {
            "error_items": sum(1 for a in audits if not a["passed"]),
            "with_issues": sum(1 for a in audits if a["issues"]),
        },
        "ai": prepared["ai"],
        "images": image_report,
        "tool_version": prepared["tool_version"],
        "note": "AI 提取已复校；草稿需补齐答案并审题通过后才能进卷",
    }
