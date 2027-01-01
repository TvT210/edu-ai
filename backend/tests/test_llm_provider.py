"""Provider 层测试：429 额度不足要**快速失败**（不重试），并把原因透出。"""

from __future__ import annotations

import json

import httpx
import pytest

from edagent.llm.base import QuotaError
from edagent.llm.openai_compatible import OpenAICompatibleProvider


class _FakeResponse:
    def __init__(self, status_code: int, text: str) -> None:
        self.status_code = status_code
        self.text = text

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise httpx.HTTPStatusError(
                f"{self.status_code}",
                request=httpx.Request("POST", "http://x"),
                response=httpx.Response(self.status_code, text=self.text),
            )


class _FakeClient:
    """最小 httpx.AsyncClient 替身。"""

    calls = 0

    def __init__(self, *args, **kwargs) -> None:  # noqa: ANN002, ANN003
        self._args = args
        self._kwargs = kwargs

    async def __aenter__(self) -> "_FakeClient":
        return self

    async def __aexit__(self, *exc: object) -> None:
        return None

    async def post(self, url: str, headers: dict | None = None, **kwargs) -> _FakeResponse:  # noqa: ANN001
        _FakeClient.calls += 1
        return _FakeResponse(
            429,
            json.dumps(
                {
                    "type": "error",
                    "error": {
                        "type": "rate_limit_error",
                        "message": "已达到 Token Plan 用量上限 (2056)",
                    },
                }
            ),
        )


async def test_quota_429_raises_quota_error(monkeypatch):
    """429 → QuotaError（编排层据此不重试）。"""

    import edagent.llm.openai_compatible as mod

    monkeypatch.setattr(mod.httpx, "AsyncClient", _FakeClient)
    provider = OpenAICompatibleProvider(
        name="minimax", base_url="https://x/v1", model="m", api_key="k"
    )
    with pytest.raises(QuotaError) as err:
        await provider.complete([{"role": "user", "content": "hi"}])
    assert "额度不足" in str(err.value)


async def test_orchestrator_does_not_retry_on_quota_error(monkeypatch):
    """额度不足时只调一次模型，不做第二轮修复重试。"""

    from pydantic import BaseModel

    from edagent.orchestrator import Orchestrator

    class _Out(BaseModel):
        score: float = 0.0

    calls = {"n": 0}

    class _Boom:
        name = "minimax"
        model = "MiniMax-M4"

        async def complete(self, messages, json_schema=None, temperature=None):  # noqa: ANN001, ANN201
            calls["n"] += 1
            raise QuotaError("额度不足（429）")

    orchestrator = Orchestrator(lambda data: None)
    with pytest.raises(QuotaError):
        await orchestrator.run_structured(
            task="grading.image",
            messages=[{"role": "user", "content": "hi"}],
            schema=_Out,
            provider=_Boom(),
            max_attempts=2,
        )
    assert calls["n"] == 1, "额度不足不该重试"
