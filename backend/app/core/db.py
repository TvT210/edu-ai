"""数据层：SQLAlchemy 2 async。

开发默认 SQLite（免装数据库即可跑起来），部署切 PostgreSQL，
DDL 先在 docs/sql/ 落稿再写 Alembic 迁移。
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.core.config import get_config


class Base(DeclarativeBase):
    """所有 ORM 模型的基类。"""


_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker[AsyncSession] | None = None


def get_engine() -> AsyncEngine:
    global _engine, _session_factory
    if _engine is None:
        cfg = get_config()
        _engine = create_async_engine(cfg.db_url, future=True, echo=False)
        _session_factory = async_sessionmaker(_engine, expire_on_commit=False)
    return _engine


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    get_engine()
    assert _session_factory is not None
    return _session_factory


async def get_session() -> AsyncIterator[AsyncSession]:
    """FastAPI 依赖：每请求一个会话。"""

    async with get_session_factory()() as session:
        yield session


async def init_models() -> None:
    """开发期建表（生产走 Alembic 迁移）。"""

    from app.modules import ai, analytics, exam, materials, tutor  # noqa: F401  确保模型已注册

    async with get_engine().begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # 提示词模板：内置版本入库一次（已存在不覆盖）
    try:
        from app.modules.ai.prompts import seed_builtin_prompts

        async with get_session_factory()() as session:
            await seed_builtin_prompts(session)
    except Exception:  # noqa: BLE001  # 模板种子失败不应阻塞启动
        pass


async def dispose_engine() -> None:
    global _engine, _session_factory
    if _engine is not None:
        await _engine.dispose()
    _engine = None
    _session_factory = None


def table_counts() -> dict[str, Any]:
    """同步统计（仅供健康检查的轻量快照）。"""

    return {}
