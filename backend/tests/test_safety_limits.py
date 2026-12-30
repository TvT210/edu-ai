"""内容安全闸门与限流测试：扫描规则、输入拦截、输出拦截、命中留痕、限流与并发。"""

from __future__ import annotations

import pytest

from edagent.errors import LimitError
from edagent.limits import Limiter
from edagent.tools.content_guard import scan

SAMPLE_TEXT = "二次函数 y = x^2 - 3x + 2 的顶点是 (1.5, -0.25)。\n"


def test_scan_regex_and_literal_fallback():
    assert scan("这里讲赌博技巧", ["赌博"]) == ["赌博"]
    assert scan("Hello World", ["hello"]) == ["hello"]  # 忽略大小写
    assert scan("正常内容", ["赌博", "暴力"]) == []
    assert scan("", ["赌博"]) == []
    # 非法正则退化为字面量包含，配置写错不至于整条失效
    assert scan("abc", ["a(b"]) == []
    assert scan("a(b", ["a(b"]) == ["a(b"]


async def test_limiter_rate_and_concurrency():
    limiter = Limiter(rate_per_minute=2)
    async with limiter.slot("demo"):
        pass
    async with limiter.slot("demo"):
        pass
    with pytest.raises(LimitError) as rate_err:
        async with limiter.slot("demo"):
            pass
    assert rate_err.value.kind == "rate"

    strict = Limiter(max_concurrency=1, acquire_timeout=0.1)
    async with strict.slot("demo"):
        with pytest.raises(LimitError) as conc_err:
            async with strict.slot("demo"):
                pass
        assert conc_err.value.kind == "concurrency"
    # 名额释放后可以再拿
    async with strict.slot("demo"):
        pass


async def test_input_blocked_logs_and_rejects(client):
    from app.core.config import get_config

    get_config().safety.blocked_patterns = ["赌博"]

    resp = await client.post(
        "/api/v1/materials/upload",
        files={"file": ("bad.txt", "这里讲赌博技巧".encode("utf-8"), "text/plain")},
        data={"title": "坏资料", "subject": "数学"},
    )
    assert resp.json()["code"] == 90003

    logs = await client.get("/api/v1/ai/moderation", params={"direction": "input"})
    data = logs.json()["data"]
    assert len(data) >= 1
    assert data[0]["target_type"] == "material"
    assert "赌博" in data[0]["hits"]
    assert data[0]["excerpt"]


async def test_model_output_blocked(client):
    """Mock Provider 的结构化输出里带 mock 字样 → 输出闸门拦截，不降级、不入库。"""

    from app.core.config import get_config

    get_config().safety.blocked_patterns = ["mock"]

    up = await client.post(
        "/api/v1/materials/upload",
        files={"file": ("note.txt", SAMPLE_TEXT.encode("utf-8"), "text/plain")},
        data={"title": "二次函数", "subject": "数学"},
    )
    material_id = up.json()["data"]["id"]

    analyze = await client.post(
        f"/api/v1/materials/{material_id}/analyze", json={"type": "summarize"}
    )
    assert analyze.json()["code"] == 90003

    logs = await client.get("/api/v1/ai/moderation", params={"direction": "output"})
    data = logs.json()["data"]
    assert len(data) >= 1
    assert data[0]["target_type"] == "material_analysis"

    runs = await client.get("/api/v1/ai/runs", params={"task": "materials.analyze"})
    assert runs.json()["data"][0]["status"] == "blocked"

    # 拦截后不能留下"整理成功"的假象
    analyses = await client.get(f"/api/v1/materials/{material_id}/analyses")
    assert analyses.json()["data"] == []


async def test_rate_limit_returns_90004(client, monkeypatch):
    from app.modules.ai import service as ai_service

    strict = Limiter(rate_per_minute=1)
    monkeypatch.setattr(ai_service, "get_limiter", lambda: strict)

    up = await client.post(
        "/api/v1/materials/upload",
        files={"file": ("note.txt", SAMPLE_TEXT.encode("utf-8"), "text/plain")},
        data={"title": "二次函数", "subject": "数学"},
    )
    material_id = up.json()["data"]["id"]

    first = await client.post(
        f"/api/v1/materials/{material_id}/analyze", json={"type": "summarize"}
    )
    assert first.json()["code"] == 0

    second = await client.post(
        f"/api/v1/materials/{material_id}/analyze", json={"type": "summarize"}
    )
    assert second.status_code == 429
    assert second.json()["code"] == 90004
