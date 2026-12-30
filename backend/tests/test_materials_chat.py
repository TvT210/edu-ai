"""基于资料问答测试：SSE 事件、引用片段、无命中兜底、输入拦截。"""

from __future__ import annotations

import json

SAMPLE_TEXT = """二次函数的图像与性质

抛物线 y = ax^2 + bx + c 开口向上，当 a > 0 时函数有最小值。
对称轴公式为 x = -b/(2a)，顶点坐标为 (-b/(2a), (4ac-b^2)/(4a))。
重点：掌握顶点式 y = a(x-h)^2 + k 的平移规律。
"""


def _events(body: str) -> list[tuple[str, dict]]:
    """把 SSE 文本解析成 (event, data) 列表。"""

    out: list[tuple[str, dict]] = []
    for chunk in body.split("\n\n"):
        if not chunk.strip():
            continue
        lines = chunk.strip().splitlines()
        event = lines[0].removeprefix("event: ")
        data = json.loads(lines[1].removeprefix("data: "))
        out.append((event, data))
    return out


async def _upload(client) -> str:
    resp = await client.post(
        "/api/v1/materials/upload",
        files={"file": ("note.txt", SAMPLE_TEXT.encode("utf-8"), "text/plain")},
        data={"title": "二次函数笔记", "subject": "数学"},
    )
    return resp.json()["data"]["id"]


async def test_chat_streams_answer_with_sources(client):
    material_id = await _upload(client)

    resp = await client.post(
        f"/api/v1/materials/{material_id}/chat",
        json={"question": "对称轴怎么求", "top_k": 3},
    )
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/event-stream")

    events = _events(resp.text)
    kinds = [event for event, _ in events]
    assert "progress" in kinds
    assert "delta" in kinds
    assert kinds[-1] == "done"

    done = dict(events)["done"]
    assert done["ok"] is True
    assert done["answer"]
    assert done["sources"], "检索命中应带出处定位"
    source = done["sources"][0]
    assert source["material_id"] == material_id
    assert source["char_end"] > source["char_start"]

    # 调用留痕可查
    runs = await client.get("/api/v1/ai/runs", params={"task": "materials.chat"})
    data = runs.json()["data"]
    assert data and data[0]["task"] == "materials.chat"


async def test_chat_without_match_returns_fallback(client):
    """检索无命中时不调模型，直接给兜底回答。"""

    material_id = await _upload(client)

    resp = await client.post(
        f"/api/v1/materials/{material_id}/chat", json={"question": "zzzz qqqq", "top_k": 3}
    )
    events = _events(resp.text)
    done = dict(events)["done"]
    assert done["sources"] == []
    assert "没有找到" in done["answer"]


async def test_chat_input_blocked(client):
    from app.core.config import get_config

    get_config().safety.blocked_patterns = ["赌博"]
    material_id = await _upload(client)

    resp = await client.post(
        f"/api/v1/materials/{material_id}/chat", json={"question": "讲讲赌博技巧"}
    )
    assert resp.status_code == 400
    assert resp.json()["code"] == 90003


async def test_chat_missing_material(client):
    resp = await client.post("/api/v1/materials/does-not-exist/chat", json={"question": "对称轴"})
    assert resp.status_code == 404
    assert resp.json()["code"] == 10002
