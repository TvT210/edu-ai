"""并发与限流的装配：按配置生成进程内限流器，并把异常翻译成统一业务错误。"""

from __future__ import annotations

from functools import lru_cache

from app.core.config import get_config
from app.core.errors import AppError, ErrorCode
from edagent.errors import LimitError
from edagent.limits import Limiter


@lru_cache(maxsize=1)
def get_limiter() -> Limiter:
    cfg = get_config().limits
    return Limiter(
        rate_per_minute=cfg.rate_per_minute,
        max_concurrency=cfg.max_concurrency_per_task,
        acquire_timeout=cfg.acquire_timeout,
    )


def reset_limiter_cache() -> None:
    """测试用：改完配置后重新生成限流器。"""

    get_limiter.cache_clear()


def limit_error(exc: LimitError) -> AppError:
    return AppError(
        ErrorCode.RATE_LIMITED, str(exc), http_status=429, data={"kind": exc.kind}
    )
