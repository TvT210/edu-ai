"""作业与批改域（原属 B 线，2026-12-31 起由 A 代做）。"""

from app.modules.grading.image_router import image_router
from app.modules.grading.router import (
    assignments_router,
    error_book_router,
    grading_results_router,
    grading_tasks_router,
)

__all__ = [
    "assignments_router",
    "error_book_router",
    "grading_results_router",
    "grading_tasks_router",
    "image_router",
]
