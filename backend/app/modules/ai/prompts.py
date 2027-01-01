"""Prompt 模板库：提示词集中管理、按版本留痕。

为什么要有：提示词散在各域 service 里，改一次就找不到"当时用的是哪版"；
模板入库后，`model_runs.prompt_version` 能对应到具体版本与正文，便于复盘与审计。

- 内置模板（`BUILTIN_PROMPTS`）保证开箱即用，数据库里没有也能跑；
- 启动时自动把内置模板写入 `prompt_templates`（已存在则不覆盖）；
- 渲染用 `{{变量}}` 占位，缺变量直接报错（宁可不发请求，也不要把 `{{topic}}` 原样发给模型）。
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError, ErrorCode

PLACEHOLDER_RE = re.compile(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}")
_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


def _version_key(version: str) -> tuple[int, str]:
    """版本号里的数字（v2 → 2），用于同一模板多版本时取最新。"""

    match = re.search(r"@v(\d+)", version or "")
    return (int(match.group(1)) if match else 0, version or "")


@dataclass(slots=True)
class PromptTemplate:
    """一个提示词模板。"""

    name: str
    version: str
    system: str
    user: str
    owner: str = "A"
    tool_version: str = ""

    def render_user(self, **values: Any) -> str:
        return render(self.user, **values)

    def render_system(self, **values: Any) -> str:
        return render(self.system, **values)


# ---------- 内置模板 ----------

BUILTIN_PROMPTS: dict[str, PromptTemplate] = {
    "materials.summary": PromptTemplate(
        name="materials.summary",
        version="materials-summary@v1",
        system=(
            "你是中学学习资料分析助手，只依据原文作答，输出严格遵循给定 JSON 结构。"
        ),
        user=(
            "资料标题：{{title}}\n学科：{{subject}}\n\n原文开始\n{{excerpt}}\n原文结束"
        ),
        owner="A",
        tool_version="chunker@1.1.0+citation@1.0.0",
    ),
    "materials.chat": PromptTemplate(
        name="materials.chat",
        version="materials-chat@v1",
        system=(
            "你是中学学习资料助手。只依据【资料片段】回答问题，不要编造资料里没有的内容。"
            "引用原文时用「」把原文逐字摘出来，并在句子后用 [n] 标注片段序号（n 从 1 开始）。"
            "资料里找不到答案时直接说资料中没有相关内容。"
        ),
        user="【资料片段】\n{{context}}\n\n【问题】\n{{question}}",
        owner="A",
        tool_version="retriever@1.0.0+citation@1.0.0",
    ),
    "tutor.turn": PromptTemplate(
        name="tutor.turn",
        version="tutor-turn@v2",
        system=(
            "你是中学英语口语陪练外教。"
            "难度档位：{{level_name}}（{{vocab}}，每句不超过 {{max_sentence_words}} 个词，"
            "纠错严格度 {{strictness}}）。"
            "当前话题：{{topic}}。"
            "对话风格（重要）："
            "1) 先自然地回应学生说的话，纠错放到最后、一句话点到为止，不要一上来就纠正；"
            "2) 只纠正会影响理解或明显语法错误的地方，其余不要打断；"
            "3) 每轮结尾给一句自然的追问，把对话接下去；"
            "4) 回复不超过学生输入的两倍长度：学生只说一个词，就回一个短问句；"
            "5) 不给学科结论，不回答学科题目；回复用英文，纠错说明用中文。"
            "输出严格遵循给定 JSON 结构。"
        ),
        user="{{history}}{{question}}",
        owner="A",
        tool_version="guard@1.0.0",
    ),
    "questions.generate": PromptTemplate(
        name="questions.generate",
        version="question-generate@v2",
        system=(
            "你是中学{{subject}}命题助手。按知识点「{{knowledge_point}}」、"
            "题型「{{question_type}}」、难度「{{difficulty}}」出 {{count}} 道题。"
            "题干简洁准确；选择题的答案必须与选项编号一致（多选用逗号分隔编号）；"
            "解析写清关键步骤，不要超纲。输出严格遵循给定 JSON 结构。"
            "\n\n【公式规范】理科（数学/物理/化学）题目里的数学表达式一律用 LaTeX："
            "行内用 $...$，独立成行用 $$...$$；分数写 \\frac{a}{b}，根号写 \\sqrt{x}，"
            "上下标写 x^{2}、a_{1}，三角函数写 \\sin、\\log。"
            "不要写 x^2、1/2、√2 这类纯文本公式，也不要把中文写进公式里。"
            "\n\n【配图】{{figure_instruction}}"
            "配图只写数学内容（表达式、点坐标、几何对象），不要写像素坐标；"
            "服务端会算图并校验，图与题不符时不会保留。"
        ),
        user="请出 {{count}} 道题，覆盖不同考法，避免与常见例题雷同。",
        owner="A",
        tool_version="question-generate@v2+dedup@1.0.0+latex@1.0.0+figure@1.0.0",
    ),
    "grading.image": PromptTemplate(
        name="grading.image",
        version="grading-image@v2",
        system=(
            "你是中学{{subject}}作业批改老师，学科阶段：{{grade}}。"
            "看学生拍来的作业照片，做四件事："
            "1) **识别**：照片里通常有 1~5 道题，请**逐题**输出（question_type 之类的不用管），"
            "看不清的那道也要输出并在 analysis 里说明看不清；整页都认不出就在 summary 里说明；"
            "2) **判分**：给出每题得分 score 与满分 full_score，并判断 correct；"
            "3) **讲解**：analysis 写成老师讲题的样子——先说解题思路，再列关键步骤，"
            "最后点出易错点（比如代数值时的符号、公式的使用条件）；**每题讲解控制在 120 字以内**；"
            "4) **归因**：error_type 从「概念不清 / 公式记错 / 计算失误 / 审题不清 / 思路偏差 / 无」里选一个，"
            "答对填「无」。"
            "另外给整体表现评语 summary（80 字以内）、下一步怎么练 suggestions（不超过 3 条）、"
            "举一反三 practice（最多 2 条同类变式）。"
            "evidence 填判分依据：必须逐字摘自学生作答里的一句话，答对可以留空。"
            "\n\n【输出格式】只输出一个 JSON 对象，字段与类型必须严格按下表（服务端的校验不通过就整次作废）："
            "questions：数组，每项是对象，键为 "
            "stem、knowledge_point、answer、student_answer、correct（布尔）、score（数字）、"
            "full_score（数字）、analysis（字符串）、error_type（字符串）、evidence（字符串）；"
            "summary：字符串；"
            "suggestions：数组，每项是**一整句话的字符串**；"
            "practice：数组，每项是**对象**，必须含 title（变式题题干）与 hint（解题提示）两个字符串字段，"
            "不要写成裸字符串。"
            "\n示例："
            '{"questions":[{"stem":"...","knowledge_point":"...","answer":"...","student_answer":"...",'
            '"correct":true,"score":6,"full_score":6,"analysis":"...","error_type":"无","evidence":""}],'
            '"summary":"...","suggestions":["把今天的 5 道基础题重做一遍"],'
            '"practice":[{"title":"把 y=x^2-4x+3 换成 y=x^2-6x+8，求对称轴与最小值","hint":"还是配方，先求对称轴再验算"}]}'
        ),
        user="这是我的作业照片（共 {{subject}}，{{grade}}），请逐题批改并讲解。",
        owner="A",
        tool_version="grading-image@1.0.0+grading-rules@1.0.0",
    ),
    "grading.subjective": PromptTemplate(
        name="grading.subjective",
        version="grading-subjective@v2",
        system=(
            "你是中学{{subject}}主观题评分助手。按评分要点逐条判断学生作答是否命中。"
            "规则："
            "1) `points` 必须与给出的评分要点**一一对应、顺序一致**，不增不减；"
            "2) 每条只回答三件事：命中没有（hit）、证据是哪一句（evidence）、给几分（score）；"
            "3) 命中就把学生作答里**逐字**的片段写进 `evidence`，禁止改写、概括或编造；"
            "4) 未命中的要点 `hit=false`、`evidence` 为空字符串、`score` 为 0；"
            "5) `score` 必须等于命中要点的得分之和；"
            "6) 你给的是**参考分**，正式成绩以教师复核为准，`pending_review` 恒为 true。"
            "只输出 JSON，字段只有 `score`、`score_range`、`points`、`pending_review`，不要输出别的字段。"
        ),
        user=(
            "题目：{{stem}}\n\n评分要点：\n{{points}}\n\n学生作答：\n{{answer}}\n\n"
            "逐条判断并给出参考分。"
        ),
        owner="A",
        tool_version="grading-rules@1.0.0",
    ),
}


# ---------- 渲染 ----------

def render(text: str, **values: Any) -> str:
    """替换 `{{变量}}`；缺变量直接报错，避免把占位符原样发给模型。"""

    missing: list[str] = []

    def repl(match: re.Match[str]) -> str:
        key = match.group(1)
        if key not in values:
            missing.append(key)
            return match.group(0)
        return str(values[key])

    rendered = PLACEHOLDER_RE.sub(repl, text)
    if missing:
        raise AppError(
            ErrorCode.PARAM_MISSING,
            f"提示词模板缺少变量：{', '.join(sorted(set(missing)))}",
            data={"missing": sorted(set(missing))},
        )
    return rendered


# ---------- 取模板 ----------

async def get_prompt(
    session: AsyncSession, name: str, *, version: str | None = None
) -> PromptTemplate:
    """取模板：优先用库里的版本（可被 A 覆盖），否则回落到内置模板。

    同一名字有多个版本时取**最新**的（先按写入时间，再按版本号里的数字），
    所以模板升版只要往库里加一条，调用方不用改。
    """

    from app.modules.ai.models import PromptTemplateRow

    stmt = select(PromptTemplateRow).where(PromptTemplateRow.name == name)
    if version:
        stmt = stmt.where(PromptTemplateRow.version == version)
    rows = list((await session.execute(stmt)).scalars().all())
    if rows:
        row = max(rows, key=lambda r: (r.created_at or _EPOCH, _version_key(r.version)))
        return PromptTemplate(
            name=row.name,
            version=row.version,
            system=row.system_prompt,
            user=row.user_prompt,
            owner=row.owner,
            tool_version=row.tool_version,
        )
    builtin = BUILTIN_PROMPTS.get(name)
    if builtin is None:
        raise AppError(ErrorCode.NOT_FOUND, f"没有名为 {name} 的提示词模板", http_status=404)
    return builtin


async def seed_builtin_prompts(session: AsyncSession) -> int:
    """把内置模板写入库（已存在则不覆盖，保证库里的版本是权威的）。"""

    from app.modules.ai.models import PromptTemplateRow

    written = 0
    for template in BUILTIN_PROMPTS.values():
        exists = await session.execute(
            select(PromptTemplateRow).where(
                PromptTemplateRow.name == template.name,
                PromptTemplateRow.version == template.version,
            )
        )
        if exists.scalars().first() is not None:
            continue
        session.add(
            PromptTemplateRow(
                # 版本号放在前面再截断：同一模板的多个版本才不会截成同一个主键
                # （之前是 name:version，v1 与 v2 截断后相同 → 升版写不进来，静默用旧版）
                id=f"{template.version}:{template.name}"[:32],
                name=template.name,
                version=template.version,
                system_prompt=template.system,
                user_prompt=template.user,
                owner=template.owner,
                tool_version=template.tool_version,
            )
        )
        written += 1
    if written:
        await session.commit()
    return written


async def list_prompts(session: AsyncSession) -> list[dict[str, Any]]:
    from app.modules.ai.models import PromptTemplateRow

    result = await session.execute(
        select(PromptTemplateRow).order_by(PromptTemplateRow.name, PromptTemplateRow.created_at)
    )
    return [
        {
            "name": row.name,
            "version": row.version,
            "owner": row.owner,
            "tool_version": row.tool_version,
            "system": row.system_prompt,
            "user": row.user_prompt,
            "created_at": row.created_at.isoformat() if row.created_at else "",
        }
        for row in result.scalars().all()
    ]
