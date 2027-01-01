"""知识矩阵域 ORM 模型（2026-12-31 新增）。

这张矩阵把三件事合成一张表：
- **做题情况**：`knowledge_mastery` 的掌握度与样本量（沿用学情域口径）；
- **学习进度**：题库侧该知识点下已练/总题数（`progress`）；
- **考点与多标签**：`question_tags` 把题目挂到多个知识点/技能/错因维度上。

归因（"做不动点题 → 坐标系没吃透"）落在 `knowledge_diagnoses`：
薄弱知识点 → 沿前置关系回溯 → 命中规则 → 记录候选前置缺口。

红线：**样本不足不下结论**——归因的 `confidence` 会如实标低，界面要显示"先补样本"。
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


def _now() -> datetime:
    return datetime.now(timezone.utc)


class KnowledgePoint(Base):
    """知识点（口径来自 docs/structured/knowledge-graph.json，入库后可查询）。"""

    __tablename__ = "knowledge_points"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    subject: Mapped[str] = mapped_column(String(64), default="数学", index=True)
    stage: Mapped[str] = mapped_column(String(32), default="初中", index=True)
    name: Mapped[str] = mapped_column(String(128), default="", index=True)
    dimension: Mapped[str] = mapped_column(String(32), default="", index=True)
    aliases: Mapped[str] = mapped_column(Text, default="")  # JSON 数组
    keywords: Mapped[str] = mapped_column(Text, default="")  # JSON 数组
    misconceptions: Mapped[str] = mapped_column(Text, default="")  # JSON 数组
    importance: Mapped[float] = mapped_column(Float, default=1.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class KnowledgePrereq(Base):
    """前置关系（点 → 它的前置点）。"""

    __tablename__ = "knowledge_prereqs"
    __table_args__ = (UniqueConstraint("point_id", "prereq_id", name="ux_knowledge_prereq"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    point_id: Mapped[str] = mapped_column(String(64), ForeignKey("knowledge_points.id"), index=True)
    prereq_id: Mapped[str] = mapped_column(String(64), ForeignKey("knowledge_points.id"), index=True)
    kind: Mapped[str] = mapped_column(String(16), default="hard")  # hard | soft
    reason: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class QuestionTag(Base):
    """多标签题库：一道题可挂多个知识点/技能/错因维度。"""

    __tablename__ = "question_tags"
    __table_args__ = (UniqueConstraint("question_id", "point_id", name="ux_question_tag"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    question_id: Mapped[str] = mapped_column(String(32), index=True)
    point_id: Mapped[str] = mapped_column(String(64), index=True)
    tag_type: Mapped[str] = mapped_column(String(16), default="point")  # point | skill | error
    weight: Mapped[float] = mapped_column(Float, default=1.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class KnowledgeMastery(Base):
    """知识矩阵单元（按学生 × 知识点缓存，便于看板与计划直接读）。"""

    __tablename__ = "knowledge_mastery"
    __table_args__ = (
        UniqueConstraint("student_id", "point_id", name="ux_knowledge_mastery"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[str] = mapped_column(String(64), index=True)
    point_id: Mapped[str] = mapped_column(String(64), index=True)
    subject: Mapped[str] = mapped_column(String(64), default="数学", index=True)
    mastery: Mapped[float | None] = mapped_column(Float, nullable=True)
    samples: Mapped[int] = mapped_column(Integer, default=0)
    correct: Mapped[int] = mapped_column(Integer, default=0)
    exercised: Mapped[int] = mapped_column(Integer, default=0)  # 已练题数（进度分子）
    available: Mapped[int] = mapped_column(Integer, default=0)  # 题库可用题数（进度分母）
    level: Mapped[str] = mapped_column(String(16), default="unknown", index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class KnowledgeDiagnosis(Base):
    """归因记录：某薄弱点 → 候选前置缺口。"""

    __tablename__ = "knowledge_diagnoses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[str] = mapped_column(String(64), index=True)
    subject: Mapped[str] = mapped_column(String(64), default="数学", index=True)
    point_id: Mapped[str] = mapped_column(String(64), index=True)
    cause_point_id: Mapped[str] = mapped_column(String(64), index=True)
    reason: Mapped[str] = mapped_column(Text, default="")
    confidence: Mapped[str] = mapped_column(String(16), default="low")  # high | medium | low
    rule_id: Mapped[str] = mapped_column(String(32), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class StudyPlan(Base):
    """学习计划（预习 / 复习 / 习惯调整）。"""

    __tablename__ = "study_plans"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    student_id: Mapped[str] = mapped_column(String(64), index=True)
    subject: Mapped[str] = mapped_column(String(64), default="数学", index=True)
    kind: Mapped[str] = mapped_column(String(16), index=True)  # preview | review | habit
    items: Mapped[str] = mapped_column(Text, default="")  # JSON 数组
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
