"""组卷与题库模块。"""

from app.modules.exam.router import (
    exports_router,
    papers_router,
    question_image_router,
    questions_router,
)

__all__ = ["questions_router", "papers_router", "exports_router", "question_image_router"]
