"""AI 底座接口测试：SSE 流式对话与调用留痕查询。"""

from __future__ import annotations

SAMPLE_TEXT = "二次函数 y = x^2 - 3x + 2 的顶点是 (1.5, -0.25)。\n"


async def test_chat_stream_emits_sse_events(client):
    resp = await client.post(
        "/api/v1/ai/chat/stream",
        json={"messages": [{"role": "user", "content": "你好"}]},
    )
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/event-stream")
    body = resp.text
    assert "event: progress" in body
    assert "event: delta" in body
    assert "event: done" in body


async def test_analyze_writes_model_run(client):
    up = await client.post(
        "/api/v1/materials/upload",
        files={"file": ("note.txt", SAMPLE_TEXT.encode("utf-8"), "text/plain")},
        data={"title": "二次函数", "subject": "数学"},
    )
    material_id = up.json()["data"]["id"]
    await client.post(f"/api/v1/materials/{material_id}/analyze", json={"type": "summarize"})

    runs = await client.get("/api/v1/ai/runs", params={"task": "materials.analyze"})
    body = runs.json()
    assert body["code"] == 0
    assert len(body["data"]) >= 1
    run = body["data"][0]
    assert run["status"] == "success"
    assert run["provider"] == "mock"
    assert run["prompt_version"]
    assert run["tool_version"]
    assert run["latency_ms"] >= 0
