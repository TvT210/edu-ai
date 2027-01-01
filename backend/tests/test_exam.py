"""组卷与题库域测试：录入、自检、审题（先审后用）、组卷配比、导出。"""

from __future__ import annotations

import uuid

BASE = {
    "subject": "数学",
    "knowledge_point": "一元二次方程",
    "question_type": "single_choice",
    "stem": "方程 $x^{2} - 3x + 2 = 0$ 的两根是（ ）",
    "options": [
        {"key": "A", "text": "1 和 2"},
        {"key": "B", "text": "1 和 3"},
        {"key": "C", "text": "2 和 3"},
    ],
    "answer": "A",
    "analysis": "因式分解 (x-1)(x-2)=0。",
    "full_score": 3,
    "difficulty": "基础",
}


def _unique_subject() -> str:
    """每个用例用独立学科，避免测试之间共用题库互相干扰。"""

    return f"数学-{uuid.uuid4().hex[:6]}"


async def _create(client, **overrides):
    payload = {**BASE, **overrides}
    return await client.post("/api/v1/questions", json=payload)


async def _reviewed_question(client, **overrides) -> str:
    resp = await _create(client, **overrides)
    question_id = resp.json()["data"]["id"]
    await client.post(
        f"/api/v1/questions/{question_id}/review",
        json={"reviewer": "teacher-01", "conclusion": "pass", "comment": "可用"},
    )
    return question_id


async def test_create_question_is_draft(client):
    resp = await _create(client, subject=_unique_subject())
    assert resp.json()["code"] == 0
    data = resp.json()["data"]
    assert data["status"] == "draft"
    assert data["options"][0]["key"] == "A"
    assert data["reviewed_by"] == ""


async def test_invalid_question_rejected(client):
    resp = await _create(client, subject=_unique_subject(), answer="D")
    body = resp.json()
    assert body["code"] == 10001
    assert "选项" in body["message"]


async def test_selfcheck_detects_duplicate(client):
    subject = _unique_subject()
    await _create(client, subject=subject)
    resp = await _create(client, subject=subject)
    question_id = resp.json()["data"]["id"]

    check = await client.get(f"/api/v1/questions/{question_id}/selfcheck")
    body = check.json()
    assert body["code"] == 0
    assert body["data"]["passed"] is False
    checks = {c["name"]: c["passed"] for c in body["data"]["checks"]}
    assert checks["not_duplicate"] is False
    assert checks["options_consistent"] is True


async def test_review_passes_and_rejects(client):
    subject = _unique_subject()
    resp = await _create(client, subject=subject)
    question_id = resp.json()["data"]["id"]

    review = await client.post(
        f"/api/v1/questions/{question_id}/review",
        json={"reviewer": "teacher-01", "conclusion": "pass", "comment": "可以用"},
    )
    body = review.json()
    assert body["code"] == 0
    assert body["data"]["question"]["status"] == "reviewed"
    assert body["data"]["question"]["reviewed_by"] == "teacher-01"
    assert body["data"]["review"]["conclusion"] == "pass"

    reject = await client.post(
        f"/api/v1/questions/{question_id}/review",
        json={"reviewer": "teacher-02", "conclusion": "reject", "comment": "题干有误"},
    )
    assert reject.json()["data"]["question"]["status"] == "rejected"


async def test_compose_requires_reviewed_questions(client):
    subject = _unique_subject()
    resp = await _create(client, subject=subject)
    question_id = resp.json()["data"]["id"]

    blueprint = {
        "items": [{"question_type": "single_choice", "count": 1, "score": 3}],
    }
    payload = {"title": "期中试卷", "subject": subject, "blueprint": blueprint}

    # 未审题 → 配比不足，不凑数
    short = await client.post("/api/v1/papers/compose", json=payload)
    assert short.json()["code"] == 40002
    assert short.json()["data"]["shortfall"][0]["shortfall"] == 1

    await client.post(
        f"/api/v1/questions/{question_id}/review",
        json={"reviewer": "teacher-01", "conclusion": "pass"},
    )
    composed = await client.post("/api/v1/papers/compose", json=payload)
    body = composed.json()
    assert body["code"] == 0
    assert body["data"]["total_score"] == 3
    assert body["data"]["items"][0]["item_no"] == 1
    assert body["data"]["items"][0]["question_id"] == question_id


async def test_compose_respects_difficulty_ratio(client):
    subject = _unique_subject()
    for difficulty in ("基础", "挑战"):
        await _reviewed_question(client, subject=subject, difficulty=difficulty)

    composed = await client.post(
        "/api/v1/papers/compose",
        json={
            "title": "难度配比卷",
            "subject": subject,
            "blueprint": {
                "items": [{"question_type": "single_choice", "count": 2, "score": 5}],
                "difficulty_ratio": {"基础": 0.5, "挑战": 0.5},
            },
        },
    )
    body = composed.json()
    assert body["code"] == 0
    difficulties = [item["difficulty"] for item in body["data"]["items"]]
    assert sorted(difficulties) == ["基础", "挑战"]


async def test_compose_fills_other_difficulty_when_bucket_empty(client):
    """难度配比是尽量满足：目标难度的题不够时，从其他难度补齐并如实标注实际分布。"""

    subject = _unique_subject()
    await _reviewed_question(client, subject=subject, difficulty="提高")

    composed = await client.post(
        "/api/v1/papers/compose",
        json={
            "title": "难度兜底卷",
            "subject": subject,
            "blueprint": {
                "items": [{"question_type": "single_choice", "count": 1, "score": 3}],
                "difficulty_ratio": {"基础": 100},
            },
        },
    )
    body = composed.json()
    assert body["code"] == 0
    assert len(body["data"]["items"]) == 1
    assert body["data"]["items"][0]["difficulty"] == "提高"
    assert body["data"]["difficulty_actual"] == {"提高": 1}
    assert body["data"]["difficulty_target"] == {"基础": 100}


async def test_ai_generate_rejects_mock_output(client):
    """Mock Provider 的出题结果过不了确定性自检 → 不入库，只报被拒原因。"""

    resp = await client.post(
        "/api/v1/questions/generate",
        json={"subject": "数学", "question_type": "single_choice", "count": 2},
    )
    body = resp.json()
    assert body["code"] == 0
    assert body["data"]["questions"] == []
    assert body["data"]["rejected"]
    assert body["data"]["rejected"][0]["problems"]

    runs = await client.get("/api/v1/ai/runs", params={"task": "questions.generate"})
    assert runs.json()["data"][0]["task"] == "questions.generate"


async def test_export_docx_and_md(client):
    subject = _unique_subject()
    await _reviewed_question(client, subject=subject)
    composed = await client.post(
        "/api/v1/papers/compose",
        json={
            "title": "导出测试卷",
            "subject": subject,
            "blueprint": {"items": [{"question_type": "single_choice", "count": 1, "score": 3}]},
        },
    )
    paper_id = composed.json()["data"]["id"]

    export = await client.post(
        f"/api/v1/papers/{paper_id}/export", json={"format": "docx", "include_answers": True}
    )
    body = export.json()
    assert body["code"] == 0
    url = body["data"]["download_url"]
    assert url.endswith(".docx")

    download = await client.get(url)
    assert download.status_code == 200
    assert len(download.content) > 1000

    bad = await client.post(f"/api/v1/papers/{paper_id}/export", json={"format": "pdf"})
    assert bad.json()["code"] == 10001


async def test_paper_list(client):
    subject = _unique_subject()
    await _reviewed_question(client, subject=subject)
    await client.post(
        "/api/v1/papers/compose",
        json={
            "title": "列表测试卷",
            "subject": subject,
            "blueprint": {"items": [{"question_type": "single_choice", "count": 1, "score": 3}]},
        },
    )
    listed = await client.get("/api/v1/papers", params={"subject": subject})
    body = listed.json()
    assert body["code"] == 0
    assert len(body["data"]) == 1
    assert body["data"][0]["title"] == "列表测试卷"
    assert body["data"][0]["total_score"] == 3
