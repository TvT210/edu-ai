"""组卷与题库域：请求/响应模型与 AI 出题的结构化输出 Schema。"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

QUESTION_TYPES = [
    "single_choice",
    "multi_choice",
    "fill_blank",
    "numeric",
    "expression",
    "subjective",
]
DIFFICULTIES = ["基础", "提高", "挑战"]
STATUSES = ["draft", "reviewed", "rejected"]
CHOICE_TYPES = {"single_choice", "multi_choice"}

# ---------- 请求 ----------

class OptionIn(BaseModel):
    key: str = Field(min_length=1, max_length=8)
    text: str = Field(min_length=1, max_length=500)


class QuestionCreate(BaseModel):
    """手工录入一道题（入库即待审）。

    `answer` 允许为空：切题导入的草稿本来就没有答案（真正的"必须有答案"
    由 `validate_item` 与审题环节把关）。

    `figure` 是配图规格（结构见 docs/structured/figure-spec.json）；给了就存，
    但入库前会过一遍确定性校验，图与题不符时**不存图**（宁可没图）。
    """

    subject: str = Field(default="数学", max_length=64)
    knowledge_point: str = Field(default="", max_length=128)
    question_type: str = Field(default="single_choice")
    stem: str = Field(min_length=1, max_length=2000)
    options: list[OptionIn] = Field(default_factory=list)
    answer: str = Field(default="", max_length=500)
    analysis: str = Field(default="", max_length=4000)
    full_score: float = Field(default=3.0, gt=0)
    difficulty: str = Field(default="基础")
    created_by: str = Field(default="dev", max_length=64)
    figure: dict[str, Any] | None = Field(default=None)


class GenerateRequest(BaseModel):
    """AI 出题：生成 → 自检 → 待审。

    `with_figure`：是否要求模型给题配图（函数图/几何图）；配图必须过确定性校验，
    校验不过就**不带图**，并在 rejected 里说明原因。
    """

    subject: str = Field(default="数学", max_length=64)
    knowledge_point: str = Field(default="", max_length=128)
    question_type: str = Field(default="single_choice")
    difficulty: str = Field(default="基础")
    count: int = Field(default=3, ge=1, le=10)
    provider: str | None = None
    created_by: str = Field(default="dev", max_length=64)
    with_figure: bool = False
    figure_mode: str = Field(default="auto", max_length=16)  # auto | coordinate | geometry


class ReviewRequest(BaseModel):
    """教师审题：通过 / 退回，可带修改。"""

    reviewer: str = Field(default="teacher", max_length=64)
    conclusion: str = Field(default="pass")
    comment: str = Field(default="", max_length=2000)
    stem: str | None = Field(default=None, max_length=2000)
    answer: str | None = Field(default=None, max_length=500)
    analysis: str | None = Field(default=None, max_length=4000)
    full_score: float | None = Field(default=None, gt=0)
    difficulty: str | None = None
    options: list[OptionIn] | None = None


class BlueprintItem(BaseModel):
    """一个题型的配额。"""

    question_type: str
    count: int = Field(ge=1, le=50)
    score: float = Field(default=3.0, gt=0)


class Blueprint(BaseModel):
    """组卷配比。"""

    items: list[BlueprintItem] = Field(min_length=1)
    difficulty_ratio: dict[str, float] = Field(default_factory=dict)
    knowledge_points: list[str] = Field(default_factory=list)


class ComposeRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    subject: str = Field(default="数学", max_length=64)
    blueprint: Blueprint
    created_by: str = Field(default="dev", max_length=64)


class ExportRequest(BaseModel):
    format: str = Field(default="docx")
    include_answers: bool = Field(default=False)


# ---------- 响应 ----------

class QuestionOut(BaseModel):
    id: str
    subject: str
    knowledge_point: str
    question_type: str
    stem: str
    stem_plain: str = ""
    figure: dict[str, Any] = {}
    options: list[OptionIn] = Field(default_factory=list)
    answer: str
    analysis: str
    full_score: float
    difficulty: str
    status: str
    source: str
    created_by: str
    reviewed_by: str
    tool_version: str
    created_at: str


class CheckOut(BaseModel):
    name: str
    passed: bool
    detail: str = ""


class SelfcheckOut(BaseModel):
    question_id: str
    passed: bool
    checks: list[CheckOut] = Field(default_factory=list)


class ReviewOut(BaseModel):
    question: QuestionOut
    review: dict[str, Any]


class PaperItemOut(BaseModel):
    item_no: int
    question_id: str
    score: float
    question_type: str
    difficulty: str
    knowledge_point: str
    stem: str


class PaperOut(BaseModel):
    id: str
    title: str
    subject: str
    status: str
    total_score: float
    items: list[PaperItemOut] = Field(default_factory=list)
    created_at: str


class ExportOut(BaseModel):
    paper_id: str
    format: str
    filename: str
    download_url: str
    include_answers: bool


# ---------- AI 出题结构化输出 ----------

QUESTION_ITEM_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "question_type": {"type": "string", "enum": QUESTION_TYPES},
        "stem": {"type": "string", "description": "题干，中文，简洁清晰"},
        "options": {
            "type": "array",
            "description": "选择题才需要；每项含选项编号与内容",
            "items": {
                "type": "object",
                "properties": {
                    "key": {"type": "string", "description": "选项编号，如 A"},
                    "text": {"type": "string"},
                },
                "required": ["key", "text"],
            },
        },
        "answer": {"type": "string", "description": "标准答案；多选用逗号分隔选项编号"},
        "analysis": {"type": "string", "description": "解析步骤"},
        "full_score": {"type": "number"},
        "knowledge_point": {"type": "string"},
        "difficulty": {"type": "string", "enum": DIFFICULTIES},
        "figure": {
            "type": "object",
            "description": (
                "配图意图（可省）：坐标系 + 函数 + 点/线段/多边形/圆 + 标注。"
                "只写数学内容，不要写像素坐标；服务端会算好并校验，对不上就不带图。"
            ),
            "properties": {
                "kind": {"type": "string", "enum": ["coordinate", "geometry", "hybrid"]},
                "axes": {
                    "type": "object",
                    "properties": {
                        "x": {
                            "type": "object",
                            "properties": {
                                "min": {"type": "number"},
                                "max": {"type": "number"},
                                "label": {"type": "string"},
                                "ticks": {"type": "number"},
                            },
                        },
                        "y": {
                            "type": "object",
                            "properties": {
                                "min": {"type": "number"},
                                "max": {"type": "number"},
                                "label": {"type": "string"},
                                "ticks": {"type": "number"},
                            },
                        },
                        "grid": {"type": "boolean"},
                    },
                },
                "functions": {
                    "type": "array",
                    "description": "坐标系里的函数（可多条）",
                    "items": {
                        "type": "object",
                        "properties": {
                            "expr": {"type": "string", "description": "如 x**2 - 3*x + 2"},
                            "label": {"type": "string"},
                        },
                        "required": ["expr"],
                    },
                },
                "points": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "x": {"type": "number"},
                            "y": {"type": "number"},
                            "label": {"type": "string"},
                        },
                        "required": ["x", "y"],
                    },
                },
                "segments": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "from": {
                                "type": "array",
                                "items": {"type": "number"},
                                "minItems": 2,
                                "maxItems": 2,
                            },
                            "to": {
                                "type": "array",
                                "items": {"type": "number"},
                                "minItems": 2,
                                "maxItems": 2,
                            },
                            "label": {"type": "string"},
                        },
                        "required": ["from", "to"],
                    },
                },
                "polygons": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "points": {
                                "type": "array",
                                "items": {
                                    "type": "array",
                                    "items": {"type": "number"},
                                    "minItems": 2,
                                    "maxItems": 2,
                                },
                            },
                            "label": {"type": "string"},
                        },
                        "required": ["points"],
                    },
                },
                "circles": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "center": {
                                "type": "array",
                                "items": {"type": "number"},
                                "minItems": 2,
                                "maxItems": 2,
                            },
                            "radius": {"type": "number"},
                            "label": {"type": "string"},
                        },
                        "required": ["center", "radius"],
                    },
                },
                "annotations": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "text": {"type": "string"},
                            "x": {"type": "number"},
                            "y": {"type": "number"},
                        },
                        "required": ["text", "x", "y"],
                    },
                },
            },
        },
    },
    "required": [
        "question_type",
        "stem",
        "options",
        "answer",
        "analysis",
        "full_score",
        "knowledge_point",
        "difficulty",
    ],
}

QUESTION_SET_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "questions": {
            "type": "array",
            "description": "生成的题目列表",
            "items": QUESTION_ITEM_SCHEMA,
        }
    },
    "required": ["questions"],
}


class QuestionItemModel(BaseModel):
    question_type: str = "single_choice"
    stem: str = ""
    options: list[OptionIn] = Field(default_factory=list)
    answer: str = ""
    analysis: str = ""
    full_score: float = 3.0
    knowledge_point: str = ""
    difficulty: str = "基础"
    figure: dict[str, Any] = Field(default_factory=dict)  # 配图意图（可省）


class QuestionSetModel(BaseModel):
    """AI 出题结果的结构化校验模型。"""

    questions: list[QuestionItemModel] = Field(default_factory=list)
