"""知识矩阵域：请求/响应模型（契约 §6.1）。

只定义"会随接口进出"的形状；纯展示用的派生字段（如 `progress_percent`）
留在 service 层，前端按契约字段取用即可。
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class KnowledgePointOut(BaseModel):
    id: str
    name: str
    subject: str
    stage: str
    dimension: str
    aliases: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    importance: float = 1.0
    prereq: list[str] = Field(default_factory=list)


class GraphNodeOut(BaseModel):
    id: str
    name: str
    dimension: str
    mastery: float | None = None
    samples: int = 0
    progress: float = 0.0
    level: str = "not_started"


class GraphEdgeOut(BaseModel):
    from_: str = Field(alias="from")
    to: str


class MatrixCellOut(BaseModel):
    point_id: str
    name: str
    dimension: str
    mastery: float | None = None
    samples: int = 0
    correct: int = 0
    exercised: int = 0
    available: int = 0
    progress: float = 0.0
    level: str = "not_started"
    trend: str = "flat"
    tags: list[str] = Field(default_factory=list)
    prereq: list[str] = Field(default_factory=list)
    dependents: list[str] = Field(default_factory=list)


class MatrixSummaryOut(BaseModel):
    total_points: int = 0
    covered_points: int = 0
    coverage: float = 0.0
    weak_points: int = 0
    strong_points: int = 0
    average_mastery: float | None = None


class DiagnosisCauseOut(BaseModel):
    cause_point_id: str
    cause_name: str = ""
    reason: str
    confidence: str = "low"
    rule_id: str = ""


class DiagnosisItemOut(BaseModel):
    point_id: str
    name: str
    dimension: str = ""
    level: str = "not_started"
    mastery: float | None = None
    samples: int = 0
    causes: list[DiagnosisCauseOut] = Field(default_factory=list)


class PlanItemOut(BaseModel):
    type: str
    title: str
    reason: str
    point_ids: list[str] = Field(default_factory=list)
    point_names: list[str] = Field(default_factory=list)
    actions: list[str] = Field(default_factory=list)
    priority: str = "low"
    due_hint: str = ""
    confidence: str = ""


class PlanOut(BaseModel):
    id: str
    student_id: str
    subject: str
    kind: str
    items: list[PlanItemOut] = Field(default_factory=list)
    created_at: str = ""


class PlanCreateRequest(BaseModel):
    student_id: str = Field(min_length=1, max_length=64)
    subject: str = Field(default="数学", max_length=64)
    kind: str = Field(default="review", description="preview | review | habit")
