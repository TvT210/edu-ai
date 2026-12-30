"""本地参考服务的测试环境：在测试进程里起真实的 HTTP 服务（uvicorn + 线程）。

与父级 conftest 的区别：这里把 Provider 指向**本地参考模型服务**，
把语音指向**本地参考语音服务**，因此这些用例走的是真实网络调用（真连接、真 JSON、真 WAV）。
"""

from __future__ import annotations

import importlib.util
import os
import socket
import threading
import time
from pathlib import Path

import pytest
import uvicorn

ROOT = Path(__file__).resolve().parents[3]  # 仓库根（backend/tests/local/conftest.py → 上溯三级）

CONFIG_TEXT = """
app_name: 中学 AI 学习平台（本地参考服务测试）
api_prefix: /api/v1
db_url: sqlite+aiosqlite:///{db_path}
default_provider: mock
providers:
  - name: mock
    protocol: mock
    model: mock-echo
    enabled: true
  - name: local-http
    protocol: openai_compatible
    base_url: ${{LOCAL_MODEL_BASE_URL}}
    model: local-reference
    enabled: true
storage:
  upload_dir: "{upload_dir}"
  export_dir: "{export_dir}"
  audio_dir: "{audio_dir}"
  max_file_mb: 5
tutor:
  voice_provider: http
  voice_base_url: ${{LOCAL_VOICE_BASE_URL}}
  tts_reference: true
  asr_provider: http
  asr_base_url: ${{LOCAL_VOICE_BASE_URL}}
  asr_reference: true
"""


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
    raise RuntimeError(f"本地服务未在 {timeout}s 内就绪：端口 {port}")


@pytest.fixture(scope="session")
def local_services():
    model = _load(ROOT / "tools" / "local_model_server.py", "local_model_server")
    voice = _load(ROOT / "tools" / "local_voice_server.py", "local_voice_server")

    model_port = _free_port()
    voice_port = _free_port()
    servers = []
    for app, port in ((model.app, model_port), (voice.app, voice_port)):
        server = uvicorn.Server(
            uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
        )
        thread = threading.Thread(target=server.run, daemon=True)
        thread.start()
        _wait_port(port)
        servers.append(server)

    os.environ["LOCAL_MODEL_BASE_URL"] = f"http://127.0.0.1:{model_port}/v1"
    os.environ["LOCAL_VOICE_BASE_URL"] = f"http://127.0.0.1:{voice_port}/v1"

    yield {
        "model_base": f"http://127.0.0.1:{model_port}/v1",
        "voice_base": f"http://127.0.0.1:{voice_port}/v1",
    }

    for server in servers:
        server.should_exit = True


@pytest.fixture(scope="session")
def test_env(tmp_path_factory: pytest.TempPathFactory, local_services):
    """覆盖父级 fixture：配置里指向本地参考服务（地址用 ${ENV} 注入）。"""

    base = tmp_path_factory.mktemp("edu-ai-local")
    config_path = base / "config.yaml"
    config_path.write_text(
        CONFIG_TEXT.format(
            db_path=(base / "test.db").as_posix(),
            upload_dir=(base / "uploads").as_posix(),
            export_dir=(base / "exports").as_posix(),
            audio_dir=(base / "audio").as_posix(),
        ),
        encoding="utf-8",
    )
    os.environ["EDU_AI_CONFIG"] = str(config_path)
    return config_path
