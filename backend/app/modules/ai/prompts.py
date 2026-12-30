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
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError, ErrorCode

PLACEHOLDER_RE = re.compile(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}")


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
        version="tutor-turn@v1",
        system=(
            "你是中学英语口语陪练外教。"
            "难度档位：{{level_name}}（{{vocab}}，每句不超过 {{max_sentence_words}} 个词，"
            "纠错严格度 {{strictness}}）。"
            "当前话题：{{topic}}。"
            "只做语言陪练：纠正表达、追问、推进话题；不给学科结论，不回答学科题目。"
            "回复用英文，纠错说明用中文。输出严格遵循给定 JSON 结构。"
        ),
        user="{{history}}{{question}}",
        owner="A",
        tool_version="guard@1.0.0",
    ),
    "questions.generate": PromptTemplate(
        name="questions.generate",
        version="question-generate@v1",
        system=(
            "你是中学{{subject}}命题助手。按知识点「{{knowledge_point}}」、"
            "题型「{{question_type}}」、难度「{{difficulty}}」出 {{count}} 道题。"
            "题干简洁准确；选择题的答案必须与选项编号一致（多选用逗号分隔编号）；"
            "解析写清关键步骤，不要超纲。输出严格遵循给定 JSON 结构。"
        ),
        user="请出 {{count}} 道题，覆盖不同考法，避免与常见例题雷同。",
        owner="A",
        tool_version="question-generate@v1+dedup@1.0.0",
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
    """取模板：优先用库里的版本（可被 A 覆盖），否则回落到内置模板。"""

    from app.modules.ai.models import PromptTemplateRow

    stmt = select(PromptTemplateRow).where(PromptTemplateRow.name == name)
    if version:
        stmt = stmt.where(PromptTemplateRow.version == version)
    result = await session.execute(stmt.order_by(PromptTemplateRow.created_at.desc()))
    row = result.scalars().first()
    if row is not None:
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
                id=f"{template.name}:{template.version}"[:32],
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
