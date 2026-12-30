"""AI 编排层测试：结构化校验、修复重试、降级、留痕。"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator

import pytest
from pydantic import BaseModel

from edagent.llm.base import ProviderError
from edagent.orchestrator import Orchestrator


class Answer(BaseModel):
    title: str
    score: int


class FakeProvider:
    """按脚本返回结果的假 Provider。"""

    def __init__(self, outputs: list[str | Exception], *, stream_chunks: list[str] | None = None):
        self.name = "fake"
        self.model = "fake-1"
        self._outputs = list(outputs)
        self.calls = 0
        self._stream_chunks = stream_chunks or []

    async def complete(self, messages, *, json_schema=None, temperature=None) -> str:
        self.calls += 1
        item = self._outputs.pop(0) if self._outputs else "{}"
        if isinstance(item, Exception):
            raise item
        return item

    async def stream(self, messages, *, temperature=None) -> AsyncIterator[str]:
        for chunk in self._stream_chunks:
            yield chunk


def _recorder():
    records: list[dict] = []

    def record(data: dict) -> None:
        records.append(data)

    return records, record


async def test_structured_success_records_run():
    records, record = _recorder()
    orch = Orchestrator(record)
    provider = FakeProvider([json.dumps({"title": "二次函数", "score": 3})])

    result = await orch.run_structured(
        task="demo",
        messages=[{"role": "user", "content": "hi"}],
        schema=Answer,
        prompt_version="demo@v1",
        tool_version="tool@1",
        provider=provider,
    )

    assert result.data.title == "二次函数"
    assert result.attempts == 1
    assert result.degraded is False
    assert records[0]["status"] == "success"
    assert records[0]["prompt_version"] == "demo@v1"
    assert records[0]["tool_version"] == "tool@1"


async def test_retry_after_invalid_output():
    records, record = _recorder()
    orch = Orchestrator(record)
    provider = FakeProvider(["这不是 JSON", json.dumps({"title": "ok", "score": 1})])

    result = await orch.run_structured(
        task="demo",
        messages=[{"role": "user", "content": "hi"}],
        schema=Answer,
        provider=provider,
        max_attempts=2,
    )

    assert result.attempts == 2
    assert provider.calls == 2
    assert result.data.title == "ok"
    assert records[0]["status"] == "success"


async def test_degraded_when_provider_fails():
    records, record = _recorder()
    orch = Orchestrator(record)
    provider = FakeProvider([ProviderError("接口不可达")])

    result = await orch.run_structured(
        task="demo",
        messages=[{"role": "user", "content": "hi"}],
        schema=Answer,
        provider=provider,
        fallback=lambda: Answer(title="规则版", score=0),
    )

    assert result.degraded is True
    assert result.data.title == "规则版"
    assert records[0]["status"] == "degraded"
    assert "接口不可达" in records[0]["error"]


async def test_no_fallback_raises_and_records_failure():
    records, record = _recorder()
    orch = Orchestrator(record)
    provider = FakeProvider([ProviderError("boom")])

    with pytest.raises(ProviderError):
        await orch.run_structured(
            task="demo",
            messages=[{"role": "user", "content": "hi"}],
            schema=Answer,
            provider=provider,
        )

    assert records[0]["status"] == "failed"
    assert records[0]["attempts"] == 1


async def test_stream_records_run():
    records, record = _recorder()
    orch = Orchestrator(record)
    provider = FakeProvider([], stream_chunks=["你", "好"])

    chunks = [
        piece
        async for piece in orch.stream_text(
            task="chat",
            messages=[{"role": "user", "content": "hi"}],
            provider=provider,
        )
    ]

    assert chunks == ["你", "好"]
    assert records[0]["status"] == "success"
    assert records[0]["output_snapshot"] == "你好"
