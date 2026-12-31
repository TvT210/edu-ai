"""作业与批改域：请求/响应模型。"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class OptionIn(BaseModel):
    key: str = Field(min_length=1, max_length=8)
    text: str = Field(default="", max_length=500)


class PointIn(BaseModel):
    """一道评分要点（主观题）。"""

    point: str = Field(min_length=1, max_length=200)
    score: float = Field(ge=0, le=100)


class AssignmentItemIn(BaseModel):
    """作业里的一道题（教师录入，或引用题库题目）。"""

    question_id: str = Field(default="", max_length=64)
    question_type: str = Field(default="single_choice", max_length=32)
    stem: str = Field(default="", max_length=2000)
    options: list[OptionIn] = Field(default_factory=list)
    answer: str = Field(default="", max_length=500)
    knowledge_point: str = Field(default="", max_length=128)
    difficulty: str = Field(default="基础", max_length=16)
    full_score: float = Field(ge=0, le=100)
    points: list[PointIn] = Field(default_factory=list)
    aliases: list[str] = Field(default_factory=list)
    unit: str = Field(default="", max_length=32)
    tol: float = Field(default=0.001, ge=0, le=10)


class AssignmentCreate(BaseModel):
    """布置作业。"""

    title: str = Field(min_length=1, max_length=255)
    subject: str = Field(default="数学", max_length=64)
    class_id: str = Field(default="", max_length=64)
    items: list[AssignmentItemIn] = Field(min_length=1, max_length=100)


class SubmissionCreate(BaseModel):
    """提交作答。`answers` 的键是题号（字符串形式的整数）。"""

    answers: dict[str, str] = Field(default_factory=dict)
    idempotency_key: str | None = Field(default=None, max_length=64)


class ReviewItemIn(BaseModel):
    item_no: int = Field(ge=1)
    score: float = Field(ge=0, le=100)


class ReviewRequest(BaseModel):
    """教师复核：正式成绩以复核为准（原记录保留，不覆盖）。"""

    reviewer: str = Field(default="teacher", max_length=64)
    final_score: float | None = Field(default=None, ge=0, le=1000)
    comment: str = Field(default="", max_length=1000)
    items: list[ReviewItemIn] = Field(default_factory=list)


class RedoRequest(BaseModel):
    answer: str = Field(default="", max_length=2000)
