"""进程内限流与并发控制（纯 asyncio，不依赖数据库）。

- 并发：同一 key（任务名）同时最多 max_concurrency 个调用，超时拿不到名额就抛 LimitError；
- 频率：同一 key 每分钟最多 rate_per_minute 次，超出抛 LimitError；
- 0 表示不限制。

单实例够用；多实例部署时换成 Redis 实现，只要保持 `slot(key)` 接口不变，
编排层与业务层都不用改。
"""

from __future__ import annotations

import asyncio
import time
from collections import defaultdict, deque
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from edagent.errors import LimitError

WINDOW_SECONDS = 60.0


class Limiter:
    def __init__(
        self,
        *,
        rate_per_minute: int = 0,
        max_concurrency: int = 0,
        acquire_timeout: float = 5.0,
    ) -> None:
        self.rate_per_minute = max(0, rate_per_minute)
        self.max_concurrency = max(0, max_concurrency)
        self.acquire_timeout = acquire_timeout
        self._semaphores: dict[str, asyncio.Semaphore] = {}
        self._windows: dict[str, deque[float]] = defaultdict(deque)

    def _semaphore(self, key: str) -> asyncio.Semaphore | None:
        if not self.max_concurrency:
            return None
        sem = self._semaphores.get(key)
        if sem is None:
            sem = self._semaphores[key] = asyncio.Semaphore(self.max_concurrency)
        return sem

    def _check_rate(self, key: str) -> None:
        if not self.rate_per_minute:
            return
        now = time.monotonic()
        window = self._windows[key]
        while window and now - window[0] > WINDOW_SECONDS:
            window.popleft()
        if len(window) >= self.rate_per_minute:
            raise LimitError(
                "rate", f"任务 {key} 每分钟调用超过 {self.rate_per_minute} 次上限"
            )
        window.append(now)

    @asynccontextmanager
    async def slot(self, key: str) -> AsyncIterator[None]:
        """占用一个并发名额并计一次频率；超限抛 LimitError。"""

        self._check_rate(key)
        sem = self._semaphore(key)
        if sem is None:
            yield
            return
        try:
            await asyncio.wait_for(sem.acquire(), timeout=self.acquire_timeout)
        except asyncio.TimeoutError as exc:
            raise LimitError(
                "concurrency",
                f"任务 {key} 并发已满（上限 {self.max_concurrency}），"
                f"等待 {self.acquire_timeout}s 未拿到名额",
            ) from exc
        try:
            yield
        finally:
            sem.release()
