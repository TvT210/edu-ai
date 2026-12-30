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


async def test_level_adaptation_rules():
    """难度自适应是确定性规则：连续 2 轮 must 降档、连续 3 轮无纠错升档、到顶到底不再动。"""

    from app.modules.tutor.service import decide_level

    assert decide_level("basic", error_streak=2, clean_streak=0) is None  # 已是最低档
    assert decide_level("gaokao", error_streak=2, clean_streak=0) == ("zhongkao", "error_streak")
    assert decide_level("zhongkao", error_streak=1, clean_streak=0) is None
    assert decide_level("zhongkao", error_streak=0, clean_streak=3) == ("gaokao", "clean_streak")
    assert decide_level("gaokao", error_streak=0, clean_streak=3) is None  # 已是最高档
    assert decide_level("unknown", error_streak=9, clean_streak=9) is None


async def test_two_error_turns_downgrade(client):
    """Mock Provider 每轮固定回一条 must 纠错 → 连续两轮后降一档。"""

    created = await client.post("/api/v1/tutor/sessions", json={"level": "gaokao"})
    session_id = created.json()["data"]["id"]

    first = await client.post(
        f"/api/v1/tutor/sessions/{session_id}/turns", json={"text": "I am student."}
    )
    assert first.json()["data"]["level"] == "gaokao"  # 单轮不够

    second = await client.post(
        f"/api/v1/tutor/sessions/{session_id}/turns", json={"text": "He go to school."}
    )
    assert second.json()["data"]["level"] == "zhongkao"


async def test_guard_turns_do_not_count(client):
    """被守卫拦截的轮次学生并没有真正练习，不计入升档信号。"""

    created = await client.post("/api/v1/tutor/sessions", json={"level": "basic"})
    session_id = created.json()["data"]["id"]

    for _ in range(3):
        turn = await client.post(
            f"/api/v1/tutor/sessions/{session_id}/turns", json={"text": "这道数学题怎么做？"}
        )
        assert turn.json()["data"]["guard"] == "subject_question"

    state = await client.get(f"/api/v1/tutor/sessions/{session_id}")
    assert state.json()["data"]["level"] == "basic"  # 没有因为 3 轮「无纠错」而升档


async def test_finish_session(client):
    created = await client.post("/api/v1/tutor/sessions", json={"level": "basic"})
    session_id = created.json()["data"]["id"]

    done = await client.post(f"/api/v1/tutor/sessions/{session_id}/finish")
    assert done.json()["data"]["status"] == "finished"

    again = await client.post(f"/api/v1/tutor/sessions/{session_id}/finish")
    assert again.json()["code"] == 10001

    turn = await client.post(
        f"/api/v1/tutor/sessions/{session_id}/turns", json={"text": "hello"}
    )
    assert turn.json()["code"] == 10001


async def test_validation_error_uses_unified_body(client):
    """参数校验失败也要走统一响应体，前端按 code 判断成败。"""

    created = await client.post("/api/v1/tutor/sessions", json={"level": "basic"})
    session_id = created.json()["data"]["id"]

    resp = await client.post(
        f"/api/v1/tutor/sessions/{session_id}/turns", json={"text": "a" * 1200}
    )
    assert resp.status_code == 422
    body = resp.json()
    assert body["code"] == 10001
    assert body["data"]["errors"][0]["field"] == "text"
    assert body["request_id"]
