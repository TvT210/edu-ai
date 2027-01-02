"""题目解析服务：题干 → 结构化讲解 + 自动配图（figure-spec@2.0 文字转图）。

两步走，各走一次结构化输出：
1. 讲解：模型给出答案、解题思路、分步推导、易错点、知识点；
2. 配图：模型给出 ``kind=diagram`` 的图形规格（受力/轨道/装置示意），
   交给 ``figure.engine`` 做确定性校验与计算，**校验不过就去掉图并如实说明**，
   绝不返回没有依据的图。

讲解与配图分离的好处：讲解不受图元表达能力限制；配图失败也不影响讲解可用。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.modules.ai.service import ai_call, make_orchestrator
from app.modules.figure import engine, templates
from app.modules.figure.schemas import FIGURE_INTENT_SCHEMA, FigureIntentModel
from edagent.tools.figure_vision import analyze_line_art

#: 解析用的提示词版本
PROMPT_VERSION = "question-explain@v1"
DIAGRAM_PROMPT_VERSION = "question-diagram@v1"
OVERLAY_PROMPT_VERSION = "question-overlay@v1"

EXPLAIN_TOOL_VERSION = "explain@1.1.0"


class ExplainStep(BaseModel):
    """讲解的一步。"""

    title: str = ""
    content: str = ""


class ExplainModel(BaseModel):
    """模型给出的讲解结构。"""

    answer: str = ""
    summary: str = ""
    steps: list[ExplainStep] = Field(default_factory=list)
    pitfalls: list[str] = Field(default_factory=list)
    knowledge: list[str] = Field(default_factory=list)


#: 讲解的结构化输出 schema（扁平、无 $defs，方便各家模型照抄）
EXPLAIN_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "answer": {
            "type": "string",
            "description": "最终答案：选择题只写选项字母（如 C）；填空题写结果；解答题写结论",
        },
        "summary": {"type": "string", "description": "解题思路，2~3 句话"},
        "steps": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "title": {"type": "string"},
                    "content": {"type": "string"},
                },
                "required": ["title", "content"],
            },
        },
        "pitfalls": {"type": "array", "items": {"type": "string"}},
        "knowledge": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["answer", "summary", "steps"],
}


def _options_text(options: list[dict[str, Any]]) -> str:
    lines: list[str] = []
    for item in options:
        key = str(item.get("key") or "").strip()
        text = str(item.get("text") or "").strip()
        if key or text:
            lines.append(f"{key}. {text}")
    return "\n".join(lines)


def build_question_text(stem: str, options: list[dict[str, Any]] | None = None) -> str:
    """把题干与选项拼成给模型的输入。"""

    parts = [str(stem or "").strip()]
    option_text = _options_text(options or [])
    if option_text:
        parts.append("选项：\n" + option_text)
    return "\n\n".join(part for part in parts if part)


EXPLAIN_SYSTEM_PROMPT = (
    "你是一位经验丰富的中学{subject}老师，正在给学生写逐题解析。只输出 JSON，不要寒暄。\n"
    "要求：\n"
    "1) answer：选择题只写正确选项字母（如 B）；填空/解答题写最终结果（≤40 字）。\n"
    "2) summary：2~3 句话点明解题思路（用什么规律/公式，为什么）。\n"
    "3) steps：3~6 步，每步 title（≤12 字）与 content（说清推导与代入，公式写成 $...$ 行内 LaTeX）。\n"
    "4) pitfalls：1~3 条易错点，必须针对本题（例如单位、方向、符号、临界条件），不要写套话。\n"
    "5) knowledge：1~3 个知识点名称。\n"
    "6) 题干公式可能在 PDF 转文本时丢失：若关键条件缺失，只依据仍可读的文字与选项做判断，"
    "并在 summary 里点明假设；不要编造题干里没有的数字；\n"
    "7) 逐项判断必须自洽：选项描述与你的推导结论一致就判为正确；绝不能出现前后矛盾"
    "（例如推导出某选项为真却判它错），steps 的结论必须与 answer 一致；\n"
    "8) 步骤标题要与该步结论一致（算的是最小值就不要叫“求最大值”，求最大/最小前先确认物理条件），"
    "数值结果要带单位并核对量级。\n"
)


DIAGRAM_SYSTEM_PROMPT = (
    "你是中学理科解题配图助手：根据题目和讲解，画一张用于讲题的物理/理科示意图。只输出 JSON，不要解释。\n"
    "图形规格规则：\n"
    "1) 一律用 kind=\"diagram\"（物理/装置/受力/轨道示意，不画坐标轴），不要给 axes；\n"
    "2) 画布安全区：所有对象与标注坐标都控制在 x∈[-8, 8]、y∈[-4.5, 4.5] 内，图形居中，不要贴边放文字；\n"
    "3) 可用图元：\n"
    "   - points：点 {id,x,y,label,token}；\n"
    "   - segments：线段 {id,from:[x,y],to:[x,y],label,token,style:solid|dashed}；\n"
    "   - polygons：多边形/物块 {id,points:[[x,y]...],label,token}；\n"
    "   - circles：圆 {id,center:[x,y],radius,label,token}；\n"
    "   - ellipses：椭圆 {id,center:[x,y],rx,ry,rotation,label,token,style}；\n"
    "   - arrows：箭头（力/速度/场/电流）{id,from,to,label,token,style}；\n"
    "   - polylines：折线（弹簧/容器轮廓/导线）{id,points:[[x,y]...],closed,label,token,style}；\n"
    "   - fulcrums：支点三角 {id,at:[x,y],size,label,token}；\n"
    "   - annotations：文字 {id,text,x,y,anchor:ne|nw|se|sw|n|s|e|w,token}；\n"
    "4) token 只能取 primary/accent/success/warning/danger/info/muted；同类 id 唯一；\n"
    "5) 标注少而准：annotations 不超过 3 条；点标签用短名称（如 A、B、O、P）；穿过中心的线段不要写 label"
    "（会与中心点标签重叠），改用 annotations 放在空白处；文字不要压在线上或互相重叠；\n"
    "6) 只画讲解真正要用的要素（主体对象 4~9 个），要有结构感：该用多边形/圆/椭圆/折线表达的实体就画出来；"
    "题目是半圆/圆弧轨道时，用 polyline 折线画出对应的半圆弧（按半圆点列采样），不要用整圆替代；"
    "（物块用多边形、轨道用圆/椭圆、容器用多边形、弹簧用折线等），不要只画一条线或几个点；"
    "同一对象只画一种表达，不要重复；\n"
    "7) annotations 的坐标也要落在与主体对象相同的范围内，不要放到图形之外；\n"
    "8) 这些图元表达不了时返回 {\"kind\":\"diagram\"}（其余数组为空），不要硬凑。\n"
)


class OverlayNote(BaseModel):
    text: str = ""
    x: float = 50.0
    y: float = 50.0
    anchor: str = "e"
    token: str = "muted"


class OverlayArrow(BaseModel):
    from_: list[float] = Field(default_factory=lambda: [50.0, 50.0], alias="from")
    to: list[float] = Field(default_factory=lambda: [60.0, 50.0])
    label: str = ""
    token: str = "danger"

    model_config = {"populate_by_name": True}


class OverlayMark(BaseModel):
    x: float = 50.0
    y: float = 50.0
    r: float = 6.0
    label: str = ""
    token: str = "warning"


class OverlayPlan(BaseModel):
    """在原图上叠加的标注层（坐标 0~100，左上原点，x 向右 y 向下）。"""

    notes: list[OverlayNote] = Field(default_factory=list)
    arrows: list[OverlayArrow] = Field(default_factory=list)
    marks: list[OverlayMark] = Field(default_factory=list)


OVERLAY_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "notes": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "text": {"type": "string"},
                    "x": {"type": "number"},
                    "y": {"type": "number"},
                    "anchor": {"type": "string", "enum": ["e", "w", "n", "s", "ne", "nw", "se", "sw"]},
                    "token": {"type": "string", "enum": ["primary", "accent", "success", "warning", "danger", "info", "muted"]},
                },
                "required": ["text", "x", "y"],
            },
        },
        "arrows": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "from": {"type": "array", "items": {"type": "number"}},
                    "to": {"type": "array", "items": {"type": "number"}},
                    "label": {"type": "string"},
                    "token": {"type": "string", "enum": ["primary", "accent", "success", "warning", "danger", "info", "muted"]},
                },
                "required": ["from", "to"],
            },
        },
        "marks": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "x": {"type": "number"},
                    "y": {"type": "number"},
                    "r": {"type": "number"},
                    "label": {"type": "string"},
                    "token": {"type": "string", "enum": ["primary", "accent", "success", "warning", "danger", "info", "muted"]},
                },
                "required": ["x", "y"],
            },
        },
    },
    "required": ["notes"],
}

OVERLAY_SYSTEM_PROMPT = (
    "你是题图标注助手。给你原题线稿的机器检测结构报告（坐标 0~100，左上角原点，x 向右、y 向下）"
    "和本题讲解，请只输出在原图上叠加的精简标注 JSON，不要重画整张图：\n"
    "1) notes：1~2 条短标注（每条 ≤ 16 字，只保留最关键的结论/公式），放在线稿空白处，不能压在线上或互相重叠。"
    "先根据结构报告里直线/圆的位置判断空白区（例如圆在右侧时，优先放上方偏左或下方）；anchor 表示文字相对坐标点的方位"
    "（'e'=文字在点右侧、'w'=左侧、'n'=上方、's'=下方）；例如 note 放右侧空白可设 anchor='e' 且 x 取空白区左边界；\n"
    "2) arrows：0~2 个箭头，from→to 指向关键点/受力/运动方向，label ≤ 8 字；\n"
    "3) marks：0~2 个圆圈高亮（x,y 为圆心，r 3~8），圈出关键点或区域；\n"
    "4) 坐标全部落在 2~98 内；结合结构报告里的直线/圆位置推算坐标（例如半圆最高点取圆的上端中点）。\n"
)


def _parse_question(question: Any) -> tuple[str, list[dict[str, Any]]]:
    options: list[dict[str, Any]] = []
    raw = getattr(question, "options", "") or ""
    if raw:
        try:
            loaded = json.loads(raw) if isinstance(raw, str) else raw
            if isinstance(loaded, list):
                options = [item for item in loaded if isinstance(item, dict)]
        except json.JSONDecodeError:
            options = []
    return str(getattr(question, "stem", "") or ""), options


async def generate_explanation(
    session: AsyncSession,
    question: Any,
    *,
    user_id: str = "dev",
) -> ExplainModel:
    """调用模型生成结构化讲解。"""

    stem, options = _parse_question(question)
    subject = str(getattr(question, "subject", "") or "")
    question_type = str(getattr(question, "question_type", "") or "")
    text = build_question_text(stem, options)
    if question_type:
        text = f"题型：{question_type}\n{text}"

    orchestrator = make_orchestrator(session, user_id=user_id)
    async with ai_call(
        session,
        task="question.explain",
        target_type="question",
        target_id=str(getattr(question, "id", "") or ""),
        user_id=user_id,
    ):
        result = await orchestrator.run_structured(
            task="question.explain",
            messages=[
                {
                    "role": "system",
                    "content": EXPLAIN_SYSTEM_PROMPT.format(subject=subject or "理科"),
                },
                {"role": "user", "content": text},
            ],
            schema=ExplainModel,
            json_schema=EXPLAIN_SCHEMA,
            prompt_version=PROMPT_VERSION,
            tool_version=EXPLAIN_TOOL_VERSION,
            max_attempts=2,
            fallback=None,
        )
    return result.data


async def _question_images(session: AsyncSession, question_id: str) -> list[Any]:
    from app.modules.exam.models import QuestionImage

    if not question_id:
        return []
    rows = await session.execute(
        select(QuestionImage)
        .where(QuestionImage.question_id == question_id)
        .order_by(QuestionImage.page_no, QuestionImage.xref)
    )
    return list(rows.scalars())


def _image_path(row: Any) -> Path | None:
    from app.modules.exam.images import image_dir

    if not getattr(row, "rel_path", ""):
        return None
    path = image_dir() / Path(row.rel_path).name
    return path if path.exists() else None


def _sanitize_overlay(plan: OverlayPlan) -> OverlayPlan:
    def clamp(v: float) -> float:
        return round(min(max(float(v), 2.0), 98.0), 2)

    anchors = {"e", "w", "n", "s", "ne", "nw", "se", "sw"}
    tokens = set(engine.TOKENS)
    notes = [
        OverlayNote(
            text=n.text.strip()[:40],
            x=clamp(n.x),
            y=clamp(n.y),
            anchor=n.anchor if n.anchor in anchors else "e",
            token=n.token if n.token in tokens else "muted",
        )
        for n in plan.notes
        if n.text.strip()
    ]
    arrows = []
    for a in plan.arrows:
        if len(a.from_) < 2 or len(a.to) < 2:
            continue
        frm = [clamp(a.from_[0]), clamp(a.from_[1])]
        to = [clamp(a.to[0]), clamp(a.to[1])]
        if abs(frm[0] - to[0]) < 1.5 and abs(frm[1] - to[1]) < 1.5:
            continue
        arrows.append(
            OverlayArrow(
                **{"from": frm},
                to=to,
                label=a.label.strip()[:16],
                token=a.token if a.token in tokens else "danger",
            )
        )
    marks = [
        OverlayMark(
            x=clamp(m.x),
            y=clamp(m.y),
            r=round(min(max(float(m.r), 3.0), 8.0), 2),
            label=m.label.strip()[:12],
            token=m.token if m.token in tokens else "warning",
        )
        for m in plan.marks
    ]
    return OverlayPlan(notes=notes[:2], arrows=arrows[:2], marks=marks[:2])


async def generate_overlay(
    session: AsyncSession,
    question: Any,
    explanation: ExplainModel,
    image_row: Any,
    *,
    user_id: str = "dev",
) -> dict[str, Any] | None:
    """有原图时的「原图精准叠加」：CV 结构摘要 + 模型标注 → 0~100 归一化叠加层。"""

    path = _image_path(image_row)
    if path is None:
        return None
    try:
        vision = analyze_line_art(path.read_bytes())
    except Exception:  # noqa: BLE001
        vision = {"summary": "", "available": False}
    if not vision.get("summary"):
        return None

    stem, options = _parse_question(question)
    steps_text = "\n".join(f"{i + 1}. {s.title}：{s.content}" for i, s in enumerate(explanation.steps[:4]))
    user_content = (
        f"【原图结构报告】{vision['summary']}\n\n"
        f"【题目】\n{build_question_text(stem, options)}\n\n"
        f"【解析】\n答案：{explanation.answer}\n思路：{explanation.summary}\n{steps_text}"
    )
    orchestrator = make_orchestrator(session, user_id=user_id)
    try:
        async with ai_call(
            session,
            task="question.overlay",
            target_type="question",
            target_id=str(getattr(question, "id", "") or ""),
            user_id=user_id,
        ):
            result = await orchestrator.run_structured(
                task="question.overlay",
                messages=[
                    {"role": "system", "content": OVERLAY_SYSTEM_PROMPT},
                    {"role": "user", "content": user_content},
                ],
                schema=OverlayPlan,
                json_schema=OVERLAY_SCHEMA,
                prompt_version=OVERLAY_PROMPT_VERSION,
                tool_version="overlay@1.0.0",
                max_attempts=2,
                fallback=None,
            )
    except AppError:
        return None

    plan = _sanitize_overlay(result.data)
    if not (plan.notes or plan.arrows or plan.marks):
        return None
    spec = {
        "kind": "overlay",
        "canvas": [100, 100],
        "notes": [n.model_dump() for n in plan.notes],
        "arrows": [a.model_dump(by_alias=True) for a in plan.arrows],
        "marks": [m.model_dump() for m in plan.marks],
    }
    return {
        "mode": "overlay",
        "image": {
            "id": image_row.id,
            "url": f"/api/v1/question-images/{image_row.id}/raw",
            "width": image_row.width,
            "height": image_row.height,
        },
        "spec": spec,
        "layer": spec,
        "vision_summary": vision.get("summary", ""),
    }


async def generate_diagram(
    session: AsyncSession,
    question: Any,
    explanation: ExplainModel,
    *,
    user_id: str = "dev",
) -> dict[str, Any]:
    """配图总入口：模板精确重构（首选）→ 原图叠加（有原图）→ 模型自由生成（兜底）。"""

    stem, options = _parse_question(question)
    subject = str(getattr(question, "subject", "") or "")

    # 1) 模板精确重构（首选）：按题型用确定性几何重画，几何结构与原题图一致；
    #    有原图时仍保留原图（前端/卡片并排展示），避免位图直接改图造成错位。
    template_name = templates.select_template(stem)
    if template_name:
        spec = engine.complete_axes(templates.build_template(template_name))
        problems = engine.validate_figure(spec)
        if not problems:
            return {
                "figure": {
                    "spec": spec,
                    "computed": engine.build_figure(spec),
                    "mode": f"template:{template_name}",
                    "template": template_name,
                },
                "spec": spec,
                "problems": [],
                "mode": f"template:{template_name}",
            }
        template_problem = "；".join(problems[:3])
    else:
        template_problem = ""

    # 2) 没命中模板但有原图 → 在原图上做「精确叠加标注」（CV 结构摘要 + 模型定位）
    images = await _question_images(session, str(getattr(question, "id", "") or ""))
    if images:
        overlay = await generate_overlay(session, question, explanation, images[0], user_id=user_id)
        if overlay is not None:
            return {"figure": overlay, "spec": overlay["spec"], "problems": [], "mode": "overlay"}

    # 4) 无原图/无模板 → 模型自由生成（兜底）
    user_content = build_question_text(stem, options)
    steps_text = "\n".join(f"{i + 1}. {s.title}：{s.content}" for i, s in enumerate(explanation.steps))
    user_content += (
        f"\n\n【解析】\n答案：{explanation.answer}\n思路：{explanation.summary}\n{steps_text}"
    )
    orchestrator = make_orchestrator(session, user_id=user_id)
    try:
        async with ai_call(
            session,
            task="question.diagram",
            target_type="question",
            target_id=str(getattr(question, "id", "") or ""),
            user_id=user_id,
        ):
            result = await orchestrator.run_structured(
                task="question.diagram",
                messages=[
                    {
                        "role": "system",
                        "content": DIAGRAM_SYSTEM_PROMPT + f"学科：{subject or '物理'}。",
                    },
                    {"role": "user", "content": user_content},
                ],
                schema=FigureIntentModel,
                json_schema=FIGURE_INTENT_SCHEMA,
                prompt_version=DIAGRAM_PROMPT_VERSION,
                tool_version=engine.TOOL_VERSION,
                max_attempts=2,
                fallback=None,
            )
    except AppError as exc:
        problems = [f"模型不可用：{exc.message}"]
        if template_problem:
            problems.append(f"模板校验未通过：{template_problem}")
        return {"figure": None, "spec": None, "problems": problems, "mode": "llm"}

    spec = result.data.model_dump(exclude_none=True, by_alias=True)
    spec = {k: v for k, v in spec.items() if v not in ([], "", None, {})}
    spec.setdefault("kind", "diagram")
    if spec.get("kind") != "diagram":
        return {"figure": None, "spec": None, "problems": [f"图形种类不是 diagram：{spec.get('kind')}"], "mode": "llm"}
    if not any(spec.get(key) for key in ("points", "segments", "polygons", "circles", "arrows", "ellipses", "polylines", "fulcrums")):
        return {"figure": None, "spec": None, "problems": ["模型没有给出可用的图形对象"], "mode": "llm"}

    spec = engine.complete_axes(spec)
    axes = spec.get("axes") or {}
    for key in ("x", "y"):
        axis = axes.get(key) or {}
        low, high = axis.get("min"), axis.get("max")
        if isinstance(low, (int, float)) and isinstance(high, (int, float)) and high > low:
            pad = (high - low) * 0.12
            axis["min"] = low - pad
            axis["max"] = high + pad
    problems = engine.validate_figure(spec)
    if problems:
        return {"figure": None, "spec": None, "problems": problems, "mode": "llm"}
    return {
        "figure": {"spec": spec, "computed": engine.build_figure(spec), "mode": "llm"},
        "spec": spec,
        "problems": [],
        "mode": "llm",
    }


async def explain_question(
    session: AsyncSession,
    question: Any,
    *,
    user_id: str = "dev",
    with_figure: bool = True,
) -> dict[str, Any]:
    """完整解析：讲解 + 配图（可选）。"""

    explanation = await generate_explanation(session, question, user_id=user_id)
    payload: dict[str, Any] = {
        "question_id": str(getattr(question, "id", "") or ""),
        "subject": str(getattr(question, "subject", "") or ""),
        "answer": explanation.answer,
        "summary": explanation.summary,
        "steps": [step.model_dump() for step in explanation.steps],
        "pitfalls": list(explanation.pitfalls),
        "knowledge": list(explanation.knowledge),
        "figure": None,
        "figure_spec": None,
        "figure_problems": [],
        "degraded": False,
        "reason": "",
        "tool_version": f"{EXPLAIN_TOOL_VERSION}+{engine.TOOL_VERSION}",
        "prompt_version": PROMPT_VERSION,
    }
    if not with_figure:
        payload["degraded"] = True
        payload["reason"] = "本次请求未开启配图"
        return payload

    diagram = await generate_diagram(session, question, explanation, user_id=user_id)
    payload["figure"] = diagram["figure"]
    payload["figure_spec"] = diagram["spec"]
    payload["figure_problems"] = diagram["problems"]
    payload["figure_mode"] = str((diagram.get("figure") or {}).get("mode") or diagram.get("mode") or "")
    if payload["figure"] and payload["figure"].get("overlay"):
        payload["figure_overlay"] = payload["figure"]["overlay"]
    if diagram["figure"] is None:
        payload["degraded"] = True
        payload["reason"] = "配图未通过校验，已去掉图：" + "；".join(diagram["problems"][:5])
    return payload
