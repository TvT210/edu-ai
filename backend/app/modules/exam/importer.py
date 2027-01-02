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
