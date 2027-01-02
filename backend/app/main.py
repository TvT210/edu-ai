"""应用装配：路由注册、异常处理、CORS、生命周期。"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_config
from app.core.db import dispose_engine, init_models
from app.core.errors import (
    AppError,
    app_error_handler,
    unhandled_error_handler,
    validation_error_handler,
)
from app.modules import (
    ai_router,
    analytics_router,
    assignments_router,
    error_book_router,
    exports_router,
    figure_router,
    grading_results_router,
    grading_tasks_router,
    image_router,
    knowledge_router,
    materials_router,
    meta_router,
    papers_router,
    questions_router,
    question_image_router,
    tools_router,
    tutor_router,
)

logger = logging.getLogger("edu-ai")


@asynccontextmanager
async def lifespan(app: FastAPI):
    cfg = get_config()
    await init_models()
    logger.info("服务启动：%s，API 前缀 %s", cfg.app_name, cfg.api_prefix)
    yield
    await dispose_engine()
    logger.info("服务已停止")


def create_app() -> FastAPI:
    cfg = get_config()
    app = FastAPI(
        title=cfg.app_name,
        version="0.1.0",
        description="中学 AI 学习平台后端：资料 / 批改 / 组卷 / 教学工具 / 学情",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        # 开发期允许本机任意端口（前端可能在 3000/3002/自定义端口）
        allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(RequestValidationError, validation_error_handler)
    app.add_exception_handler(Exception, unhandled_error_handler)

    app.include_router(meta_router, prefix=cfg.api_prefix)
    app.include_router(ai_router, prefix=cfg.api_prefix)
    app.include_router(materials_router, prefix=cfg.api_prefix)
    app.include_router(tools_router, prefix=cfg.api_prefix)
    app.include_router(tutor_router, prefix=cfg.api_prefix)
    app.include_router(questions_router, prefix=cfg.api_prefix)
    app.include_router(question_image_router, prefix=cfg.api_prefix)
    app.include_router(papers_router, prefix=cfg.api_prefix)
    app.include_router(exports_router, prefix=cfg.api_prefix)
    app.include_router(analytics_router, prefix=cfg.api_prefix)
    app.include_router(assignments_router, prefix=cfg.api_prefix)
    app.include_router(grading_tasks_router, prefix=cfg.api_prefix)
    app.include_router(grading_results_router, prefix=cfg.api_prefix)
    app.include_router(error_book_router, prefix=cfg.api_prefix)
    app.include_router(knowledge_router, prefix=cfg.api_prefix)
    app.include_router(figure_router, prefix=cfg.api_prefix)
    app.include_router(image_router, prefix=cfg.api_prefix)
    return app


app = create_app()
