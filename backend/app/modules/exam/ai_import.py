"""PDF 题目 AI 提取与标准化：规则切题 → 模型结构化整理 → 确定性复校。

设计边界（避免模型幻觉）：
- 规则切题（``split_questions``）先给出题号、选项、题型基线；
- 模型只负责**整理与规范化**：合并被 PDF 换行拆开的句子、拆分粘连选项、
  把普通写法统一成行内 LaTeX、推断题型/知识点/难度、指出疑似缺失；
- 提示词明确禁止补造原文没有的数值/公式/选项/答案；模型结果还要过
  ``normalize_question`` 复校，校验不过就回退规则切题结果并如实标注；
- 模型调用失败（离线 / 无密钥）不阻断导入，整体回退规则导入并在响应里标 ``ai_degraded``。
"""

from __future__ import annotations

import json
from collections import Counter
from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.modules.ai.service import ai_call, make_orchestrator
from app.modules.exam.images import NumberAnchor, bind_question_numbers, scan_number_anchors
from edagent.tools.pdf_images import extract_page_texts, extract_pdf_images
from edagent.tools.question_audit import audit_question
from edagent.tools.question_normalizer import normalize_question
from edagent.tools.question_splitter import split_questions

PROMPT_VERSION = "question-extract-ai@v1"
TOOL_VERSION = "question_extract_ai@1.0.0"


class AIOption(BaseModel):
    key: str = ""
    text: str = ""


class AIQuestionModel(BaseModel):
    stem: str = ""
    options: list[AIOption] = Field(default_factory=list)
    question_type: str = ""
    answer: str = ""
    analysis: str = ""
    knowledge_point: str = ""
    difficulty: str = "基础"
    full_score: float = 0.0
    quality_notes: list[str] = Field(default_factory=list)


AI_QUESTION_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "stem": {"type": "string", "description": "标准化题干：去掉题号和分值标记，行内数学写成 $...$"},
        "options": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "key": {"type": "string", "description": "选项字母 A-D"},
                    "text": {"type": "string"},
                },
                "required": ["key", "text"],
            },
        },
        "question_type": {
            "type": "string",
            "enum": ["single_choice", "multi_choice", "fill_blank", "expression", "numeric", "subjective"],
        },
        "answer": {"type": "string", "description": "原文明确给出才填写，否则空字符串"},
        "analysis": {"type": "string", "description": "原文有解析才填写，否则空字符串"},
        "knowledge_point": {"type": "string"},
        "difficulty": {"type": "string", "enum": ["基础", "提高", "挑战"]},
        "full_score": {"type": "number"},
        "quality_notes": {
            "type": "array",
            "items": {"type": "string"},
            "description": "疑似缺失/乱码/粘连等问题说明；没有就给空数组",
        },
    },
    "required": ["stem"],
}

SYSTEM_PROMPT = (
    "你是中学试卷结构化整理助手。输入是一道从 PDF 文本层抽出的原始题目（可能有换行错乱、选项粘连、"
    "公式符号丢失）。请只输出 JSON：\n"
    "1) stem：清理后的题干——去掉题号与（X分）标记，把被换行拆断的句子接回，"
    "数学表达式统一成行内 LaTeX（如 $x^2-3x+2=0$、$v_0$、$\\frac{1}{2}mv^2$）；\n"
    "2) options：选项数组，key 用 A/B/C/D，text 去掉前缀；原文没有选项就给空数组；"
    "若字符粘连（如 'A.2B.3'）要拆成正确条目；\n"
    "3) question_type：题干有选项 → single_choice（写“多选/多项/不定项”才用 multi_choice）；"
    "有 ____ 空 → fill_blank；计算/化简题 → expression；数值结果 → numeric；其余 → subjective；\n"
    "4) answer / analysis：**只有原文明确出现时才填**，否则空字符串（空白卷不能编答案）；\n"
    "5) knowledge_point（1~2 个知识点）、difficulty（基础/提高/挑战）、full_score（原文有分值才填，否则 0）；\n"
    "6) quality_notes：把你在原文里发现的疑点写清楚，例如“疑似漏公式：'经过点'后缺少坐标”、"
    "“选项 B/D 内容缺失”、“题干引用图但原件无图”；没有就给空数组。\n"
    "铁律：**不得编造原文没有的数值、公式、选项、答案、图形细节**。拿不准就保留原文措辞并在 quality_notes 说明。\n"
)


def build_ai_user_text(item: Any, subject: str) -> str:
    lines = [f"学科：{subject}"]
    lines.append(f"规则切题结果：题型={item.question_type}，分值={item.score or 0}")
    lines.append("原始题干：")
    lines.append(item.stem or "")
    if item.options:
        lines.append("原始选项：")
        for opt in item.options:
            lines.append(f"{opt.key}. {opt.text}")
    return "\n".join(lines)


async def structure_with_ai(
    session: AsyncSession,
    item: Any,
    *,
    subject: str,
    user_id: str = "dev",
) -> AIQuestionModel:
    orchestrator = make_orchestrator(session, user_id=user_id)
    async with ai_call(
        session,
        task="question.extract_ai",
        target_type="question_extract",
        user_id=user_id,
    ):
        result = await orchestrator.run_structured(
            task="question.extract_ai",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": build_ai_user_text(item, subject)},
            ],
            schema=AIQuestionModel,
            json_schema=AI_QUESTION_SCHEMA,
            prompt_version=PROMPT_VERSION,
            tool_version=TOOL_VERSION,
            max_attempts=2,
            fallback=None,
        )
    return result.data


def _finalize_item(
    item: Any,
    *,
    subject: str,
    ai: AIQuestionModel | None,
    ai_error: str,
) -> dict[str, Any]:
    """合并 AI 结果与规则基线，做确定性复校；不合格就回退规则结果。"""

    base_norm = normalize_question(
        item.stem,
        subject=subject,
        options=[{"key": o.key, "text": o.text} for o in item.options],
        question_type=item.question_type,
        full_score=item.score or 3.0,
        require_answer=False,
    )
    chosen = base_norm
    used_ai = False
    notes: list[str] = []
    if ai is not None:
        try:
            ai_norm = normalize_question(
                ai.stem or item.stem,
                subject=subject,
                options=[{"key": o.key, "text": o.text} for o in ai.options]
                or [{"key": o.key, "text": o.text} for o in item.options],
                question_type=ai.question_type or item.question_type,
                answer=ai.answer,
                difficulty=ai.difficulty or "基础",
                full_score=ai.full_score or item.score or 3.0,
                require_answer=False,
            )
        except Exception as exc:  # noqa: BLE001 - 模型结果任何异常都回退
            ai_norm = None
            ai_error = f"AI 结构化结果解析失败：{exc}"
        if ai_norm is not None and not ai_norm.problems:
            chosen = ai_norm
            used_ai = True
            notes = [str(n) for n in (ai.quality_notes or []) if str(n).strip()]
        else:
            problems = "；".join(ai_norm.problems) if ai_norm is not None else ai_error
            notes = [f"AI 结构化结果未通过复校，已回退规则切题：{problems or '模型输出为空'}"]
            if ai is not None:
                notes.extend(str(n) for n in (ai.quality_notes or []) if str(n).strip())
    elif ai_error:
        notes = [f"AI 不可用，已回退规则切题：{ai_error}"]

    return {
        "number": item.number,
        "stem": chosen.stem,
        "stem_plain": chosen.stem_plain,
        "options": chosen.options,
        "question_type": chosen.question_type,
        "score": chosen.score or item.score or 3.0,
        "answer": (ai.answer if used_ai and ai else "").strip(),
        "analysis": (ai.analysis if used_ai and ai else "").strip(),
        "knowledge_point": (ai.knowledge_point if used_ai and ai else "").strip(),
        "difficulty": (ai.difficulty if used_ai and ai else "基础") or "基础",
        "quality_notes": notes,
        "fingerprint": chosen.fingerprint,
        "problems": chosen.problems,
        "ai_used": used_ai,
        "ai_error": "" if used_ai else ai_error,
    }


async def prepare_pdf_items(
    session: AsyncSession,
    pdf_bytes: bytes,
    *,
    subject: str = "物理",
    use_ai: bool = True,
    user_id: str = "dev",
) -> dict[str, Any]:
    """抽取 + 标准化（不落库）：返回题目草稿、图片资产、绑定与审计。"""

    pages = extract_page_texts(pdf_bytes)
    text = "\n\n".join(page_text for _, page_text in pages)
    split = split_questions(text)
    if not split:
        raise AppError(ErrorCode.PARSE_FAILED, "未能从 PDF 中识别出题号（扫描件需先 OCR）")

    images = extract_pdf_images(pdf_bytes)
    anchors = scan_number_anchors(pdf_bytes)
    bound = bind_question_numbers(images, anchors)
    per_number = Counter(bound.get((img.page_no, img.xref), "") for img in images)
    per_number.pop("", None)

    items: list[dict[str, Any]] = []
    ai_used = 0
    ai_failed = 0
    for item in split:
        ai_model: AIQuestionModel | None = None
        ai_error = ""
        if use_ai:
            try:
                ai_model = await structure_with_ai(session, item, subject=subject, user_id=user_id)
            except AppError as exc:
                ai_error = exc.message
                ai_failed += 1
        final = _finalize_item(item, subject=subject, ai=ai_model, ai_error=ai_error)
        final["image_count"] = int(per_number.get(item.number, 0))
        final["audit"] = audit_question(
            stem=final["stem"],
            options=final["options"],
            question_type=final["question_type"],
            image_count=final["image_count"],
        )
        if final["ai_used"]:
            ai_used += 1
        if final["problems"]:
            final["rejected"] = True
        items.append(final)

    image_payloads = []
    for img in images:
        meta = img.as_dict()
        meta["question_number"] = bound.get((img.page_no, img.xref), "")
        image_payloads.append(meta)

    return {
        "subject": subject,
        "items": items,
        "images": image_payloads,
        "pages": len(pages),
        "ai": {
            "requested": use_ai,
            "used": ai_used,
            "fallback": len(split) - ai_used,
            "failed_calls": ai_failed,
            "degraded": bool(use_ai and ai_used == 0),
        },
        "tool_version": f"{TOOL_VERSION}+question_audit@1.0.0",
    }
