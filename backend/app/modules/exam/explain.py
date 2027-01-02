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
from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.modules.ai.service import ai_call, make_orchestrator
from app.modules.figure import engine
from app.modules.figure.schemas import FIGURE_INTENT_SCHEMA, FigureIntentModel

#: 解析用的提示词版本
PROMPT_VERSION = "question-explain@v1"
DIAGRAM_PROMPT_VERSION = "question-diagram@v1"

EXPLAIN_TOOL_VERSION = "explain@1.0.0"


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


async def generate_diagram(
    session: AsyncSession,
    question: Any,
    explanation: ExplainModel,
    *,
    user_id: str = "dev",
) -> dict[str, Any]:
    """模型生成图形规格 → 确定性校验/计算。返回 ``{figure, spec, problems}``。"""

    stem, options = _parse_question(question)
    subject = str(getattr(question, "subject", "") or "")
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
        return {"figure": None, "spec": None, "problems": [f"模型不可用：{exc.message}"]}

    spec = result.data.model_dump(exclude_none=True, by_alias=True)
    spec = {k: v for k, v in spec.items() if v not in ([], "", None, {})}
    spec.setdefault("kind", "diagram")
    if spec.get("kind") != "diagram":
        # 解析配图只接受 diagram；模型给了别的类型就不硬用
        return {"figure": None, "spec": None, "problems": [f"图形种类不是 diagram：{spec.get('kind')}"]}
    if not any(spec.get(key) for key in ("points", "segments", "polygons", "circles", "arrows", "ellipses", "polylines", "fulcrums")):
        return {"figure": None, "spec": None, "problems": ["模型没有给出可用的图形对象"]}

    spec = engine.complete_axes(spec)
    # 自动视窗按数据外扩 12%，避免图形与文字贴着边框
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
        return {"figure": None, "spec": None, "problems": problems}
    return {
        "figure": {"spec": spec, "computed": engine.build_figure(spec)},
        "spec": spec,
        "problems": [],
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
    if diagram["figure"] is None:
        payload["degraded"] = True
        payload["reason"] = "配图未通过校验，已去掉图：" + "；".join(diagram["problems"][:5])
    return payload
