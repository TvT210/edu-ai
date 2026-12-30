"""资料域纵向切片测试：上传 → 解析 → AI 整理 → 检索。"""

from __future__ import annotations

SAMPLE_TEXT = """二次函数的图像与性质

抛物线 y = ax^2 + bx + c 开口向上，当 a > 0 时函数有最小值。
对称轴公式为 x = -b/(2a)，顶点坐标为 (-b/(2a), (4ac-b^2)/(4a))。
当 discriminant 大于 0 时，方程与 x 轴有两个交点。
重点：掌握顶点式 y = a(x-h)^2 + k 的平移规律。
"""


async def test_upload_creates_blocks(client):
    resp = await client.post(
        "/api/v1/materials/upload",
        files={"file": ("note.txt", SAMPLE_TEXT.encode("utf-8"), "text/plain")},
        data={"title": "二次函数笔记", "subject": "数学"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    material_id = body["data"]["id"]
    assert body["data"]["status"] == "parsed"
    assert len(body["data"]["sha256"]) == 64

    blocks = await client.get(f"/api/v1/materials/{material_id}/blocks")
    assert blocks.json()["code"] == 0
    assert len(blocks.json()["data"]) >= 1


async def test_analyze_structured_output(client):
    resp = await client.post(
        "/api/v1/materials/upload",
        files={"file": ("note.txt", SAMPLE_TEXT.encode("utf-8"), "text/plain")},
        data={"title": "二次函数笔记", "subject": "数学"},
    )
    material_id = resp.json()["data"]["id"]

    analyze = await client.post(f"/api/v1/materials/{material_id}/analyze", json={"type": "summarize"})
    body = analyze.json()
    assert body["code"] == 0
    data = body["data"]
    # 结构化输出必须落库且带模型/Prompt 留痕
    assert data["status"] == "done"
    assert data["provider"] == "mock"
    assert data["prompt_version"]
    assert "summary" in data["result"]


async def test_search_returns_evidence(client):
    resp = await client.post(
        "/api/v1/materials/upload",
        files={"file": ("note.txt", SAMPLE_TEXT.encode("utf-8"), "text/plain")},
        data={"title": "二次函数笔记", "subject": "数学"},
    )
    material_id = resp.json()["data"]["id"]
    await client.post(f"/api/v1/materials/{material_id}/analyze", json={"type": "summarize"})

    search = await client.get("/api/v1/materials/search", params={"q": "顶点坐标", "top_k": 3})
    body = search.json()
    assert body["code"] == 0
    assert len(body["data"]) >= 1
    hit = body["data"][0]
    assert hit["material_id"] == material_id
    assert hit["char_end"] >= hit["char_start"]


async def test_search_post_body(client):
    resp = await client.post(
        "/api/v1/materials/upload",
        files={"file": ("note.txt", SAMPLE_TEXT.encode("utf-8"), "text/plain")},
        data={"title": "二次函数笔记", "subject": "数学"},
    )
    material_id = resp.json()["data"]["id"]

    search = await client.post("/api/v1/materials/search", json={"q": "对称轴", "top_k": 3})
    body = search.json()
    assert body["code"] == 0
    assert body["data"][0]["material_id"] == material_id


async def test_unsupported_format_rejected(client):
    resp = await client.post(
        "/api/v1/materials/upload",
        files={"file": ("a.exe", b"MZ", "application/octet-stream")},
        data={"title": "坏文件", "subject": "数学"},
    )
    body = resp.json()
    assert body["code"] == 20004
