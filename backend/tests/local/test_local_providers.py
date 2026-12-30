"""真实 HTTP 链路测试：模型 Provider 与语音服务都走本地参考服务的真实网络调用。

覆盖：
- `/meta/providers/{name}/test` 连通性（A-00 6.5）；
- 一次结构化任务（json_schema → 结构校验 → 留痕）走真实 HTTP；
- SSE 流式走真实 HTTP；
- TTS 返回真实 WAV 并可下载；
- 参考 ASR 的结果不被直接采信（转手动输入）。
"""

from __future__ import annotations

SAMPLE_TEXT = """二次函数的图像与性质

抛物线 y = ax^2 + bx + c 开口向上，当 a > 0 时函数有最小值。
对称轴公式为 x = -b/(2a)，顶点坐标为 (-b/(2a), (4ac-b^2)/(4a))。
"""


async def test_provider_test_endpoint_reachable(client):
    """自定义 Provider 连通性测试（真实 HTTP）。"""

    resp = await client.post("/api/v1/meta/providers/local-http/test")
    body = resp.json()
    assert body["code"] == 0
    assert body["data"]["reachable"] is True
    assert body["data"]["provider"] == "local-http"


async def test_structured_task_over_real_http(client):
    """资料整理走真实 HTTP Provider：json_schema 传参 → 结构校验 → 留痕。"""

    up = await client.post(
        "/api/v1/materials/upload",
        files={"file": ("note.txt", SAMPLE_TEXT.encode("utf-8"), "text/plain")},
        data={"title": "二次函数笔记", "subject": "数学"},
    )
    material_id = up.json()["data"]["id"]

    analyze = await client.post(
        f"/api/v1/materials/{material_id}/analyze",
        json={"type": "summarize", "provider": "local-http"},
    )
    body = analyze.json()
    assert body["code"] == 0
    assert body["data"]["provider"] == "local-http"
    assert body["data"]["status"] == "done"

    runs = await client.get("/api/v1/ai/runs", params={"task": "materials.analyze"})
    run = runs.json()["data"][0]
    assert run["provider"] == "local-http"
    assert run["status"] == "success"
    assert run["latency_ms"] >= 0


async def test_sse_stream_over_real_http(client):
    """SSE 流式走真实 HTTP Provider。"""

    resp = await client.post(
        "/api/v1/ai/chat/stream",
        json={
            "messages": [{"role": "user", "content": "介绍一下二次函数的对称轴"}],
            "provider": "local-http",
        },
    )
    assert resp.status_code == 200
    body = resp.text
    assert "event: delta" in body
    assert "event: done" in body
    assert "[local-reference]" in body


async def test_tts_returns_playable_wav(client):
    """TTS 走真实 HTTP：拿到真实 WAV，且可通过接口取回。"""

    created = await client.post("/api/v1/tutor/sessions", json={"level": "basic"})
    session_id = created.json()["data"]["id"]

    turn = await client.post(
        f"/api/v1/tutor/sessions/{session_id}/turns",
        json={"text": "I like playing football with my friends."},
    )
    data = turn.json()["data"]
    assert data["audio_ref"], "接入语音服务后应给出音频引用"
    assert data["audio_ref"].startswith("audio/")
    # 参考服务必须自我标注，不能让人误以为是真实合成
    assert data["degraded"] is True
    assert "参考" in data["degrade_reason"]

    filename = data["audio_ref"].split("/")[-1]
    audio = await client.get(f"/api/v1/tutor/audio/{filename}")
    assert audio.status_code == 200
    assert audio.content[:4] == b"RIFF", "应是真实 WAV 文件"
    assert len(audio.content) > 1000


async def test_reference_asr_is_not_trusted(client):
    """参考 ASR 的回显结果不直接采信：转成 50002 提示改用文字输入。"""

    created = await client.post("/api/v1/tutor/sessions", json={"level": "basic"})
    session_id = created.json()["data"]["id"]

    turn = await client.post(
        f"/api/v1/tutor/sessions/{session_id}/turns",
        json={"text": "", "audio_ref": "I like playing football"},
    )
    body = turn.json()
    assert body["code"] == 50002
    assert "文字" in body["message"]
