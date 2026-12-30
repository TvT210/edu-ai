"""虚拟外教域测试：会话、难度/音色切换、边界守卫、降级标注。"""

from __future__ import annotations


async def test_voices_and_levels(client):
    voices = await client.get("/api/v1/tutor/voices")
    assert voices.json()["code"] == 0
    assert len(voices.json()["data"]) >= 1

    levels = await client.get("/api/v1/tutor/levels")
    data = levels.json()["data"]
    assert {item["level"] for item in data} == {"basic", "zhongkao", "gaokao"}


async def test_create_session_and_turn(client):
    created = await client.post(
        "/api/v1/tutor/sessions", json={"level": "basic", "voice_id": "v-neutral"}
    )
    body = created.json()
    assert body["code"] == 0
    session_id = body["data"]["id"]
    assert body["data"]["topic"]

    turn = await client.post(
        f"/api/v1/tutor/sessions/{session_id}/turns",
        json={"text": "I like playing football with my friends."},
    )
    data = turn.json()["data"]
    assert data["turn_idx"] == 1
    assert data["reply"]
    assert isinstance(data["corrections"], list)
    # 未接入语音服务 → 必须明确标注降级，不给假音频
    assert data["degraded"] is True
    assert data["audio_ref"] is None
    assert data["degrade_reason"]

    state = await client.get(f"/api/v1/tutor/sessions/{session_id}")
    assert state.json()["data"]["turns_count"] == 1


async def test_subject_question_is_redirected(client):
    created = await client.post("/api/v1/tutor/sessions", json={"level": "basic"})
    session_id = created.json()["data"]["id"]

    turn = await client.post(
        f"/api/v1/tutor/sessions/{session_id}/turns",
        json={"text": "这道数学题怎么做？"},
    )
    data = turn.json()["data"]
    assert data["guard"] == "subject_question"
    assert data["corrections"] == []
    assert "English practice" in data["reply"]


async def test_empty_and_too_long_rejected(client):
    created = await client.post("/api/v1/tutor/sessions", json={"level": "basic"})
    session_id = created.json()["data"]["id"]

    empty = await client.post(f"/api/v1/tutor/sessions/{session_id}/turns", json={"text": "  "})
    assert empty.json()["code"] == 10001

    long_text = "a" * 500
    too_long = await client.post(
        f"/api/v1/tutor/sessions/{session_id}/turns", json={"text": long_text}
    )
    assert too_long.json()["code"] == 10001


async def test_switch_voice_and_level(client):
    created = await client.post("/api/v1/tutor/sessions", json={"level": "basic"})
    session_id = created.json()["data"]["id"]

    voice = await client.post(
        f"/api/v1/tutor/sessions/{session_id}/voice", json={"voice_id": "v-slow"}
    )
    assert voice.json()["data"]["voice_id"] == "v-slow"

    bad_voice = await client.post(
        f"/api/v1/tutor/sessions/{session_id}/voice", json={"voice_id": "not-exist"}
    )
    assert bad_voice.json()["code"] == 50002

    level = await client.post(
        f"/api/v1/tutor/sessions/{session_id}/level", json={"level": "gaokao"}
    )
    assert level.json()["data"]["level"] == "gaokao"
    assert level.json()["data"]["level_name"] == "高考"
