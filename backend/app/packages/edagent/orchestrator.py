"""AI 编排层：结构化输出校验 + 修复重试 + 降级 + 调用留痕 + 输出闸门 + 限流。

设计约束（见 docs/项目构想总需求.md §6 / §7）：
- 入库的模型输出**必须**经 Pydantic 校验，失败自动修复重试并记录；
- 模型不可用时**不静默失败**：有 fallback 就走降级并标注 degraded，否则抛 90001；
- 模型输出过内容安全闸门后才返回，命中即拦（`ContentBlockedError`），**不降级**；
- 每次调用写入 model_runs（模型、Prompt、工具版本、耗时、尝试次数、输入输出快照）；
- 同一任务的并发与频率由 `Limiter` 控制，超限抛 `LimitError`。
"""

from __future__ import annotations

import asyncio
import time
import uuid
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Any, TypeVar

from pydantic import BaseModel, ValidationError

from edagent.errors import ContentBlockedError
from edagent.limits import Limiter
from edagent.llm.base import Message, ProviderError, QuotaError
from edagent.llm.registry import get_provider
from edagent.usage import estimate_usage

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
    usage: dict[str, int] = field(default_factory=dict)


def _clip(text: Any) -> str:
    """截断留痕文本。

    多模态消息的 content 可能是片段数组（文字 + 图片），这时只留文字部分，
    图片本身不入库（留 base64 会把库撑爆），用 `[图片]` 占位。
    """

    if isinstance(text, list):
        parts: list[str] = []
        for item in text:
            if not isinstance(item, dict):
                continue
            if item.get("type") == "text":
                parts.append(str(item.get("text", "")))
            elif item.get("type") in ("image_url", "image", "input_image"):
                parts.append("[图片]")
        text = "\n".join(p for p in parts if p)
    text = str(text)
    return text if len(text) <= SNAPSHOT_LIMIT else text[:SNAPSHOT_LIMIT] + "…(截断)"


class Orchestrator:
    """编排器：把"调模型"变成"可校验、可降级、可追溯"的一次任务。"""

    def __init__(
        self,
        recorder: Callable[[dict[str, Any]], Any] | None = None,
        *,
        output_guard: Callable[[str], list[str]] | None = None,
        limiter: Limiter | None = None,
        call_timeout: float | None = None,
        usage_sink: Callable[[dict[str, Any]], Any] | None = None,
    ) -> None:
        """recorder：接收一条 run 记录的可调用对象（同步或异步），由业务层决定如何落库。

        output_guard：返回命中模式列表的纯函数；非空表示模型输出必须过闸。
        limiter：并发与频率控制；call_timeout：单次模型调用超时（秒，0/None 表示不限）。
        usage_sink：接收用量估算（字符数与估算 token），用于配额与成本统计。
        """

        self._recorder = recorder
        self._output_guard = output_guard
        self._limiter = limiter
        self._call_timeout = call_timeout or None
        self._usage_sink = usage_sink

    # ---------- 留痕 ----------
    async def _record(self, record: dict[str, Any]) -> None:
        if self._recorder is None:
            return
        result = self._recorder(record)
        if hasattr(result, "__await__"):
            await result

    async def _report_usage(self, usage: dict[str, Any]) -> None:
        """把用量估算交给业务层（写配额表）。"""

        if self._usage_sink is None or not usage:
            return
        result = self._usage_sink(usage)
        if hasattr(result, "__await__"):
            await result

    # ---------- 闸门 / 限流 / 超时 ----------
    def _screen(self, text: str) -> list[str]:
        return self._output_guard(text) if self._output_guard else []

    @asynccontextmanager
    async def _slot(self, task: str) -> AsyncIterator[None]:
        if self._limiter is None:
            yield
            return
        async with self._limiter.slot(task):
            yield

    async def _complete(
        self, provider: Any, convo: list[Message], schema_dict: dict[str, Any]
    ) -> str:
        call = provider.complete(convo, json_schema=schema_dict)
        if not self._call_timeout:
            return await call
        try:
            return await asyncio.wait_for(call, timeout=self._call_timeout)
        except asyncio.TimeoutError as exc:
            raise ProviderError(f"模型调用超时（>{self._call_timeout}s）") from exc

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

        async with self._slot(task):
            return await self._run_structured(
                task=task,
                messages=messages,
                schema=schema,
                json_schema=json_schema,
                prompt_version=prompt_version,
                tool_version=tool_version,
                provider_name=provider_name,
                provider=provider,
                max_attempts=max_attempts,
                fallback=fallback,
            )

    async def _run_structured(
        self,
        *,
        task: str,
        messages: list[Message],
        schema: type[T],
        json_schema: dict[str, Any] | None,
        prompt_version: str,
        tool_version: str,
        provider_name: str | None,
        provider: Any | None,
        max_attempts: int,
        fallback: Callable[[], T] | None,
    ) -> RunResult:
        run_id = uuid.uuid4().hex
        started = time.perf_counter()
        provider = provider or get_provider(provider_name)
        schema_dict = json_schema or schema.model_json_schema()
        attempts = 0
        last_error = ""
        convo: list[Message] = list(messages)
        # content 可能是多模态片段数组 → 用 _clip 取可读部分（图片以 [图片] 占位）
        input_text = "\n".join(_clip(m.get("content", "")) for m in messages)
        input_snapshot = _clip(input_text)

        try:
            while attempts < max_attempts:
                attempts += 1
                raw = await self._complete(provider, convo, schema_dict)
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

                hits = self._screen(raw)
                if hits:
                    usage = estimate_usage(input_text, raw)
                    await self._report_usage({**usage, "task": task})
                    await self._record(
                        {
                            "id": run_id,
                            "task": task,
                            "provider": provider.name,
                            "model": getattr(provider, "model", ""),
                            "prompt_version": prompt_version,
                            "tool_version": tool_version,
                            "status": "blocked",
                            "attempts": attempts,
                            "latency_ms": int((time.perf_counter() - started) * 1000),
                            "error": _clip(f"输出命中安全策略：{hits}"),
                            "input_snapshot": input_snapshot,
                            "output_snapshot": _clip(raw),
                        }
                    )
                    raise ContentBlockedError(hits, raw)

                usage = estimate_usage(input_text, raw)
                await self._report_usage({**usage, "task": task})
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
                        "input_snapshot": input_snapshot,
                        "output_snapshot": _clip(raw),
                    }
                )
                return RunResult(
                    data=parsed,
                    run_id=run_id,
                    attempts=attempts,
                    provider=provider.name,
                    model=getattr(provider, "model", ""),
                    usage=usage,
                )
            raise ProviderError(f"模型输出连续 {attempts} 次未通过结构化校验：{_clip(last_error)}")
        except QuotaError:
            # 额度不足：重试没有意义，直接把原因透出（不要浪费第二轮调用）
            raise
        except ProviderError as exc:
            last_error = str(exc)

        if fallback is not None:
            data = fallback()
            usage = estimate_usage(input_text, "")
            await self._report_usage({**usage, "task": task})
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
                    "input_snapshot": input_snapshot,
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
                usage=usage,
            )

        usage = estimate_usage(input_text, "")
        await self._report_usage({**usage, "task": task})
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
                "input_snapshot": input_snapshot,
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
        """流式返回文本；结束时写入一次 run 记录。

        输出闸门按**块**检查：跨块才能拼出的模式拦不住，这是流式的固有局限，
        敏感场景请用结构化任务（整体校验后再返回）。
        """

        async with self._slot(task):
            async for piece in self._stream_text(
                task=task,
                messages=messages,
                prompt_version=prompt_version,
                tool_version=tool_version,
                provider_name=provider_name,
                provider=provider,
            ):
                yield piece

    async def _stream_text(
        self,
        *,
        task: str,
        messages: list[Message],
        prompt_version: str,
        tool_version: str,
        provider_name: str | None,
        provider: Any | None,
    ) -> AsyncIterator[str]:
        run_id = uuid.uuid4().hex
        started = time.perf_counter()
        provider = provider or get_provider(provider_name)
        chunks: list[str] = []
        status = "success"
        error = ""

        try:
            async for piece in provider.stream(messages):
                chunks.append(piece)
                hits = self._screen(piece)
                if hits:
                    status = "blocked"
                    error = f"输出命中安全策略：{hits}"
                    raise ContentBlockedError(hits, "".join(chunks))
                yield piece
        except ProviderError as exc:
            status = "failed"
            error = str(exc)
            raise
        finally:
            input_text = "\n".join(_clip(m.get("content", "")) for m in messages)
            await self._report_usage(
                {**estimate_usage(input_text, "".join(chunks)), "task": task}
            )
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
