"""健康检查与平台元信息测试。"""

from __future__ import annotations


async def test_health(client):
    resp = await client.get("/api/v1/meta/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert body["data"]["status"] == "up"
    assert "mock" in body["data"]["providers"]


async def test_tools_registry(client):
    resp = await client.get("/api/v1/meta/tools")
    body = resp.json()
    assert body["code"] == 0
    names = {t["name"] for t in body["data"]}
    assert {"chunker", "retriever"} <= names


async def test_providers_do_not_leak_key(client):
    resp = await client.get("/api/v1/meta/providers")
    body = resp.json()
    assert body["code"] == 0
    for item in body["data"]:
        assert "api_key" not in item
