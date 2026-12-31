"""配额与成本测试：计量、超额 90005、教师设置限额、估算口径。"""

from __future__ import annotations

from edagent.usage import estimate_tokens, estimate_usage

SAMPLE_TEXT = """二次函数的图像与性质

抛物线 y = ax^2 + bx + c 开口向上，当 a > 0 时函数有最小值。
对称轴公式为 x = -b/(2a)，顶点坐标为 (-b/(2a), (4ac-b^2)/(4a))。
"""


def test_estimate_tokens_is_conservative_and_flagged():
    assert estimate_tokens("") == 0
    assert estimate_tokens("你好") >= 2
    mixed = estimate_usage("中文与 English 混排", "reply")
    assert mixed["estimated"] == 1
    assert mixed["total_tokens"] == mixed["input_tokens"] + mixed["output_tokens"]
    assert mixed["input_chars"] == len("中文与 English 混排")


async def test_usage_is_recorded_after_a_model_call(client):
    up = await client.post(
        "/api/v1/materials/upload",
        files={"file": ("note.txt", SAMPLE_TEXT.encode("utf-8"), "text/plain")},
        data={"title": "二次函数笔记", "subject": "数学"},
        headers={"X-Student-Id": "stu-quota"},
    )
    material_id = up.json()["data"]["id"]
    await client.post(f"/api/v1/materials/{material_id}/analyze", json={"type": "summarize"})

    usage = await client.get("/api/v1/ai/usage/stu-quota")
    body = usage.json()
    assert body["code"] == 0
    assert body["data"]["used_calls"] >= 1
    assert body["data"]["used_tokens"] > 0
    assert body["data"]["tokens_estimated"] is True


async def test_quota_exceeded_returns_90005(client):
    from app.core.config import get_config

    get_config().quota.daily_calls_per_user = 1

    up = await client.post(
        "/api/v1/materials/upload",
        files={"file": ("note.txt", SAMPLE_TEXT.encode("utf-8"), "text/plain")},
        data={"title": "二次函数笔记", "subject": "数学"},
        headers={"X-Student-Id": "stu-limit"},
    )
    material_id = up.json()["data"]["id"]

    first = await client.post(
        f"/api/v1/materials/{material_id}/analyze", json={"type": "summarize"}
    )
    assert first.json()["code"] == 0

    second = await client.post(
        f"/api/v1/materials/{material_id}/analyze", json={"type": "summarize"}
    )
    body = second.json()
    assert body["code"] == 90005
    assert second.status_code == 429
    assert body["data"]["kind"] in {"calls", "tokens"}


async def test_teacher_can_set_quota(client):
    denied = await client.put(
        "/api/v1/ai/quotas/stu-set",
        json={"limit_calls": 5},
        headers={"X-Student-Id": "stu-set"},
    )
    assert denied.status_code == 403

    allowed = await client.put(
        "/api/v1/ai/quotas/stu-set",
        json={"limit_calls": 5, "limit_tokens": 1000},
        headers={"X-Student-Id": "teacher-01", "X-Role": "teacher"},
    )
    body = allowed.json()
    assert body["code"] == 0
    assert body["data"]["limit_calls"] == 5
    assert body["data"]["limit_tokens"] == 1000

    usage = await client.get("/api/v1/ai/usage/stu-set")
    assert usage.json()["data"]["limit_calls"] == 5
