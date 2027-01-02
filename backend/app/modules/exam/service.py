"""组卷与题库域服务：题目入库、AI 出题、自检、审题、组卷、导出。

红线落实：
- **题目先审后用**：题目入库即 `draft`，只有 `reviewed` 的题才能被组卷抽到；
- **工具优先于模型**：AI 出题的结果必须过确定性自检（答案与选项自洽、分值、难度、查重），
  不合格的题不入库；
- **结构化输出强制校验**：AI 出题走编排层（JSON Schema + 修复重试 + 留痕）。
"""

from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import REPO_ROOT, get_config
from app.core.errors import AppError, ErrorCode
from app.modules.ai.prompts import get_prompt
from app.modules.ai.service import ai_call, make_orchestrator
from app.modules.exam.models import Paper, PaperExport, PaperItem, Question, QuestionReview
from app.modules.exam.schemas import (
    CHOICE_TYPES,
    DIFFICULTIES,
    QUESTION_SET_SCHEMA,
    QUESTION_TYPES,
    Blueprint,
    ComposeRequest,
    GenerateRequest,
    QuestionCreate,
    QuestionItemModel,
    QuestionSetModel,
    ReviewRequest,
)
from edagent.tools.dedup import find_duplicates

STEM_MIN_CHARS = 8
OPTION_KEY_RE = re.compile(r"[^A-Za-z0-9]")


def _latex_checks(stem: str, subject: str) -> list[str]:
    """理科题目的 LaTeX 规范检查（公式裸写、括号不配对）。

    口径在 `app/modules/exam/latex.py`：理科强制、文科不强制；"1/2 千克"这类
    带中文量词的写法不当成问题（宁可漏报也别误伤）。
    """

    if not stem or not subject:
        return []
    try:
        from app.modules.exam import latex  # 延迟导入：latex 模块独立可测
    except ImportError:  # 模块还没就位时先不拦题
        return []
    return latex.validate_latex(stem, subject=subject)


# ---------- 工具 ----------

def export_dir() -> Path:
    cfg = get_config()
    path = Path(cfg.storage.export_dir)
    if not path.is_absolute():
        path = (REPO_ROOT / path).resolve()
    path.mkdir(parents=True, exist_ok=True)
    return path


def parse_answer_keys(answer: str) -> list[str]:
    """把答案拆成选项编号列表（多选用逗号/顿号分隔）。"""

    parts = re.split(r"[,，、;；\s]+", answer or "")
    return [p.strip().upper() for p in parts if p.strip()]


def validate_item(
    item: dict[str, Any],
    *,
    require_answer: bool = True,
    subject: str = "",
    check_latex: bool = True,
) -> list[str]:
    """题目自检（确定性）：返回问题列表，空列表表示通过。

    require_answer=False 用于"从试卷切出来的草稿"——这类题原文里没有答案，
    可以先入库，但审题通过前必须补齐答案。

    check_latex=False 同理用于**导入的原文草稿**：导入不改写原文（改了就失真），
    LaTeX 规范在审题环节把关。
    """

    problems: list[str] = []
    stem = (item.get("stem") or "").strip()
    if not stem:
        problems.append("题干为空")
    elif len(stem) < STEM_MIN_CHARS:
        problems.append(f"题干过短（少于 {STEM_MIN_CHARS} 字）")

    qtype = item.get("question_type")
    if qtype not in QUESTION_TYPES:
        problems.append(f"未知题型：{qtype}")

    score = item.get("full_score") or 0
    if score <= 0:
        problems.append("分值必须大于 0")

    difficulty = item.get("difficulty")
    if difficulty not in DIFFICULTIES:
        problems.append(f"难度不在枚举内：{difficulty}")

    answer = (item.get("answer") or "").strip()
    if qtype in CHOICE_TYPES:
        options = item.get("options") or []
        if len(options) < 2:
            problems.append("选择题至少要有两个选项")
        keys = {str(o.get("key", "")).strip().upper() for o in options}
        picked = parse_answer_keys(answer)
        if not picked:
            if require_answer:
                problems.append("缺少答案")
        else:
            missing = [k for k in picked if k not in keys]
            if missing:
                problems.append(f"答案 {', '.join(missing)} 不在选项中")
            if qtype == "single_choice" and len(picked) != 1:
                problems.append("单选题答案必须唯一")
    elif not answer and require_answer:
        problems.append("缺少答案")

    problems.extend(_latex_checks(stem, subject or item.get("subject", "")) if check_latex else [])
    # 解析里同样会出现公式，一并按同一口径检查（选项与答案是短标记，不查，避免误伤）
    analysis = (item.get("analysis") or "").strip()
    if analysis and check_latex:
        problems.extend(
            _latex_checks(analysis, subject or item.get("subject", ""))
        )

    return problems


def _figure_instruction(with_figure: bool, mode: str) -> str:
    """配图要求（给模型的指令）。不配图时明确说"不要输出 figure"，省得白算。"""

    if not with_figure:
        return "本题不需要配图，不要输出 figure 字段。"
    if mode == "coordinate":
        return (
            "本题请配平面直角坐标系图（kind=coordinate）：给出 axes 的 x/y 范围，"
            "以及 functions（函数表达式）；必要时补充 points（标注点）。"
        )
    if mode == "geometry":
        return (
            "本题请配几何图（kind=geometry）：用 points / segments / polygons / circles "
            "描述图中的几何对象，并给出必要的 annotations。"
        )
    return (
        "如果配图确实有助于解题，请配图（平面直角坐标系函数图或几何图），"
        "否则不要输出 figure 字段。"
    )


def _plain_stem(stem: str) -> str:
    """去 LaTeX 的纯文本题干（检索、朗读、纯文本导出用）。"""

    try:
        from app.modules.exam import latex

        return latex.strip_latex(stem)
    except ImportError:
        return stem


def build_question_figure(figure: dict[str, Any] | None) -> tuple[dict[str, Any], list[str]]:
    """把配图意图算成可渲染的图；不通过校验就**不带图**（宁可没图，不要图与题不符）。

    返回 (算好的图, 问题列表)。问题列表非空表示图被丢掉。
    """

    if not figure:
        return {}, []
    try:
        from app.modules.figure.engine import build_figure, validate_figure
    except ImportError:  # 制图引擎还没就绪：如实说明，不静默吞掉
        return {}, ["制图引擎不可用，本次不附图"]
    problems = validate_figure(figure)
    if problems:
        return {}, problems
    try:
        return build_figure(figure), []
    except Exception as exc:  # noqa: BLE001  图算不出来就当没有图
        return {}, [f"配图计算失败：{exc}"]


def allocate(count: int, ratios: dict[str, float]) -> dict[str, int]:
    """按比例分配题数，总和等于 count（最大余数法）。"""

    keys = [k for k in ratios if ratios[k] > 0]
    if not keys:
        return {}
    total = sum(ratios[k] for k in keys)
    raw = {k: count * ratios[k] / total for k in keys}
    base = {k: int(raw[k]) for k in keys}
    rest = count - sum(base.values())
    order = sorted(keys, key=lambda k: raw[k] - base[k], reverse=True)
    for key in order[: max(0, rest)]:
        base[key] += 1
    return base


def _round_robin(items: list[Question], count: int) -> list[Question]:
    """按知识点轮转取题，尽量覆盖不同知识点。"""

    groups: dict[str, list[Question]] = {}
    for item in items:
        groups.setdefault(item.knowledge_point or "", []).append(item)
    ordered = sorted(groups.values(), key=len, reverse=True)
    picked: list[Question] = []
    while len(picked) < count:
        progressed = False
        for group in ordered:
            if group and len(picked) < count:
                picked.append(group.pop(0))
                progressed = True
        if not progressed:
            break
    return picked


# ---------- 题目 ----------

async def create_question(
    session: AsyncSession,
    payload: QuestionCreate,
    *,
    source: str = "manual",
    tool_version: str = "",
    allow_missing_answer: bool = False,
) -> Question:
    """入库一道题；入库即待审（draft）。

    allow_missing_answer=True：允许"只有题干、答案待补"的草稿（切题导入用）。
    """

    data = {
        "question_type": payload.question_type,
        "stem": payload.stem,
        "analysis": payload.analysis,
        "options": [o.model_dump() for o in payload.options],
        "answer": payload.answer,
        "full_score": payload.full_score,
        "difficulty": payload.difficulty,
        "subject": payload.subject,
    }
    problems = validate_item(
        data,
        require_answer=not allow_missing_answer,
        check_latex=not allow_missing_answer,
    )
    if problems:
        raise AppError(
            ErrorCode.PARAM_MISSING, f"题目自检未通过：{'；'.join(problems)}", data={"problems": problems}
        )

    figure, figure_problems = build_question_figure(payload.figure)
    if figure_problems:
        # 图算不出来就不带图，但要在结果里说清楚（不静默吞掉）
        figure = {}
    question = Question(
        id=uuid.uuid4().hex,
        subject=payload.subject,
        knowledge_point=payload.knowledge_point,
        question_type=payload.question_type,
        stem=payload.stem.strip(),
        stem_plain=_plain_stem(payload.stem),
        figure=json.dumps(figure, ensure_ascii=False) if figure else "",
        options=json.dumps(data["options"], ensure_ascii=False),
        answer=payload.answer.strip(),
        analysis=payload.analysis,
        full_score=payload.full_score,
        difficulty=payload.difficulty,
        status="draft",
        source=source,
        created_by=payload.created_by,
        tool_version=tool_version,
    )
    session.add(question)
    await session.commit()
    await session.refresh(question)
    return question


async def list_questions(
    session: AsyncSession,
    *,
    subject: str | None = None,
    status: str | None = None,
    question_type: str | None = None,
    knowledge_point: str | None = None,
    limit: int = 100,
) -> list[Question]:
    stmt = select(Question).order_by(Question.created_at.desc()).limit(limit)
    if subject:
        stmt = stmt.where(Question.subject == subject)
    if status:
        stmt = stmt.where(Question.status == status)
    if question_type:
        stmt = stmt.where(Question.question_type == question_type)
    if knowledge_point:
        stmt = stmt.where(Question.knowledge_point == knowledge_point)
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def get_question(session: AsyncSession, question_id: str) -> Question:
    question = await session.get(Question, question_id)
    if question is None:
        raise AppError(ErrorCode.NOT_FOUND, f"题目不存在：{question_id}", http_status=404)
    return question


def question_payload(question: Question) -> dict[str, Any]:
    try:
        options = json.loads(question.options) if question.options else []
    except json.JSONDecodeError:
        options = []
    try:
        figure = json.loads(question.figure) if question.figure else {}
    except json.JSONDecodeError:
        figure = {}
    return {
        "id": question.id,
        "subject": question.subject,
        "knowledge_point": question.knowledge_point,
        "question_type": question.question_type,
        "stem": question.stem,
        "stem_plain": question.stem_plain or question.stem,
        "figure": figure,
        "images": json.loads(question.image_paths) if question.image_paths else [],
        "options": options,
        "answer": question.answer,
        "analysis": question.analysis,
        "full_score": question.full_score,
        "difficulty": question.difficulty,
        "status": question.status,
        "source": question.source,
        "created_by": question.created_by,
        "reviewed_by": question.reviewed_by,
        "tool_version": question.tool_version,
        "created_at": question.created_at.isoformat() if question.created_at else "",
    }


# ---------- AI 出题 ----------

async def generate_questions(
    session: AsyncSession, req: GenerateRequest, *, provider_name: str | None = None
) -> dict[str, Any]:
    """AI 出题：结构化输出 → 逐题确定性自检 → 入库为待审。"""

    template = await get_prompt(session, "questions.generate")
    orchestrator = make_orchestrator(session, user_id=req.created_by)
    figure_instruction = _figure_instruction(req.with_figure, req.figure_mode)
    async with ai_call(
        session, task="questions.generate", target_type="question", user_id=req.created_by
    ):
        result = await orchestrator.run_structured(
            task="questions.generate",
            messages=[
                {
                    "role": "system",
                    "content": template.render_system(
                        subject=req.subject,
                        knowledge_point=req.knowledge_point or "不限",
                        question_type=req.question_type,
                        difficulty=req.difficulty,
                        count=req.count,
                        figure_instruction=figure_instruction,
                    ),
                },
                {
                    "role": "user",
                    "content": template.render_user(count=req.count),
                },
            ],
            schema=QuestionSetModel,
            json_schema=QUESTION_SET_SCHEMA,
            prompt_version=template.version,
            tool_version=template.tool_version,
            provider_name=provider_name,
            max_attempts=2,
            fallback=None,
        )

    accepted: list[Question] = []
    rejected: list[dict[str, Any]] = []
    figure_rejected: list[dict[str, Any]] = []

    for item in result.data.questions:
        data = item.model_dump()
        problems = validate_item(data, subject=req.subject)
        if problems:
            rejected.append({"stem": data.get("stem", "")[:80], "problems": problems})
            continue
        figure, figure_problems = build_question_figure(
            (data.get("figure") or {}) if req.with_figure else {}
        )
        if figure_problems:
            # 图不过校验就不带图，但题目照常入库（题比图重要）
            figure_rejected.append({"stem": data.get("stem", "")[:80], "problems": figure_problems})
        question = Question(
            id=uuid.uuid4().hex,
            subject=req.subject,
            knowledge_point=data.get("knowledge_point") or req.knowledge_point,
            question_type=data["question_type"],
            stem=data["stem"].strip(),
            stem_plain=_plain_stem(data["stem"]),
            figure=json.dumps(figure, ensure_ascii=False) if figure else "",
            options=json.dumps([o.model_dump() for o in data.get("options", [])], ensure_ascii=False),
            answer=data["answer"].strip(),
            analysis=data.get("analysis", ""),
            full_score=float(data.get("full_score") or 0),
            difficulty=data.get("difficulty") or req.difficulty,
            status="draft",
            source="ai",
            tool_version=template.tool_version,
        )
        session.add(question)
        accepted.append(question)

    await session.commit()
    for question in accepted:
        await session.refresh(question)

    return {
        "questions": [question_payload(q) for q in accepted],
        "rejected": rejected,
        "figure_rejected": figure_rejected,
        "degraded": result.degraded,
        "provider": result.provider,
        "model": result.model,
    }


# ---------- 自检与审题 ----------

async def selfcheck_question(session: AsyncSession, question_id: str) -> dict[str, Any]:
    """题目自检：答案自洽 / 查重 / 难度 / 分值（确定性，不调模型）。"""

    question = await get_question(session, question_id)
    checks: list[dict[str, Any]] = []

    stem_ok = bool(question.stem.strip())
    checks.append(
        {
            "name": "stem_present",
            "passed": stem_ok,
            "detail": f"题干 {len(question.stem)} 字" if stem_ok else "题干为空",
        }
    )

    if question.question_type in CHOICE_TYPES:
        options = json.loads(question.options or "[]")
        keys = {str(o.get("key", "")).strip().upper() for o in options}
        picked = parse_answer_keys(question.answer)
        consistent = (
            len(options) >= 2
            and bool(picked)
            and all(k in keys for k in picked)
            and (question.question_type != "single_choice" or len(picked) == 1)
        )
        checks.append(
            {
                "name": "options_consistent",
                "passed": consistent,
                "detail": f"选项 {len(options)} 个，答案 {question.answer or '（空）'}",
            }
        )
    else:
        answer_ok = bool(question.answer.strip())
        checks.append(
            {
                "name": "answer_present",
                "passed": answer_ok,
                "detail": "答案已填" if answer_ok else "缺少答案",
            }
        )

    others = await list_questions(session, subject=question.subject, limit=200)
    dups = find_duplicates(
        question.stem, [o.stem for o in others if o.id != question.id]
    )
    checks.append(
        {
            "name": "not_duplicate",
            "passed": not dups,
            "detail": (
                f"与题库中 {len(dups)} 道题相似（最高 {dups[0][1]}）" if dups else "题库中无相似题"
            ),
        }
    )

    checks.append(
        {
            "name": "difficulty_valid",
            "passed": question.difficulty in DIFFICULTIES,
            "detail": question.difficulty,
        }
    )
    checks.append(
        {
            "name": "score_positive",
            "passed": question.full_score > 0,
            "detail": f"{question.full_score} 分",
        }
    )

    # 内容完整性审计：漏公式 / 漏选项 / 漏图 / 题图绑定
    from app.modules.exam.audit import audit_question_record

    audit = await audit_question_record(session, question)
    by_code: dict[str, list[dict[str, Any]]] = {}
    for item in audit["issues"]:
        by_code.setdefault(item["code"], []).append(item)

    def _errors(codes: tuple[str, ...]) -> list[dict[str, Any]]:
        return [i for code in codes for i in by_code.get(code, []) if i["severity"] == "error"]

    for name, codes, ok_text in (
        ("formula_integrity", ("MISSING_FORMULA",), "未发现漏公式"),
        ("options_complete", ("MISSING_OPTIONS",), "选项完整"),
        ("figure_binding", ("MISSING_FIGURE", "FIGURE_BINDING"), "图文引用与绑定一致"),
    ):
        errors = _errors(codes)
        related = [i for code in codes for i in by_code.get(code, [])]
        checks.append(
            {
                "name": name,
                "passed": not errors,
                "detail": "；".join(i["message"] for i in related[:3]) if related else ok_text,
                "warnings": len(related) - len(errors),
            }
        )

    return {
        "question_id": question.id,
        "passed": all(c["passed"] for c in checks),
        "checks": checks,
        "issues": audit["issues"],
        "issue_counts": audit["counts"],
        "audit": {"passed": audit["passed"], "error_count": audit["error_count"], "warning_count": audit["warning_count"]},
    }


async def review_question(
    session: AsyncSession, question_id: str, req: ReviewRequest
) -> tuple[Question, dict[str, Any]]:
    """教师审题：通过 → reviewed（可组卷）；退回 → rejected。每次审题都留痕。"""

    question = await get_question(session, question_id)
    if req.conclusion not in ("pass", "reject"):
        raise AppError(ErrorCode.PARAM_MISSING, "审题结论只能是 pass 或 reject")

    if req.stem is not None:
        question.stem = req.stem.strip()
    if req.answer is not None:
        question.answer = req.answer.strip()
    if req.analysis is not None:
        question.analysis = req.analysis
    if req.full_score is not None:
        question.full_score = req.full_score
    if req.difficulty is not None:
        question.difficulty = req.difficulty
    if req.options is not None:
        question.options = json.dumps([o.model_dump() for o in req.options], ensure_ascii=False)

    if req.conclusion == "pass" and not question.answer.strip():
        raise AppError(
            ErrorCode.PARAM_MISSING,
            "审题通过前必须补齐答案（只有题干、答案待补的草稿不能进卷）",
        )
    question.status = "reviewed" if req.conclusion == "pass" else "rejected"
    question.reviewed_by = req.reviewer
    question.reviewed_at = datetime.now(timezone.utc)

    review = QuestionReview(
        id=uuid.uuid4().hex,
        question_id=question.id,
        reviewer=req.reviewer,
        conclusion=req.conclusion,
        comment=req.comment,
    )
    session.add(review)
    await session.commit()
    await session.refresh(question)

    return question, {
        "id": review.id,
        "question_id": review.question_id,
        "reviewer": review.reviewer,
        "conclusion": review.conclusion,
        "comment": review.comment,
        "created_at": review.created_at.isoformat() if review.created_at else "",
    }


# ---------- 组卷 ----------

async def _select_questions(
    session: AsyncSession,
    *,
    subject: str,
    question_type: str,
    count: int,
    difficulty_ratio: dict[str, float],
    knowledge_points: list[str],
) -> tuple[list[Question], int, list[dict[str, Any]]]:
    """按题型抽题（只用已审题）。

    难度配比是**尽量满足**：先按比例分配到各难度，某难度题不够时从其他难度补齐，
    实际分布写在 `difficulty_actual` 里；题型题数不够才算配比不达成。
    """

    rows = await list_questions(
        session,
        subject=subject,
        question_type=question_type,
        status="reviewed",
        limit=200,
    )
    if knowledge_points:
        rows = [r for r in rows if r.knowledge_point in knowledge_points]
    if not rows:
        return [], count, []

    deviation: list[dict[str, Any]] = []
    if not difficulty_ratio:
        picked = _round_robin(rows, count)
        return picked, count - len(picked), deviation

    quotas = allocate(count, difficulty_ratio)
    picked: list[Question] = []
    for difficulty, quota in quotas.items():
        bucket = [r for r in rows if r.difficulty == difficulty]
        picked.extend(_round_robin(bucket, quota))

    if len(picked) < count:
        used = {q.id for q in picked}
        rest = [r for r in rows if r.id not in used]
        extra = _round_robin(rest, count - len(picked))
        if extra:
            deviation.append(
                {
                    "question_type": question_type,
                    "filled_by_other_difficulty": len(extra),
                    "difficulty_counts": {
                        d: sum(1 for q in picked + extra if q.difficulty == d)
                        for d in {q.difficulty for q in picked + extra}
                    },
                }
            )
        picked.extend(extra)

    picked = picked[:count]
    return picked, count - len(picked), deviation


async def compose_paper(session: AsyncSession, req: ComposeRequest) -> Paper:
    """按配比组卷：只从已审题里抽；配比不足直接报 40002，不凑数。"""

    for item in req.blueprint.items:
        if item.question_type not in QUESTION_TYPES:
            raise AppError(
                ErrorCode.PARAM_MISSING,
                f"未知题型：{item.question_type}（可选 {', '.join(QUESTION_TYPES)}）",
            )

    picked: list[Question] = []
    scores: list[float] = []
    shortfalls: list[dict[str, Any]] = []
    deviations: list[dict[str, Any]] = []
    for item in req.blueprint.items:
        chosen, short, deviation = await _select_questions(
            session,
            subject=req.subject,
            question_type=item.question_type,
            count=item.count,
            difficulty_ratio=req.blueprint.difficulty_ratio,
            knowledge_points=req.blueprint.knowledge_points,
        )
        picked.extend(chosen)
        scores.extend([item.score] * len(chosen))
        deviations.extend(deviation)
        if short > 0:
            shortfalls.append(
                {
                    "question_type": item.question_type,
                    "requested": item.count,
                    "selected": len(chosen),
                    "shortfall": short,
                }
            )

    if shortfalls:
        raise AppError(
            ErrorCode.RATIO_UNMET,
            "题库可用题目不足，配比未达成",
            data={"shortfall": shortfalls},
        )

    paper = Paper(
        id=uuid.uuid4().hex,
        title=req.title,
        subject=req.subject,
        status="draft",
        blueprint=json.dumps(req.blueprint.model_dump(), ensure_ascii=False),
        total_score=sum(scores),
        created_by=req.created_by,
    )
    session.add(paper)
    for index, (question, score) in enumerate(zip(picked, scores), start=1):
        session.add(
            PaperItem(
                paper_id=paper.id, question_id=question.id, item_no=index, score=score
            )
        )
    await session.commit()
    await session.refresh(paper)
    return paper


async def get_paper(session: AsyncSession, paper_id: str) -> Paper:
    paper = await session.get(Paper, paper_id)
    if paper is None:
        raise AppError(ErrorCode.NOT_FOUND, f"试卷不存在：{paper_id}", http_status=404)
    return paper


async def get_paper_items(session: AsyncSession, paper_id: str) -> list[PaperItem]:
    stmt = (
        select(PaperItem)
        .where(PaperItem.paper_id == paper_id)
        .order_by(PaperItem.item_no)
    )
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def paper_payload(session: AsyncSession, paper: Paper) -> dict[str, Any]:
    items = await get_paper_items(session, paper.id)
    rows = []
    actual: dict[str, int] = {}
    for item in items:
        question = await session.get(Question, item.question_id)
        if question is None:
            continue
        actual[question.difficulty] = actual.get(question.difficulty, 0) + 1
        rows.append(
            {
                "item_no": item.item_no,
                "question_id": question.id,
                "score": item.score,
                "question_type": question.question_type,
                "difficulty": question.difficulty,
                "knowledge_point": question.knowledge_point,
                "stem": question.stem,
            }
        )
    target: dict[str, float] = {}
    try:
        blueprint = json.loads(paper.blueprint or "{}")
        target = blueprint.get("difficulty_ratio", {}) or {}
    except json.JSONDecodeError:
        target = {}
    return {
        "id": paper.id,
        "title": paper.title,
        "subject": paper.subject,
        "status": paper.status,
        "total_score": paper.total_score,
        "items": rows,
        "difficulty_actual": actual,
        "difficulty_target": target,
        "created_at": paper.created_at.isoformat() if paper.created_at else "",
    }


# ---------- 导出 ----------

def _export_docx(paper: Paper, rows: list[tuple[PaperItem, Question]], *, include_answers: bool) -> Path:
    from docx import Document
    from docx.shared import Pt

    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = "宋体"
    style.font.size = Pt(10.5)

    title = doc.add_paragraph()
    title.alignment = 1
    run = title.add_run(paper.title)
    run.bold = True
    run.font.size = Pt(16)

    info = doc.add_paragraph()
    info.alignment = 1
    info.add_run(f"满分 {paper.total_score:g} 分　　共 {len(rows)} 题").font.size = Pt(10.5)

    for item, question in rows:
        line = doc.add_paragraph()
        line.add_run(f"{item.item_no}.（{item.score:g} 分）{question.stem}")
        for option in json.loads(question.options or "[]"):
            doc.add_paragraph(f"　{option.get('key', '')}. {option.get('text', '')}")

    if include_answers:
        doc.add_page_break()
        head = doc.add_paragraph()
        head.add_run("参考答案与解析").bold = True
        for item, question in rows:
            doc.add_paragraph(f"{item.item_no}. 答案：{question.answer}")
            if question.analysis:
                doc.add_paragraph(f"　解析：{question.analysis}")

    path = export_dir() / f"{paper.id}.docx"
    doc.save(path)
    return path


def _export_md(paper: Paper, rows: list[tuple[PaperItem, Question]], *, include_answers: bool) -> Path:
    lines = [f"# {paper.title}", "", f"满分 {paper.total_score:g} 分　共 {len(rows)} 题", ""]
    for item, question in rows:
        lines.append(f"{item.item_no}.（{item.score:g} 分）{question.stem}")
        for option in json.loads(question.options or "[]"):
            lines.append(f"　{option.get('key', '')}. {option.get('text', '')}")
        lines.append("")
    if include_answers:
        lines.append("## 参考答案与解析")
        lines.append("")
        for item, question in rows:
            lines.append(f"{item.item_no}. 答案：{question.answer}")
            if question.analysis:
                lines.append(f"　解析：{question.analysis}")
            lines.append("")

    path = export_dir() / f"{paper.id}.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


async def export_paper(
    session: AsyncSession, paper_id: str, *, fmt: str = "docx", include_answers: bool = False
) -> dict[str, Any]:
    """导出试卷（docx / md）；导出一律留痕。"""

    paper = await get_paper(session, paper_id)
    items = await get_paper_items(session, paper_id)
    rows: list[tuple[PaperItem, Question]] = []
    for item in items:
        question = await session.get(Question, item.question_id)
        if question is not None:
            rows.append((item, question))

    if fmt == "docx":
        path = _export_docx(paper, rows, include_answers=include_answers)
    elif fmt == "md":
        path = _export_md(paper, rows, include_answers=include_answers)
    else:
        raise AppError(
            ErrorCode.PARAM_MISSING,
            f"暂不支持的导出格式：{fmt}（当前支持 docx、md；pdf 需要外部转换器）",
        )

    record = PaperExport(
        id=uuid.uuid4().hex,
        paper_id=paper.id,
        fmt=fmt,
        filename=path.name,
        include_answers=1 if include_answers else 0,
    )
    session.add(record)
    paper.status = "exported"
    await session.commit()

    return {
        "paper_id": paper.id,
        "format": fmt,
        "filename": path.name,
        "download_url": f"/api/v1/exports/{path.name}",
        "include_answers": include_answers,
    }



# ---------- 题库图片资产与题库矩阵 ----------

async def question_images(session: AsyncSession, question_id: str) -> list[dict[str, Any]]:
    """取一道题关联的全部原图资产（保留原尺寸与原格式）。"""

    from app.modules.exam.images import image_filename, question_image_payload
    from app.modules.exam.models import QuestionImage

    rows = (
        await session.execute(
            select(QuestionImage)
            .where(QuestionImage.question_id == question_id)
            .order_by(QuestionImage.page_no, QuestionImage.xref)
        )
    ).scalars().all()
    result = []
    for row in rows:
        payload = question_image_payload(row)
        payload["filename"] = image_filename(row)
        result.append(payload)
    return result


async def question_image_file(session: AsyncSession, image_id: str) -> tuple[Path, str]:
    """按 id 取原图文件路径与下载文件名。"""

    from app.modules.exam.images import image_dir, image_filename
    from app.modules.exam.models import QuestionImage

    row = await session.get(QuestionImage, image_id)
    if row is None or not row.rel_path:
        raise AppError(ErrorCode.NOT_FOUND, f"图片不存在：{image_id}")
    path = image_dir() / Path(row.rel_path).name
    if not path.exists():
        raise AppError(ErrorCode.NOT_FOUND, f"图片文件缺失：{image_id}")
    return path, image_filename(row)


async def question_matrix(session: AsyncSession) -> dict[str, Any]:
    """题库矩阵统计：学科 × 题型 × 难度 × 知识点，供组卷直查（零模型调用）。"""

    by_subject = (
        await session.execute(
            select(Question.subject, func.count(Question.id)).group_by(Question.subject)
        )
    ).all()
    by_type = (
        await session.execute(
            select(Question.question_type, func.count(Question.id)).group_by(Question.question_type)
        )
    ).all()
    by_difficulty = (
        await session.execute(
            select(Question.difficulty, func.count(Question.id)).group_by(Question.difficulty)
        )
    ).all()
    by_status = (
        await session.execute(
            select(Question.status, func.count(Question.id)).group_by(Question.status)
        )
    ).all()
    by_knowledge = (
        await session.execute(
            select(Question.subject, Question.knowledge_point, func.count(Question.id))
            .where(Question.knowledge_point != "")
            .group_by(Question.subject, Question.knowledge_point)
        )
    ).all()
    with_images = (
        await session.execute(
            select(func.count(Question.id)).where(Question.image_paths != "")
        )
    ).scalar() or 0
    total = (
        await session.execute(select(func.count(Question.id)))
    ).scalar() or 0
    return {
        "total": total,
        "with_images": with_images,
        "by_subject": {str(k): int(v) for k, v in by_subject},
        "by_type": {str(k): int(v) for k, v in by_type},
        "by_difficulty": {str(k): int(v) for k, v in by_difficulty},
        "by_status": {str(k): int(v) for k, v in by_status},
        "by_knowledge": [
            {"subject": s, "knowledge_point": k, "count": int(c)}
            for s, k, c in by_knowledge
        ],
    }
