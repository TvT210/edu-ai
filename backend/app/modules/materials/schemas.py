"""资料域请求/响应模型与 AI 结构化输出 Schema。"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

# ---------- 请求 ----------

class UploadRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    subject: str = Field(default="通用", max_length=64)
    visibility: str = Field(default="private")


class AnalyzeRequest(BaseModel):
    type: str = Field(default="summarize", description="summarize | annotate | analyze")
    provider: str | None = Field(default=None, description="指定 Provider；缺省用默认")


class SearchRequest(BaseModel):
    q: str = Field(min_length=1, max_length=500)
    subject: str | None = None
    top_k: int = Field(default=5, ge=1, le=20)


class ChatRequest(BaseModel):
    """基于资料问答（流式）。"""

    question: str = Field(min_length=1, max_length=500)
    top_k: int = Field(default=5, ge=1, le=10)
    provider: str | None = None


class ShareRequest(BaseModel):
    """共享设置。范围只允许私有/班级/学科——**不提供公开到互联网的选项**。"""

    scope: str = Field(default="private", pattern="^(private|class|subject)$")
    target_id: str = Field(default="", max_length=64)


# ---------- 响应 ----------

class BlockOut(BaseModel):
    idx: int
    page: int
    text: str
    char_start: int
    char_end: int


class MaterialOut(BaseModel):
    id: str
    title: str
    subject: str
    filename: str
    size: int
    sha256: str
    visibility: str
    status: str
    created_at: str


class AnalysisOut(BaseModel):
    id: str
    material_id: str
    type: str
    provider: str
    model: str
    prompt_version: str
    tool_version: str
    status: str
    result: Any
    created_at: str


class SearchHitOut(BaseModel):
    material_id: str
    material_title: str
    block_index: int
    text: str
    score: float
    char_start: int
    char_end: int


# ---------- AI 结构化输出 Schema ----------

SUMMARY_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "summary": {"type": "string", "description": "不超过 300 字的摘要"},
        "knowledge_points": {
            "type": "array",
            "description": "涉及到的知识点",
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "summary": {"type": "string"},
                    "evidence": {
                        "type": "array",
                        "description": "支撑该结论的原文片段（必须逐字来自原文）",
                        "items": {"type": "string"},
                    },
                    "difficulty": {
                        "type": "string",
                        "enum": ["基础", "提高", "挑战"],
                    },
                },
                "required": ["name", "summary", "evidence", "difficulty"],
            },
        },
        "difficult_points": {
            "type": "array",
            "description": "疑难点",
            "items": {
                "type": "object",
                "properties": {
                    "point": {"type": "string"},
                    "reason": {"type": "string"},
                    "evidence": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["point", "reason", "evidence"],
            },
        },
        "suggestions": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["summary", "knowledge_points", "difficult_points", "suggestions"],
}

PROMPT_VERSION = "materials-summary@v1"
CHAT_PROMPT_VERSION = "materials-chat@v1"

CHAT_SYSTEM_PROMPT = (
    "你是中学学习资料助手。只依据【资料片段】回答问题，不要编造资料里没有的内容。"
    "引用原文时用「」把原文逐字摘出来，并在句子后用 [n] 标注片段序号（n 从 1 开始）。"
    "资料里找不到答案时直接说资料中没有相关内容。"
)


class KnowledgePointModel(BaseModel):
    name: str
    summary: str = ""
    evidence: list[str] = Field(default_factory=list)
    difficulty: str = "基础"


class DifficultPointModel(BaseModel):
    point: str
    reason: str = ""
    evidence: list[str] = Field(default_factory=list)


class SummaryModel(BaseModel):
    """AI 整理结果的结构化校验模型（入库前必须通过）。"""

    summary: str = ""
    knowledge_points: list[KnowledgePointModel] = Field(default_factory=list)
    difficult_points: list[DifficultPointModel] = Field(default_factory=list)
    suggestions: list[str] = Field(default_factory=list)
