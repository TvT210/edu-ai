"""业务模块包：一个域一个包（router / schemas / service / models）。"""

from app.modules.ai import ai_router
from app.modules.analytics import analytics_router
from app.modules.exam import (
    exports_router,
    papers_router,
    question_image_router,
    questions_router,
)
from app.modules.figure import figure_router
from app.modules.grading import (
    assignments_router,
    error_book_router,
    grading_results_router,
    grading_tasks_router,
    image_router,
)
from app.modules.knowledge import knowledge_router
from app.modules.materials import materials_router
from app.modules.meta.router import router as meta_router
from app.modules.tools.router import router as tools_router
from app.modules.tutor import tutor_router

__all__ = [
    "ai_router",
    "analytics_router",
    "assignments_router",
    "error_book_router",
    "figure_router",
    "grading_results_router",
    "grading_tasks_router",
    "image_router",
    "knowledge_router",
    "materials_router",
    "meta_router",
    "tools_router",
    "tutor_router",
    "questions_router",
    "papers_router",
    "exports_router",
    "question_image_router",
]
