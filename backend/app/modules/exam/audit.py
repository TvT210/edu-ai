"""题库错误校验服务：把确定性审计接到数据库与接口上。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.exam.images import image_dir
from app.modules.exam.models import Question, QuestionImage
from edagent.tools.question_audit import CHOICE_TYPES, audit_question


async def images_of(session: AsyncSession, question_id: str) -> list[QuestionImage]:
    rows = await session.execute(
        select(QuestionImage).where(QuestionImage.question_id == question_id).order_by(QuestionImage.page_no, QuestionImage.xref)
    )
    return list(rows.scalars())


async def audit_question_record(session: AsyncSession, question: Question) -> dict[str, Any]:
    """单题审计：题干公式、选项完整性、漏图与题图绑定。"""

    try:
        options = json.loads(question.options) if question.options else []
    except json.JSONDecodeError:
        options = []
    images = await images_of(session, question.id)
    missing_files: list[str] = []
    base = image_dir()
    for img in images:
        path = base / Path(img.rel_path).name if img.rel_path else None
        if path is None or not path.exists():
            missing_files.append(img.rel_path or img.id)
    audit = audit_question(
        stem=question.stem or "",
        options=options,
        question_type=question.question_type or "",
        image_count=len(images),
        missing_files=missing_files,
    )
    audit["images"] = [
        {
            "id": img.id,
            "question_number": img.question_number,
            "page_no": img.page_no,
            "width": img.width,
            "height": img.height,
            "sha256": img.sha256,
            "missing": (base / Path(img.rel_path).name).exists() is False,
        }
        for img in images
    ]
    audit["question_id"] = question.id
    return audit


async def audit_bank(
    session: AsyncSession,
    *,
    subject: str | None = None,
    limit: int = 500,
) -> dict[str, Any]:
    """批量审计题库：按问题类型汇总 + 有问题的题目清单（便于修复导入质量）。"""

    stmt = select(Question).order_by(Question.created_at).limit(limit)
    if subject:
        stmt = stmt.where(Question.subject == subject)
    questions = list((await session.execute(stmt)).scalars())
    image_counts = dict(
        (
            await session.execute(
                select(QuestionImage.question_id, func.count(QuestionImage.id))
                .where(QuestionImage.question_id != "")
                .group_by(QuestionImage.question_id)
            )
        ).all()
    )

    # 文件存在性：一次读目录，避免逐张 stat
    base = image_dir()
    existing = {p.name for p in base.glob("*") if p.is_file()}
    image_rows = list(
        (
            await session.execute(
                select(QuestionImage).where(QuestionImage.question_id != "")
            )
        ).scalars()
    )
    missing_by_q: dict[str, list[str]] = {}
    for img in image_rows:
        if not img.rel_path or Path(img.rel_path).name not in existing:
            missing_by_q.setdefault(img.question_id, []).append(img.rel_path or img.id)

    by_code: dict[str, int] = {}
    by_subject: dict[str, dict[str, int]] = {}
    items: list[dict[str, Any]] = []
    clean = 0
    for question in questions:
        try:
            options = json.loads(question.options) if question.options else []
        except json.JSONDecodeError:
            options = []
        audit = audit_question(
            stem=question.stem or "",
            options=options,
            question_type=question.question_type or "",
            image_count=int(image_counts.get(question.id, 0)),
            missing_files=missing_by_q.get(question.id, []),
        )
        if not audit["issues"]:
            clean += 1
            continue
        for item in audit["issues"]:
            by_code[item["code"]] = by_code.get(item["code"], 0) + 1
            bucket = by_subject.setdefault(question.subject or "", {})
            bucket[item["code"]] = bucket.get(item["code"], 0) + 1
        items.append(
            {
                "question_id": question.id,
                "subject": question.subject,
                "question_type": question.question_type,
                "stem_preview": (question.stem or "")[:80],
                "image_count": int(image_counts.get(question.id, 0)),
                "passed": audit["passed"],
                "issues": audit["issues"],
            }
        )
    items.sort(key=lambda row: (row["passed"], -len(row["issues"])))
    return {
        "total": len(questions),
        "clean": clean,
        "with_issues": len(items),
        "error_items": sum(1 for row in items if not row["passed"]),
        "by_code": by_code,
        "by_subject": by_subject,
        "items": items[:limit],
        "tool_version": "question_audit@1.0.0",
    }
