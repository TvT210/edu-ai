"""数据层：SQLAlchemy 2 async。

开发默认 SQLite（免装数据库即可跑起来），部署切 PostgreSQL，
DDL 先在 docs/sql/ 落稿再写 Alembic 迁移。
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from typing import Any

from sqlalchemy import DateTime, Float, Integer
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

    from app.modules import (  # noqa: F401  确保模型已注册
        ai,
        analytics,
        exam,
        figure,
        grading,
        knowledge,
        materials,
        tutor,
    )

    async with get_engine().begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    await ensure_columns()

    # 提示词模板：内置版本入库一次（已存在不覆盖）
    try:
        from app.modules.ai.prompts import seed_builtin_prompts

        async with get_session_factory()() as session:
            await seed_builtin_prompts(session)
    except Exception as exc:  # noqa: BLE001  # 模板种子失败不应阻塞启动，但必须留痕
        logger = logging.getLogger("edu-ai")
        logger.warning("提示词模板入库失败（不影响启动，但新版本不会生效）：%s", exc)


def _default_for(column: Any) -> str | None:
    """新列的默认值：数字用 0，文本用空串，时间列允许 NULL。"""

    col_type = column.type
    if isinstance(col_type, (DateTime,)):
        return None
    if isinstance(col_type, (Integer, Float)):
        return "0"
    return "''"


async def ensure_columns() -> list[str]:
    """开发期自愈：给**已存在的**表补上缺失的列。

    生产环境用 Alembic 迁移；这里只解决"改了 ORM 但本地旧库没跟上"的常见情况
    （`create_all` 不会给已有表加列）。返回补过的列说明，方便排查。
    """

    from sqlalchemy import inspect, text

    added: list[str] = []

    def _sync(conn) -> None:
        inspector = inspect(conn)
        tables = set(inspector.get_table_names())
        for name, table in Base.metadata.tables.items():
            if name not in tables:
                continue
            have = {col["name"] for col in inspector.get_columns(name)}
            for column in table.columns:
                if column.name in have:
                    continue
                ddl = (
                    f'ALTER TABLE "{name}" ADD COLUMN "{column.name}" '
                    f"{column.type.compile(dialect=conn.dialect)}"
                )
                default = _default_for(column)
                if default is not None:
                    ddl += f" NOT NULL DEFAULT {default}"
                conn.execute(text(ddl))
                added.append(f"{name}.{column.name}")

    async with get_engine().begin() as conn:
        await conn.run_sync(_sync)
    if added:
        logger = __import__("logging").getLogger("edu-ai")
        logger.info("开发期补列：%s", ", ".join(added))
    return added


async def dispose_engine() -> None:
    global _engine, _session_factory
    if _engine is not None:
        await _engine.dispose()
    _engine = None
    _session_factory = None


def table_counts() -> dict[str, Any]:
    """同步统计（仅供健康检查的轻量快照）。"""

    return {}
