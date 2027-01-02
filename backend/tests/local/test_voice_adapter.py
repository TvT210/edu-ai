"""CosyVoice 适配器测试：用一个"仿 CosyVoice"的桩服务验证映射逻辑（不需要 GPU）。

验证点：
- `/v1/voices/clone` 登记样本 + 返回 voice_id；
- `/v1/tts` 有转写文本 → 走 zero_shot（带上 prompt_text 与 prompt_wav）；
- 没有转写文本 → 走 cross_lingual；
- 上游返回的**裸 int16 PCM** 被正确包成 WAV（RIFF 头、采样率正确）；
- 找不到样本时如实 503，不拿默认音色糊弄。
"""

from __future__ import annotations

import importlib.util
import io
import os
import socket
import threading
import time
import wave
from pathlib import Path

import httpx
import pytest
import pytest_asyncio
import uvicorn
from fastapi import FastAPI, File, Form, UploadFile
from fastapi.responses import Response

ROOT = Path(__file__).resolve().parents[3]

PCM = b"\x01\x00\x02\x00" * 4000  # 8000 字节裸 PCM（int16）


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _wait_port(port: int, timeout: float = 10.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                return
        except OSError:
            time.sleep(0.05)
    raise RuntimeError(f"服务未就绪：{port}")


# ---- 仿 CosyVoice 的桩服务（接口与真实 server.py 对齐） ----

stub = FastAPI(title="stub-cosyvoice")
CALLS: list[dict] = []


@stub.post("/inference_zero_shot")
async def zero_shot(tts_text: str = Form(), prompt_text: str = Form(), prompt_wav: UploadFile = File()):
    CALLS.append(
        {
            "mode": "zero_shot",
            "tts_text": tts_text,
            "prompt_text": prompt_text,
            "prompt_wav": (await prompt_wav.read())[:16],
        }
    )
    return Response(content=PCM, media_type="application/octet-stream")


@stub.post("/inference_cross_lingual")
async def cross_lingual(tts_text: str = Form(), prompt_wav: UploadFile = File()):
    CALLS.append(
        {"mode": "cross_lingual", "tts_text": tts_text, "prompt_wav": (await prompt_wav.read())[:16]}
    )
    return Response(content=PCM, media_type="application/octet-stream")


@pytest.fixture(scope="module")
def adapter(tmp_path_factory):
    store = tmp_path_factory.mktemp("voice-adapter")
    sample = store / "me.wav"
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(16000)
        wav.writeframes(b"\x00\x00" * 16000 * 4)  # 4 秒
    sample.write_bytes(buffer.getvalue())

    upstream_port = _free_port()
    os.environ["COSYVOICE_BASE_URL"] = f"http://127.0.0.1:{upstream_port}"
    os.environ["COSYVOICE_SAMPLE_RATE"] = "22050"
    os.environ["VOICE_STORE_DIR"] = str(store / "registry")
    os.environ["DEFAULT_PROMPT_WAV"] = ""
    os.environ["ASR_BASE_URL"] = ""

    adapter_mod = _load(ROOT / "tools" / "voice_adapter_cosyvoice.py", "voice_adapter_cosyvoice")

    upstream = uvicorn.Server(
        uvicorn.Config(stub, host="127.0.0.1", port=upstream_port, log_level="warning")
    )
    threading.Thread(target=upstream.run, daemon=True).start()
    _wait_port(upstream_port)

    adapter_port = _free_port()
    adapter_server = uvicorn.Server(
        uvicorn.Config(adapter_mod.app, host="127.0.0.1", port=adapter_port, log_level="warning")
    )
    threading.Thread(target=adapter_server.run, daemon=True).start()
    _wait_port(adapter_port)

    yield {"base_url": f"http://127.0.0.1:{adapter_port}", "sample": str(sample), "store": store}

    upstream.should_exit = True
    adapter_server.should_exit = True


@pytest_asyncio.fixture
async def client(adapter):
    """每个用例在当前事件循环内创建并关闭连接，避免跨循环复用 httpx 连接池。"""

    async with httpx.AsyncClient(base_url=adapter["base_url"], timeout=30) as http:
        yield http


async def test_clone_then_tts_zero_shot(adapter, client):
    CALLS.clear()

    cloned = await client.post(
        "/v1/voices/clone",
        json={
            "sample_ref": adapter["sample"],
            "name": "我的音色",
            "prompt_text": "I am recording my voice for the test.",
        },
    )
    body = cloned.json()
    assert body["status"] == "ready"
    assert body["mode"] == "zero_shot"
    voice_id = body["voice_id"]
    assert voice_id.startswith("v-clone-")

    tts = await client.post(
        "/v1/tts", json={"text": "Hello, nice to meet you.", "voice_id": voice_id}
    )
    assert tts.status_code == 200
    assert tts.headers["x-voice-mode"] == "zero_shot"

    # 上游收到的字段与真实 CosyVoice 接口一致
    assert CALLS[-1]["mode"] == "zero_shot"
    assert CALLS[-1]["tts_text"] == "Hello, nice to meet you."
    assert CALLS[-1]["prompt_text"] == "I am recording my voice for the test."
    assert CALLS[-1]["prompt_wav"], "必须把样本音频传给上游"

    # 裸 PCM 被包成合法 WAV
    assert tts.content[:4] == b"RIFF"
    with wave.open(io.BytesIO(tts.content), "rb") as wav:
        assert wav.getframerate() == 22050
        assert wav.getnchannels() == 1
        assert wav.getsampwidth() == 2


async def test_tts_without_transcript_uses_cross_lingual(adapter, client):
    CALLS.clear()

    cloned = await client.post(
        "/v1/voices/clone", json={"sample_ref": adapter["sample"], "name": "无转写"}
    )
    voice_id = cloned.json()["voice_id"]
    assert cloned.json()["mode"] == "cross_lingual"

    tts = await client.post("/v1/tts", json={"text": "How are you?", "voice_id": voice_id})
    assert tts.status_code == 200
    assert tts.headers["x-voice-mode"] == "cross_lingual"
    assert CALLS[-1]["mode"] == "cross_lingual"


async def test_unknown_voice_is_not_faked(adapter, client):
    """找不到样本 → 503，如实报错，不拿默认音色糊弄。"""
    resp = await client.post("/v1/tts", json={"text": "hi", "voice_id": "v-not-exist"})
    assert resp.status_code == 503
    assert "参考音频" in resp.json()["detail"]


async def test_health_and_asr_degraded(adapter, client):

    health = await client.get("/health")
    assert health.json()["engine"] == "cosyvoice"

    asr = await client.post("/v1/asr", json={"audio_ref": "audio/x.wav"})
    body = asr.json()
    assert body["degraded"] is True
    assert "未配置 ASR" in body["reason"]
