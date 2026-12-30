"""资料共享权限与软删除测试：越权、共享范围、软删与恢复。"""

from __future__ import annotations

SAMPLE_TEXT = """二次函数的图像与性质

抛物线 y = ax^2 + bx + c 开口向上，当 a > 0 时函数有最小值。
对称轴公式为 x = -b/(2a)，顶点坐标为 (-b/(2a), (4ac-b^2)/(4a))。
"""


async def _upload(client, *, title: str = "二次函数笔记") -> str:
    resp = await client.post(
        "/api/v1/materials/upload",
        files={"file": ("note.txt", SAMPLE_TEXT.encode("utf-8"), "text/plain")},
        data={"title": title, "subject": "数学"},
        headers={"X-Student-Id": "stu-01"},
    )
    return resp.json()["data"]["id"]


async def test_share_to_class(client):
    material_id = await _upload(client)

    resp = await client.post(
        f"/api/v1/materials/{material_id}/share",
        json={"scope": "class", "target_id": "cls-01"},
        headers={"X-Student-Id": "stu-01"},
    )
    body = resp.json()
    assert body["code"] == 0
    assert body["data"]["visibility"] == "class"
    assert body["data"]["shared_by"] == "stu-01"

    history = await client.get(f"/api/v1/materials/{material_id}/shares")
    assert len(history.json()["data"]) == 1


async def test_share_requires_target(client):
    material_id = await _upload(client)
    resp = await client.post(
        f"/api/v1/materials/{material_id}/share",
        json={"scope": "class", "target_id": ""},
        headers={"X-Student-Id": "stu-01"},
    )
    assert resp.json()["code"] == 10001


async def test_share_rejects_public_scope(client):
    """未成年人保护：没有"公开到互联网"这个选项。"""

    material_id = await _upload(client)
    resp = await client.post(
        f"/api/v1/materials/{material_id}/share",
        json={"scope": "public", "target_id": ""},
        headers={"X-Student-Id": "stu-01"},
    )
    assert resp.status_code == 422
    assert resp.json()["code"] == 10001


async def test_other_student_cannot_share(client):
    material_id = await _upload(client)
    resp = await client.post(
        f"/api/v1/materials/{material_id}/share",
        json={"scope": "class", "target_id": "cls-01"},
        headers={"X-Student-Id": "stu-02"},
    )
    body = resp.json()
    assert body["code"] == 10003
    assert resp.status_code == 403


async def test_teacher_can_share_others_material(client):
    material_id = await _upload(client)
    resp = await client.post(
        f"/api/v1/materials/{material_id}/share",
        json={"scope": "subject", "target_id": "数学"},
        headers={"X-Student-Id": "teacher-01", "X-Role": "teacher"},
    )
    body = resp.json()
    assert body["code"] == 0
    assert body["data"]["visibility"] == "subject"


async def test_soft_delete_and_restore(client):
    material_id = await _upload(client)

    deleted = await client.delete(
        f"/api/v1/materials/{material_id}", headers={"X-Student-Id": "stu-01"}
    )
    body = deleted.json()
    assert body["code"] == 0
    assert body["data"]["deleted"] is True
    assert body["data"]["deleted_by"] == "stu-01"

    listed = await client.get("/api/v1/materials", params={"subject": "数学"})
    assert all(m["id"] != material_id for m in listed.json()["data"])

    # 原件还在（只增不改），软删除只是隐藏
    with_deleted = await client.get(
        "/api/v1/materials", params={"subject": "数学", "include_deleted": True}
    )
    assert any(m["id"] == material_id for m in with_deleted.json()["data"])

    restored = await client.post(
        f"/api/v1/materials/{material_id}/restore", headers={"X-Student-Id": "stu-01"}
    )
    assert restored.json()["data"]["deleted"] is False

    listed = await client.get("/api/v1/materials", params={"subject": "数学"})
    assert any(m["id"] == material_id for m in listed.json()["data"])


async def test_others_cannot_delete(client):
    material_id = await _upload(client)
    resp = await client.delete(
        f"/api/v1/materials/{material_id}", headers={"X-Student-Id": "stu-02"}
    )
    assert resp.status_code == 403
    assert resp.json()["code"] == 10003
