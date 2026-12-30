"""AI 编排层：结构化输出校验 + 修复重试 + 降级 + 调用留痕。

设计约束（见 docs/项目构想总需求.md §6 / §7）：
- 入库的模型输出**必须**经 Pydantic 校验，失败自动修复重试并记录；
- 模型不可用时**不静默失败**：有 fallback 就走降级并标注 degraded，否则抛 90001；
- 每次调用写入 model_runs（模型、Prompt、工具版本、耗时、尝试次数、输入输出快照）。
"""

from __future__ import annotations

import time
import uuid
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from typing import Any, TypeVar

from pydantic import BaseModel, ValidationError

from edagent.llm.base import Message, ProviderError
from edagent.llm.registry import get_provider

T = TypeVar("T", bound=BaseModel)

SNAPSHOT_LIMIT = 2000
REPAIR_HINT = (
    "上一次输出没有通过结构校验。请只输出一个符合给定 JSON Schema 的 JSON 对象，"
    "不要包含解释、代码块标记或多余文字。"
)


@dataclass(slots=True)
class RunResult:
    """一次编排调用的结果。"""

    data: Any
    run_id: str
    attempts: int
    degraded: bool = False
    provider: str = ""
    model: str = ""


def _clip(text: str) -> str:
    return text if len(text) <= SNAPSHOT_LIMIT else text[:SNAPSHOT_LIMIT] + "…(截断)"


class Orchestrator:
    """编排器：把"调模型"变成"可校验、可降级、可追溯"的一次任务。"""

    def __init__(self, recorder: Callable[[dict[str, Any]], Any] | None = None) -> None:
        """recorder：接收一条 run 记录的可调用对象（同步或异步），由业务层决定如何落库。"""

        self._recorder = recorder

    # ---------- 留痕 ----------
    async def _record(self, record: dict[str, Any]) -> None:
        if self._recorder is None:
            return
        result = self._recorder(record)
        if hasattr(result, "__await__"):
            await result

    # ---------- 结构化任务 ----------
    async def run_structured(
        self,
        *,
        task: str,
        messages: list[Message],
        schema: type[T],
        json_schema: dict[str, Any] | None = None,
        prompt_version: str = "",
        tool_version: str = "",
        provider_name: str | None = None,
        provider: Any | None = None,
        max_attempts: int = 2,
        fallback: Callable[[], T] | None = None,
    ) -> RunResult:
        """要求模型返回符合 schema 的结构化结果；校验失败自动修复重试。

        provider：可直接注入 Provider 实例（测试/特殊场景用），默认按配置取。
        """

        run_id = uuid.uuid4().hex
        started = time.perf_counter()
        provider = provider or get_provider(provider_name)
        schema_dict = json_schema or schema.model_json_schema()
        attempts = 0
        last_error = ""
        convo: list[Message] = list(messages)

        try:
            while attempts < max_attempts:
                attempts += 1
                raw = await provider.complete(convo, json_schema=schema_dict)
                try:
                    parsed = schema.model_validate_json(raw)
                except ValidationError as exc:
                    last_error = str(exc)
                    convo = [
                        *convo,
                        {"role": "assistant", "content": _clip(raw)},
                        {"role": "user", "content": f"{REPAIR_HINT}\n校验错误：{_clip(last_error)}"},
                    ]
                    continue

                await self._record(
                    {
                        "id": run_id,
                        "task": task,
                        "provider": provider.name,
                        "model": getattr(provider, "model", ""),
                        "prompt_version": prompt_version,
                        "tool_version": tool_version,
                        "status": "success",
                        "attempts": attempts,
                        "latency_ms": int((time.perf_counter() - started) * 1000),
                        "error": "",
                        "input_snapshot": _clip("\n".join(m["content"] for m in messages)),
                        "output_snapshot": _clip(raw),
                    }
                )
                return RunResult(
                    data=parsed,
                    run_id=run_id,
                    attempts=attempts,
                    provider=provider.name,
                    model=getattr(provider, "model", ""),
                )
            raise ProviderError(f"模型输出连续 {attempts} 次未通过结构化校验：{_clip(last_error)}")
        except ProviderError as exc:
            last_error = str(exc)

        if fallback is not None:
            data = fallback()
            await self._record(
                {
                    "id": run_id,
                    "task": task,
                    "provider": provider.name,
                    "model": getattr(provider, "model", ""),
                    "prompt_version": prompt_version,
                    "tool_version": tool_version,
                    "status": "degraded",
                    "attempts": attempts,
                    "latency_ms": int((time.perf_counter() - started) * 1000),
                    "error": _clip(last_error),
                    "input_snapshot": _clip("\n".join(m["content"] for m in messages)),
                    "output_snapshot": _clip(data.model_dump_json()),
                }
            )
            return RunResult(
                data=data,
                run_id=run_id,
                attempts=attempts,
                degraded=True,
                provider=provider.name,
                model=getattr(provider, "model", ""),
            )

        await self._record(
            {
                "id": run_id,
                "task": task,
                "provider": provider.name,
                "model": getattr(provider, "model", ""),
                "prompt_version": prompt_version,
                "tool_version": tool_version,
                "status": "failed",
                "attempts": attempts,
                "latency_ms": int((time.perf_counter() - started) * 1000),
                "error": _clip(last_error),
                "input_snapshot": _clip("\n".join(m["content"] for m in messages)),
                "output_snapshot": "",
            }
        )
        raise ProviderError(last_error)

    # ---------- 流式任务 ----------
    async def stream_text(
        self,
        *,
        task: str,
        messages: list[Message],
        prompt_version: str = "",
        tool_version: str = "",
        provider_name: str | None = None,
        provider: Any | None = None,
    ) -> AsyncIterator[str]:
        """流式返回文本；结束时写入一次 run 记录。"""

        run_id = uuid.uuid4().hex
        started = time.perf_counter()
        provider = provider or get_provider(provider_name)
        chunks: list[str] = []
        status = "success"
        error = ""

        try:
            async for piece in provider.stream(messages):
                chunks.append(piece)
                yield piece
        except ProviderError as exc:
            status = "failed"
            error = str(exc)
            raise
        finally:
            await self._record(
                {
                    "id": run_id,
                    "task": task,
                    "provider": provider.name,
                    "model": getattr(provider, "model", ""),
                    "prompt_version": prompt_version,
                    "tool_version": tool_version,
                    "status": status,
                    "attempts": 1,
                    "latency_ms": int((time.perf_counter() - started) * 1000),
                    "error": _clip(error),
                    "input_snapshot": _clip("\n".join(m["content"] for m in messages)),
                    "output_snapshot": _clip("".join(chunks)),
                }
            )
