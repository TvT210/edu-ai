"""组卷与题库域 ORM 模型。

红线：**题目先审后用**——题目入库即 `draft`，只有教师审过（`reviewed`）的题目
才能被组卷抽到。
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Question(Base):
    """题库中的一道题。"""

    __tablename__ = "questions"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    subject: Mapped[str] = mapped_column(String(64), default="数学", index=True)
    knowledge_point: Mapped[str] = mapped_column(String(128), default="", index=True)
    question_type: Mapped[str] = mapped_column(String(32), default="single_choice", index=True)
    stem: Mapped[str] = mapped_column(Text, default="")
    stem_plain: Mapped[str] = mapped_column(Text, default="")  # 去 LaTeX 的纯文本题干
    figure: Mapped[str] = mapped_column(Text, default="")  # JSON 配图规格（见 figure-spec.json）
    options: Mapped[str] = mapped_column(Text, default="")  # JSON 数组 [{"key","text"}]
    answer: Mapped[str] = mapped_column(Text, default="")
    analysis: Mapped[str] = mapped_column(Text, default="")
    full_score: Mapped[float] = mapped_column(Float, default=0.0)
    difficulty: Mapped[str] = mapped_column(String(16), default="基础", index=True)
    status: Mapped[str] = mapped_column(String(32), default="draft", index=True)
    source: Mapped[str] = mapped_column(String(32), default="manual")
    created_by: Mapped[str] = mapped_column(String(64), default="dev")
    reviewed_by: Mapped[str] = mapped_column(String(64), default="")
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    tool_version: Mapped[str] = mapped_column(String(64), default="")
    source_hash: Mapped[str] = mapped_column(String(64), default="", index=True)  # 去重指纹
    image_paths: Mapped[str] = mapped_column(Text, default="")  # JSON 原始图片相对路径数组
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class QuestionImage(Base):
    """题目配图资产：PDF 内嵌图片的**原始字节流**，保留原大小与原格式。"""

    __tablename__ = "question_images"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    question_id: Mapped[str] = mapped_column(String(32), default="", index=True)
    material_id: Mapped[str] = mapped_column(String(32), default="", index=True)
    page_no: Mapped[int] = mapped_column(Integer, default=0)
    xref: Mapped[int] = mapped_column(Integer, default=0)
    sha256: Mapped[str] = mapped_column(String(64), default="", index=True)
    ext: Mapped[str] = mapped_column(String(16), default="")
    width: Mapped[int] = mapped_column(Integer, default=0)
    height: Mapped[int] = mapped_column(Integer, default=0)
    size: Mapped[int] = mapped_column(Integer, default=0)
    rel_path: Mapped[str] = mapped_column(String(255), default="")
    bbox: Mapped[str] = mapped_column(Text, default="")  # JSON 页面坐标
    question_number: Mapped[str] = mapped_column(String(16), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class QuestionReview(Base):
    """审题记录（只增不改，历史留痕）。"""

    __tablename__ = "question_reviews"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    question_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("questions.id"), index=True
    )
    reviewer: Mapped[str] = mapped_column(String(64), default="")
    conclusion: Mapped[str] = mapped_column(String(32), default="pass")  # pass | reject
    comment: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class Paper(Base):
    """试卷草稿。"""

    __tablename__ = "papers"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    title: Mapped[str] = mapped_column(String(255), default="")
    subject: Mapped[str] = mapped_column(String(64), default="数学")
    status: Mapped[str] = mapped_column(String(32), default="draft")
    blueprint: Mapped[str] = mapped_column(Text, default="")  # JSON 配比
    total_score: Mapped[float] = mapped_column(Float, default=0.0)
    created_by: Mapped[str] = mapped_column(String(64), default="dev")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class PaperItem(Base):
    """试卷中的一道题。"""

    __tablename__ = "paper_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    paper_id: Mapped[str] = mapped_column(String(32), ForeignKey("papers.id"), index=True)
    question_id: Mapped[str] = mapped_column(String(32), index=True)
    item_no: Mapped[int] = mapped_column(Integer, default=0)
    score: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class PaperExport(Base):
    """导出记录（留痕）。"""

    __tablename__ = "paper_exports"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    paper_id: Mapped[str] = mapped_column(String(32), ForeignKey("papers.id"), index=True)
    fmt: Mapped[str] = mapped_column(String(16), default="docx")
    filename: Mapped[str] = mapped_column(String(255), default="")
    include_answers: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
