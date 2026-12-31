"""学情域：请求/响应模型。"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class EventIn(BaseModel):
    """一条学习事件。"""

    student_id: str = Field(min_length=1, max_length=64)
    class_id: str = Field(default="", max_length=64)
    subject: str = Field(default="数学", max_length=64)
    knowledge_point: str = Field(default="", max_length=128)
    question_id: str = Field(default="", max_length=64)
    event_type: str = Field(default="answer")
    idempotency_key: str | None = Field(
        default=None, max_length=64, description="上报幂等键：重复上报同一条会被跳过"
    )
    correct: bool = False
    difficulty: str = Field(default="基础", max_length=16)
    dimension: str = Field(default="", max_length=64)
    duration_sec: int = Field(default=0, ge=0)
    score: float = Field(default=0.0)
    occurred_at: datetime | None = None


class EventsRequest(BaseModel):
    events: list[EventIn] = Field(min_length=1, max_length=500)


class MasteryItem(BaseModel):
    knowledge_point: str
    mastery: float | None
    sample_size: int
    trend: str = "flat"  # up | down | flat
    recent_accuracy: float = 0.0


class MasteryOut(BaseModel):
    student_id: str
    subject: str
    sample_size: int
    items: list[MasteryItem] = Field(default_factory=list)


class ProfileOut(BaseModel):
    student_id: str
    subject: str
    strengths: list[MasteryItem] = Field(default_factory=list)
    weaknesses: list[MasteryItem] = Field(default_factory=list)
    suggestions: list[str] = Field(default_factory=list)


class ClassMasteryOut(BaseModel):
    class_id: str
    subject: str
    student_count: int
    average_mastery: float
    weak_points: list[dict[str, Any]] = Field(default_factory=list)


class ClassErrorsOut(BaseModel):
    class_id: str
    subject: str
    total: int
    dimensions: list[dict[str, Any]] = Field(default_factory=list)


class InterventionRequest(BaseModel):
    knowledge_point: str = Field(default="", max_length=128)
    suggestion: str = Field(min_length=1, max_length=1000)
    student_id: str = Field(default="", max_length=64)
    confirmed_by: str = Field(default="teacher", max_length=64)


class InterventionOut(BaseModel):
    id: str
    class_id: str
    student_id: str
    knowledge_point: str
    suggestion: str
    source: str
    status: str
    confirmed_by: str
    confirmed_at: str
    created_at: str
