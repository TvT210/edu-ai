"""学情域测试：事件采集、掌握度算法、样本量不足、画像、班级看板、干预。"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone


def _events(
    student_id: str,
    knowledge_point: str,
    *,
    correct: list[bool],
    class_id: str = "cls-01",
    subject: str = "数学",
    difficulty: str = "基础",
    dimension: str = "",
    event_type: str = "answer",
) -> dict:
    now = datetime.now(timezone.utc)
    return {
        "events": [
            {
                "student_id": student_id,
                "class_id": class_id,
                "subject": subject,
                "knowledge_point": knowledge_point,
                "question_id": f"q-{i}",
                "event_type": event_type,
                "correct": ok,
                "difficulty": difficulty,
                "dimension": dimension,
                "duration_sec": 60,
                "score": 3 if ok else 0,
                "occurred_at": (now - timedelta(days=len(correct) - i)).isoformat(),
            }
            for i, ok in enumerate(correct)
        ]
    }


async def test_ingest_and_mastery(client):
    payload = _events("stu-01", "一元二次方程", correct=[True, True, True, False, True])
    resp = await client.post("/api/v1/learning-events", json=payload)
    assert resp.json()["code"] == 0
    assert resp.json()["data"]["accepted"] == 5

    mastery = await client.get(
        "/api/v1/students/me/mastery",
        params={"student_id": "stu-01", "subject": "数学"},
    )
    body = mastery.json()
    assert body["code"] == 0
    item = body["data"]["items"][0]
    assert item["knowledge_point"] == "一元二次方程"
    assert item["sample_size"] == 5
    assert 70 <= item["mastery"] <= 90  # 4 对 1 错，考虑时效衰减
    assert item["trend"] in {"up", "down", "flat"}


async def test_sample_insufficient_returns_60001(client):
    payload = _events("stu-thin", "概率初步", correct=[True, True])
    await client.post("/api/v1/learning-events", json=payload)

    mastery = await client.get(
        "/api/v1/students/me/mastery",
        params={"student_id": "stu-thin", "subject": "数学"},
    )
    assert mastery.json()["code"] == 60001


async def test_review_events_do_not_count_as_sample(client):
    """复习事件不计入样本量，避免刷次数刷掌握度。"""

    payload = _events("stu-rev", "二次函数", correct=[True] * 6, event_type="review")
    await client.post("/api/v1/learning-events", json=payload)

    mastery = await client.get(
        "/api/v1/students/me/mastery",
        params={"student_id": "stu-rev", "subject": "数学"},
    )
    assert mastery.json()["code"] == 60001


async def test_profile_lists_strengths_and_suggestions(client):
    await client.post(
        "/api/v1/learning-events",
        json=_events("stu-p", "二次函数", correct=[True] * 5),
    )
    await client.post(
        "/api/v1/learning-events",
        json=_events("stu-p", "概率初步", correct=[False] * 5, dimension="计算错误"),
    )

    profile = await client.get(
        "/api/v1/students/me/profile",
        params={"student_id": "stu-p", "subject": "数学"},
    )
    body = profile.json()
    assert body["code"] == 0
    data = body["data"]
    assert data["strengths"][0]["knowledge_point"] == "二次函数"
    assert data["weaknesses"][0]["knowledge_point"] == "概率初步"
    assert data["suggestions"]
    assert "概率初步" in data["suggestions"][0]


async def test_class_mastery_and_errors(client):
    await client.post(
        "/api/v1/learning-events",
        json=_events("stu-a", "二次函数", correct=[True] * 5, class_id="cls-77"),
    )
    await client.post(
        "/api/v1/learning-events",
        json=_events(
            "stu-b",
            "概率初步",
            correct=[False] * 5,
            class_id="cls-77",
            dimension="计算错误",
        ),
    )

    mastery = await client.get(
        "/api/v1/classes/cls-77/mastery", params={"subject": "数学", "top_n": 5}
    )
    body = mastery.json()
    assert body["code"] == 0
    assert body["data"]["student_count"] == 2
    weak = body["data"]["weak_points"]
    assert weak[0]["knowledge_point"] == "概率初步"
    assert weak[0]["mastery"] < weak[-1]["mastery"]

    errors = await client.get("/api/v1/classes/cls-77/errors", params={"subject": "数学"})
    edata = errors.json()["data"]
    assert edata["total"] == 5
    assert edata["dimensions"][0]["dimension"] == "计算错误"
    assert edata["dimensions"][0]["count"] == 5


async def test_intervention_create_and_list(client):
    created = await client.post(
        "/api/v1/classes/cls-88/interventions",
        json={
            "knowledge_point": "概率初步",
            "suggestion": "限时练 10 道概率题，做完逐题复盘。",
            "confirmed_by": "teacher-01",
        },
    )
    body = created.json()
    assert body["code"] == 0
    assert body["data"]["status"] == "confirmed"
    assert body["data"]["confirmed_by"] == "teacher-01"

    listed = await client.get("/api/v1/classes/cls-88/interventions")
    assert listed.json()["data"][0]["knowledge_point"] == "概率初步"


async def test_duplicate_events_are_skipped(client):
    """带幂等键的重复上报只入库一次——样本量不能被重复上报虚高。"""

    payload = _events("stu-idem", "一元二次方程", correct=[True] * 5)
    for event in payload["events"]:
        event["idempotency_key"] = f"k-{event['question_id']}"

    first = await client.post("/api/v1/learning-events", json=payload)
    assert first.json()["data"]["accepted"] == 5
    assert first.json()["data"]["skipped"] == 0

    second = await client.post("/api/v1/learning-events", json=payload)
    assert second.json()["data"]["accepted"] == 0
    assert second.json()["data"]["skipped"] == 5

    mastery = await client.get(
        "/api/v1/students/me/mastery",
        params={"student_id": "stu-idem", "subject": "数学"},
    )
    item = mastery.json()["data"]["items"][0]
    assert item["sample_size"] == 5, "重复上报不应让样本量翻倍"
