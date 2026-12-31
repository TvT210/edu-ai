"""虚拟外教域：难度分级、请求/响应模型、模型结构化输出 Schema。"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

MAX_TURNS = 20
TURNS_PER_TOPIC = 3

# ---------- 难度分级（确定性配置，不交给模型拍板） ----------

LEVELS: dict[str, dict[str, Any]] = {
    "basic": {
        "name": "基础",
        "description": "初中核心词汇，短句为主，纠错宽松",
        "vocab": "初中核心词汇",
        "max_sentence_words": 12,
        "strictness": "lenient",
        "followup_depth": 1,
        "topics": ["自我介绍", "家庭与朋友", "日常作息", "爱好与运动"],
    },
    "zhongkao": {
        "name": "中考",
        "description": "中考常见话题与句型，纠错适中",
        "vocab": "中考词汇",
        "max_sentence_words": 18,
        "strictness": "normal",
        "followup_depth": 2,
        "topics": ["校园生活", "旅行与交通", "健康与饮食", "节日与文化"],
    },
    "gaokao": {
        "name": "高考",
        "description": "高考话题与长句表达，纠错严格",
        "vocab": "高考词汇",
        "max_sentence_words": 28,
        "strictness": "strict",
        "followup_depth": 3,
        "topics": ["科技与生活", "环境保护", "社会热点", "未来规划"],
    },
}

LEVEL_ORDER = ["basic", "zhongkao", "gaokao"]

ERROR_TYPES = ["grammar", "vocabulary", "word_order", "pronunciation"]
SEVERITIES = ["must", "suggest", "minor"]


# ---------- 请求 ----------

class CreateSessionRequest(BaseModel):
    subject: str = Field(default="english", max_length=32)
    level: str = Field(default="basic")
    voice_id: str | None = None


class TurnRequest(BaseModel):
    text: str = Field(default="", max_length=1000)
    audio_ref: str = Field(default="", max_length=255)


class VoiceRequest(BaseModel):
    voice_id: str = Field(min_length=1, max_length=64)


class LevelRequest(BaseModel):
    level: str = Field(min_length=1, max_length=32)


# ---------- 响应 ----------

class CorrectionOut(BaseModel):
    original: str
    corrected: str
    error_type: str
    severity: str
    note: str = ""


class TurnOut(BaseModel):
    session_id: str
    turn_idx: int
    reply: str
    corrections: list[CorrectionOut] = Field(default_factory=list)
    topic: str
    topic_index: int
    level: str
    voice_id: str
    audio_ref: str | None = None
    degraded: bool = False
    degrade_reason: str = ""
    guard: str = ""  # 命中边界守卫时的说明（学科问题/超长/拦截）
    tts_tool_version: str = ""


class SessionOut(BaseModel):
    id: str
    subject: str
    level: str
    level_name: str
    voice_id: str
    topic: str
    topic_index: int
    topics: list[str]
    turns_count: int
    max_turns: int
    status: str


# ---------- 模型结构化输出 ----------

TURN_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "reply": {
            "type": "string",
            "description": "外教的英文回复：先自然回应，纠错放最后；长度不超过学生输入的两倍",
        },
        "corrections": {
            "type": "array",
            "description": "对学生本轮表达的语言纠错；没有错误时为空数组；只纠正会影响理解或明显语法错误",
            "items": {
                "type": "object",
                "properties": {
                    "original": {"type": "string"},
                    "corrected": {"type": "string"},
                    "error_type": {"type": "string", "enum": ERROR_TYPES},
                    "severity": {"type": "string", "enum": SEVERITIES},
                    "note": {"type": "string", "description": "一句中文说明"},
                },
                "required": ["original", "corrected", "error_type", "severity", "note"],
            },
        },
        "follow_up": {
            "type": "string",
            "description": "一句自然的追问，把对话接下去（自然交流的关键）",
        },
        "topic_done": {"type": "boolean", "description": "当前话题是否已聊够，可以进入下一个"},
        "encourage": {"type": "string", "description": "一句简短鼓励（中文）"},
    },
    "required": ["reply", "corrections", "follow_up", "topic_done", "encourage"],
}


class CorrectionModel(BaseModel):
    original: str = ""
    corrected: str = ""
    error_type: str = "grammar"
    severity: str = "suggest"
    note: str = ""


class TurnModel(BaseModel):
    """外教一轮输出的结构化校验模型。"""

    reply: str = ""
    corrections: list[CorrectionModel] = Field(default_factory=list)
    follow_up: str = ""
    topic_done: bool = False
    encourage: str = ""
