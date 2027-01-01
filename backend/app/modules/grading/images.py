"""图片批改：上传 → 识别题目与作答 → 判分 + 讲解解析。

形态参考作业帮 / 学而思：不只给分，还要讲清**怎么想到的**、**错在哪一步**、**接下来怎么练**。

红线：
- **识别不准是常态**：结果里固定带 `recognition_warning`，让学生对照原图核对；
- **不许编题编分**：模型不可用或识别不到题目时，如实 `failed` + 原因；
- **AI 给的是参考分**：仍要老师复核才算正式成绩；
- **图片只属于本人**：列表与详情按 student_id 过滤，他人访问 404；
- **图片不入留痕**：模型调用留痕里图片以 `[图片]` 占位，base64 不进库。
"""

from __future__ import annotations

import base64
import io
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import REPO_ROOT, get_config
from app.core.errors import AppError, ErrorCode
from app.modules.ai.service import ai_call, make_orchestrator
from app.modules.grading.models import ImageGrading

IMAGE_MIME = {
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}
MAX_IMAGE_BYTES = 8 * 1024 * 1024
#: 超过这个边长先等比缩小：模型识别的关键是清晰度，不是分辨率
MAX_EDGE = 1600

RECOGNITION_WARNING = "图片识别可能有误，请对照原图核对题目与你的作答。"

#: 图片批改默认用这个 provider（多模态 + 讲解质量更好）；配置里没有就退回默认 provider
DEFAULT_PROVIDER = "minimax-m4"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def upload_dir() -> Path:
    cfg = get_config()
    raw = Path(cfg.storage.upload_dir) / "grading"
    if not raw.is_absolute():
        raw = (REPO_ROOT / raw).resolve()
    raw.mkdir(parents=True, exist_ok=True)
    return raw


def _shrink(data: bytes, mime: str) -> bytes:
    """等比缩小过大的图片，省 token 也省延迟；失败就用原图。"""

    try:
        from PIL import Image

        img = Image.open(io.BytesIO(data))
        if max(img.size) <= MAX_EDGE:
            return data
        ratio = MAX_EDGE / max(img.size)
        resized = img.resize((int(img.width * ratio), int(img.height * ratio)))
        buf = io.BytesIO()
        fmt = "PNG" if mime == "image/png" else "JPEG"
        if fmt == "JPEG" and resized.mode not in ("RGB", "L"):
            resized = resized.convert("RGB")
        resized.save(buf, format=fmt, quality=88)
        return buf.getvalue()
    except Exception:  # noqa: BLE001  缩放失败不影响批改
        return data


def save_image(data: bytes, filename: str, mime: str) -> str:
    """保存上传图片，返回相对路径。"""

    if mime not in IMAGE_MIME:
        raise AppError(
            ErrorCode.PARAM_MISSING,
            f"只支持图片格式（jpeg/png/webp），收到的是 {mime or '未知'}",
        )
    if not data:
        raise AppError(ErrorCode.PARAM_MISSING, "图片是空的")
    if len(data) > MAX_IMAGE_BYTES:
        raise AppError(ErrorCode.PARAM_MISSING, "图片太大了（上限 8MB）")

    payload = _shrink(data, mime)
    name = f"{uuid.uuid4().hex}{IMAGE_MIME[mime]}"
    (upload_dir() / name).write_bytes(payload)
    return name


def image_data_url(image_path: str) -> str:
    """把存下来的图片读成 data URL（模型接口直接吃这个）。"""

    path = upload_dir() / image_path
    if not path.exists():
        raise AppError(ErrorCode.NOT_FOUND, "图片找不到了", http_status=404)
    mime = {
        ".jpg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
    }.get(path.suffix.lower(), "image/jpeg")
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{encoded}"


# ---------- 结构化输出 ----------

class ImageQuestion(BaseModel):
    """一道题（模型识别 + 判分 + 讲解）。"""

    stem: str = ""
    knowledge_point: str = ""
    answer: str = ""
    student_answer: str = ""
    correct: bool = False
    score: float = 0.0
    full_score: float = 0.0
    analysis: str = ""
    error_type: str = "无"
    evidence: str = ""  # 命中依据（必须逐字来自 student_answer）


class ImagePractice(BaseModel):
    """举一反三：同类变式题建议。"""

    title: str = ""
    hint: str = ""

    @model_validator(mode="before")
    @classmethod
    def _accept_plain_text(cls, value: Any) -> Any:
        """模型偶尔把变式题写成一句话（没有 title/hint 字段）。

        为什么要兜住：服务端不支持 json_schema 时模型只看提示词，字段形状容易漂。
        一条建议的形状飘了不该让整次批改作废——收成 title 即可，内容本身照用。
        """

        if isinstance(value, str):
            return {"title": value.strip()}
        if isinstance(value, dict):
            data = dict(value)
            if not isinstance(data.get("title"), str) or not data["title"].strip():
                for key in ("question", "text", "content", "task", "stem"):
                    candidate = data.get(key)
                    if isinstance(candidate, str) and candidate.strip():
                        data["title"] = candidate.strip()
                        break
            if not isinstance(data.get("hint"), str):
                for key in ("hint_text", "tip", "reminder", "explanation"):
                    candidate = data.get(key)
                    if isinstance(candidate, str):
                        data["hint"] = candidate
                        break
            return data
        return value


class ImageGradingModel(BaseModel):
    """模型返回的整体结果。"""

    questions: list[ImageQuestion] = Field(default_factory=list)
    summary: str = ""
    suggestions: list[str] = Field(default_factory=list)
    practice: list[ImagePractice] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def _accept_loose_shapes(cls, value: Any) -> Any:
        """把几个容易漂的字段拉回约定形状（不放松判分口径，只修形状）。"""

        if not isinstance(value, dict):
            return value
        data = dict(value)
        suggestions = data.get("suggestions")
        if isinstance(suggestions, list):
            data["suggestions"] = [_as_text(item) for item in suggestions if _as_text(item)]
        questions = data.get("questions")
        if isinstance(questions, list):
            fixed: list[Any] = []
            for item in questions:
                if isinstance(item, str):
                    # 整题退化成一句话：只留题干，不给分（宁可少一道，也不编分）
                    fixed.append({"stem": item.strip()})
                else:
                    fixed.append(item)
            data["questions"] = fixed
        return data


def _as_text(value: Any) -> str:
    """把模型偶尔返回的对象型建议压成一句话。"""

    if isinstance(value, str):
        return value.strip()
    if isinstance(value, dict):
        parts = [
            str(value.get(key, "")).strip()
            for key in ("title", "text", "content", "hint", "question")
            if isinstance(value.get(key), str) and value.get(key).strip()
        ]
        return " ".join(parts)
    return ""


IMAGE_GRADING_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "questions": {
            "type": "array",
            "description": "照片里的每一道题（按出现顺序）",
            "items": {
                "type": "object",
                "properties": {
                    "stem": {"type": "string", "description": "题目原文"},
                    "knowledge_point": {"type": "string", "description": "考查的知识点"},
                    "answer": {"type": "string", "description": "标准答案"},
                    "student_answer": {"type": "string", "description": "学生写出的答案/过程"},
                    "correct": {"type": "boolean"},
                    "score": {"type": "number", "description": "该题得分"},
                    "full_score": {"type": "number", "description": "该题满分"},
                    "analysis": {"type": "string", "description": "讲解：解题思路 + 关键步骤 + 易错点"},
                    "error_type": {
                        "type": "string",
                        "description": "错因，从 概念不清/公式记错/计算失误/审题不清/思路偏差/无 里选",
                    },
                    "evidence": {
                        "type": "string",
                        "description": "判分依据：逐字摘自学生作答的那一句；答对可留空",
                    },
                },
                "required": [
                    "stem",
                    "knowledge_point",
                    "answer",
                    "student_answer",
                    "correct",
                    "score",
                    "full_score",
                    "analysis",
                    "error_type",
                ],
                "additionalProperties": False,
            },
        },
        "summary": {"type": "string", "description": "整体表现评语"},
        "suggestions": {"type": "array", "items": {"type": "string"}},
        "practice": {
            "type": "array",
            "description": "举一反三：同类变式题建议",
            "items": {
                "type": "object",
                "properties": {"title": {"type": "string"}, "hint": {"type": "string"}},
                "required": ["title", "hint"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["questions", "summary", "suggestions", "practice"],
    "additionalProperties": False,
}


# ---------- 任务 ----------

async def create_image_grading(
    session: AsyncSession,
    *,
    student_id: str,
    data: bytes,
    filename: str,
    mime: str,
    subject: str,
    grade: str,
) -> ImageGrading:
    """落库一条图片批改任务（状态 pending，随后后台跑）。"""

    image_path = save_image(data, filename, mime)
    row = ImageGrading(
        id=f"img-{uuid.uuid4().hex[:16]}",
        student_id=student_id,
        subject=subject or "数学",
        grade=grade or "",
        image_path=image_path,
        status="pending",
    )
    session.add(row)
    await session.commit()
    await session.refresh(row)
    return row


async def run_image_grading(grading_id: str, provider_name: str | None = None) -> None:
    """后台跑批改：识别 → 判分 → 生成讲解。

    单独开 session（请求结束后请求 session 就关了）。
    """

    from app.core.db import get_session_factory

    async with get_session_factory()() as session:
        row = await session.get(ImageGrading, grading_id)
        if row is None:
            return
        row.status = "running"
        await session.commit()

        try:
            payload = await _grade_with_model(session, row, provider_name)
        except AppError as exc:
            row.status = "failed"
            row.error = exc.message
            row.finished_at = _now()
            await session.commit()
            return
        except Exception as exc:  # noqa: BLE001  模型侧异常一律如实记录
            row.status = "failed"
            message = str(exc)
            if "429" in message or "额度" in message:
                # 额度用尽要说人话，别把整段接口报文甩给学生
                message = f"AI 额度不足，暂时批不了：{message[:120]}"
            row.error = message
            row.finished_at = _now()
            await session.commit()
            return

        row.result = json.dumps(payload, ensure_ascii=False)
        row.ai_provider = payload.get("ai_provider", "")
        row.ai_model = payload.get("ai_model", "")
        row.status = "done"
        row.finished_at = _now()
        await session.commit()


async def _grade_with_model(
    session: AsyncSession, row: ImageGrading, provider_name: str | None
) -> dict[str, Any]:
    """调多模态模型识别并批改。

    判分口径与文字批改一致：
    - 模型给的分数先按"得分不超满分、错题不得分"做**确定性收敛**；
    - `evidence` 必须逐字来自识别出的学生作答，否则丢掉（依据可回溯）；
    - 拿不准就如实说明，不编分。
    """

    from app.modules.ai.prompts import get_prompt

    template = await get_prompt(session, "grading.image")
    data_url = image_data_url(row.image_path)

    cfg = get_config()
    target = provider_name or DEFAULT_PROVIDER
    if cfg.provider(target) is None:
        # 指定的 provider 没就绪 → 回落默认 provider（并在结果里写明实际用的哪个）
        target = None

    orchestrator = make_orchestrator(session, user_id=row.student_id)
    async with ai_call(
        session,
        task="grading.image",
        target_type="image_grading",
        target_id=row.id,
        user_id=row.student_id,
    ):
        run = await orchestrator.run_structured(
            task="grading.image",
            messages=[
                {"role": "system", "content": template.render_system(
                    subject=row.subject, grade=row.grade or "不限"
                )},
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": template.render_user(
                                subject=row.subject, grade=row.grade or "不限"
                            ),
                        },
                        {"type": "image_url", "image_url": {"url": data_url}},
                    ],
                },
            ],
            schema=ImageGradingModel,
            json_schema=IMAGE_GRADING_SCHEMA,
            prompt_version=template.version,
            tool_version="grading-image@1.0.0",
            provider_name=target,
            max_attempts=2,
            fallback=None,
        )

    questions, total, full = _normalize_questions(run.data.questions)

    if not questions:
        # 一道题都没认出来：如实说明（含模型自己给的理由），不许编题编分
        hint = (run.data.summary or "").strip()
        message = "没能从照片里认出题目"
        if hint:
            message += f"（模型说明：{hint[:120]}）"
        message += "；请把整页拍清楚（光线均匀、别太斜、字迹清晰）后重试"
        raise AppError(ErrorCode.MODEL_UNAVAILABLE, message)

    return {
        "total_score": round(total, 2),
        "full_score": round(full, 2),
        "score_rate": round(total / full * 100, 1) if full else 0.0,
        "questions": questions,
        "summary": run.data.summary,
        "suggestions": [s for s in run.data.suggestions if s],
        "practice": [
            {"title": p.title, "hint": p.hint}
            for p in run.data.practice
            if p.title
        ],
        "degraded": bool(run.degraded),
        "degrade_reason": "" if not run.degraded else "模型输出不合规，已用兜底结果",
        "ai_provider": run.provider,
        "ai_model": run.model,
        "recognition_warning": RECOGNITION_WARNING,
    }


def _normalize_questions(
    items: list[ImageQuestion],
) -> tuple[list[dict[str, Any]], float, float]:
    """把模型的逐题判断收敛成可信的分数与依据。

    口径（与文字批改一致）：
    - 得分不超满分；判错的题**一律 0 分**（模型自相矛盾时以"错"为准）；
    - `evidence` 必须逐字来自识别出的学生作答，否则丢掉（依据可回溯）。
    """

    questions: list[dict[str, Any]] = []
    total = 0.0
    full = 0.0
    for index, item in enumerate(items, start=1):
        score = float(item.score or 0)
        full_score = float(item.full_score or 0)
        if full_score > 0:
            score = max(0.0, min(score, full_score))
        if not item.correct:
            score = 0.0
        evidence = (item.evidence or "").strip()
        if evidence and evidence not in (item.student_answer or ""):
            evidence = ""
        total += score
        full += full_score
        questions.append(
            {
                "item_no": index,
                "stem": item.stem,
                "knowledge_point": item.knowledge_point,
                "answer": item.answer,
                "student_answer": item.student_answer,
                "score": round(score, 2),
                "full_score": round(full_score, 2),
                "correct": bool(item.correct),
                "analysis": item.analysis,
                "error_type": item.error_type or "无",
                "evidence": evidence,
            }
        )
    return questions, total, full


def result_payload(row: ImageGrading) -> dict[str, Any]:
    """对外的结果结构（契约 §3.1）。"""

    try:
        data = json.loads(row.result) if row.result else {}
    except json.JSONDecodeError:
        data = {}
    data.setdefault("questions", [])
    data.setdefault("summary", "")
    data.setdefault("suggestions", [])
    data.setdefault("practice", [])
    data.setdefault("degraded", False)
    data.setdefault("degrade_reason", "")
    data.setdefault("recognition_warning", RECOGNITION_WARNING)
    data.setdefault("ai_provider", row.ai_provider)
    data.setdefault("ai_model", row.ai_model)
    return data


async def get_image_grading(
    session: AsyncSession, grading_id: str, student_id: str, *, is_teacher: bool = False
) -> ImageGrading:
    """取一条图片批改；不是本人且不是老师 → 404（不泄露别人的作业照片）。"""

    row = await session.get(ImageGrading, grading_id)
    if row is None:
        raise AppError(ErrorCode.NOT_FOUND, "这次图片批改不存在", http_status=404)
    if row.student_id != student_id and not is_teacher:
        raise AppError(ErrorCode.NOT_FOUND, "这次图片批改不存在", http_status=404)
    return row


async def list_image_gradings(
    session: AsyncSession, student_id: str, limit: int = 20
) -> list[ImageGrading]:
    stmt = (
        select(ImageGrading)
        .where(ImageGrading.student_id == student_id)
        .order_by(ImageGrading.created_at.desc())
        .limit(limit)
    )
    result = await session.execute(stmt)
    return list(result.scalars().all())


def list_payload(rows: list[ImageGrading]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for row in rows:
        data = result_payload(row)
        items.append(
            {
                "id": row.id,
                "status": row.status,
                "subject": row.subject,
                "grade": row.grade,
                "total_score": data.get("total_score", 0),
                "full_score": data.get("full_score", 0),
                "created_at": row.created_at.isoformat() if row.created_at else "",
            }
        )
    return items
