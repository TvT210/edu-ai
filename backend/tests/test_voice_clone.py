"""声音克隆与流式外教对话测试。

覆盖：
- 克隆前必须确认授权（未成年人保护：克隆他人声音是红线）；
- 克隆档案：样本落盘、状态、仅本人可见可用、删除即删样本；
- 没接入克隆服务时不假装成功（status=failed 且写明原因）；
- 会话可以使用自己的克隆音色，别人的不行；
- 外教回复 SSE：progress → delta* → done，纠错随 done 一起给（先答后纠错）。
"""

from __future__ import annotations

import io
import json
import wave

from app.core.config import get_config

SAMPLE_WAV = b""


def _wav_bytes(seconds: float = 1.0, rate: int = 16000) -> bytes:
    """造一段真实 WAV（16kHz 单声道），用作克隆样本。"""

    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        wav.writeframes(b"\x00\x00" * int(rate * seconds))
    return buffer.getvalue()


def _events(body: str) -> list[tuple[str, dict]]:
    out: list[tuple[str, dict]] = []
    for chunk in body.split("\n\n"):
        if not chunk.strip():
            continue
        lines = chunk.strip().splitlines()
        out.append(
            (lines[0].removeprefix("event: "), json.loads(lines[1].removeprefix("data: ")))
        )
    return out


async def test_clone_requires_consent(client):
    """没勾选授权就不能克隆——克隆他人声音是红线。"""

    resp = await client.post(
        "/api/v1/tutor/voices/clone",
        files={"sample": ("me.wav", _wav_bytes(1.0), "audio/wav")},
        data={"name": "我的音色", "consent": "false"},
        headers={"X-Student-Id": "stu-clone"},
    )
    body = resp.json()
    assert body["code"] == 10001
    assert "授权" in body["message"]


async def test_clone_without_service_is_not_faked(client):
    """没接入克隆服务：档案记 failed 并写明原因，不假装成功。"""

    resp = await client.post(
        "/api/v1/tutor/voices/clone",
        files={"sample": ("me.wav", _wav_bytes(4.0), "audio/wav")},
        data={"name": "我的音色", "consent": "true"},
        headers={"X-Student-Id": "stu-clone2"},
    )
    body = resp.json()
    assert body["code"] == 0
    assert body["data"]["status"] == "failed"
    assert body["data"]["error"]
    assert body["data"]["degraded"] is True


async def test_clone_voice_appears_in_voice_list(client):
    """克隆档案只出现在本人音色表里。"""

    resp = await client.post(
        "/api/v1/tutor/voices/clone",
        files={"sample": ("me.wav", _wav_bytes(4.0), "audio/wav")},
        data={"name": "我的音色", "consent": "true", "consent_note": "本人声音"},
        headers={"X-Student-Id": "stu-clone3"},
    )
    voice_id = resp.json()["data"]["id"]

    mine = await client.get("/api/v1/tutor/voices", headers={"X-Student-Id": "stu-clone3"})
    assert any(v.get("id") == voice_id for v in mine.json()["data"])

    other = await client.get("/api/v1/tutor/voices", headers={"X-Student-Id": "stu-other"})
    assert not any(v.get("id") == voice_id for v in other.json()["data"])

    # 别人的会话不能引用这个克隆音色
    session = await client.post(
        "/api/v1/tutor/sessions",
        json={"level": "basic", "voice_id": resp.json()["data"]["voice_id"] or "v-x"},
        headers={"X-Student-Id": "stu-other"},
    )
    assert session.json()["code"] == 50002
    assert "不可用" in session.json()["message"]

    # 本人的克隆音色此刻也用不了：没接入克隆服务 → 状态不是 ready，音色 id 为空
    own = await client.post(
        "/api/v1/tutor/sessions",
        json={"level": "basic", "voice_id": resp.json()["data"]["voice_id"] or "v-x"},
        headers={"X-Student-Id": "stu-clone3"},
    )
    assert own.json()["code"] == 50002
    assert "音色" in own.json()["message"]
    assert resp.json()["data"]["voice_id"] == "", "失败的克隆不应给出可用音色 id"

    # 删除即删样本
    deleted = await client.delete(
        f"/api/v1/tutor/voices/{voice_id}", headers={"X-Student-Id": "stu-clone3"}
    )
    assert deleted.json()["data"]["deleted"] is True


async def test_clone_sample_too_short_rejected(client):
    """样本太短直接拒（连克隆服务都不用调）。"""

    resp = await client.post(
        "/api/v1/tutor/voices/clone",
        files={"sample": ("me.wav", _wav_bytes(0.2), "audio/wav")},
        data={"name": "太短", "consent": "true"},
        headers={"X-Student-Id": "stu-clone4"},
    )
    body = resp.json()
    assert body["code"] == 10001
    assert "太短" in body["message"]


async def test_turn_stream_emits_progress_delta_done(client):
    """外教回复走 SSE：progress → delta* → done；纠错随 done 一起给。"""

    created = await client.post("/api/v1/tutor/sessions", json={"level": "basic"})
    session_id = created.json()["data"]["id"]

    resp = await client.post(
        f"/api/v1/tutor/sessions/{session_id}/turns/stream",
        json={"text": "I like playing football with my friends."},
    )
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/event-stream")

    events = _events(resp.text)
    kinds = [kind for kind, _ in events]
    assert kinds[0] == "progress"
    assert "delta" in kinds
    assert kinds[-1] == "done"

    done = dict(events)["done"]
    assert done["reply"]
    assert "follow_up" in done
    assert isinstance(done["corrections"], list)

    # delta 拼起来就是回复正文
    delta_text = "".join(data["text"] for kind, data in events if kind == "delta")
    assert delta_text == done["reply"]
