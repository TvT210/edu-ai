"""测试夹具：使用临时 SQLite 与离线 Mock Provider，不触网、不污染开发库。"""

from __future__ import annotations

import os
from pathlib import Path

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

CONFIG_TEXT = """
app_name: 中学 AI 学习平台（测试）
api_prefix: /api/v1
db_url: sqlite+aiosqlite:///{db_path}
default_provider: mock
providers:
  - name: mock
    protocol: mock
    model: mock-echo
    enabled: true
storage:
  upload_dir: "{upload_dir}"
  max_file_mb: 5
"""


@pytest.fixture(scope="session")
def test_env(tmp_path_factory: pytest.TempPathFactory):
    """生成临时配置，并在导入应用前设置环境变量。"""

    base = tmp_path_factory.mktemp("edu-ai-test")
    config_path = base / "config.yaml"
    config_path.write_text(
        CONFIG_TEXT.format(
            db_path=(base / "test.db").as_posix(),
            upload_dir=(base / "uploads").as_posix(),
        ),
        encoding="utf-8",
    )
    os.environ["EDU_AI_CONFIG"] = str(config_path)
    return config_path


@pytest_asyncio.fixture
async def client(test_env: Path) -> AsyncClient:
    from app.core.config import get_config
    from app.core.db import init_models

    get_config.cache_clear()
    from app.main import app

    # httpx 的 ASGITransport 不会触发 lifespan，这里显式建表
    await init_models()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
