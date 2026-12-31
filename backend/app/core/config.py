"""全局配置。

来源优先级：环境变量 > config.yaml > 内置默认值。
config.yaml 不入库（见 .gitignore），仓库只保留 config.example.yaml。

设计约束：**不绑定任何大模型厂商**。Provider 的协议、地址、模型名、密钥
全部由使用者自行填写；代码里不得出现任何厂商默认地址或硬编码密钥。
"""

from __future__ import annotations

import os
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field

BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_DIR.parent

_ENV_PATTERN = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")


class ProviderConfig(BaseModel):
    """单个大模型接入配置。"""

    name: str
    protocol: str = "openai_compatible"  # openai_compatible | mock
    base_url: str | None = None
    model: str | None = None
    api_key: str | None = None
    timeout: float = 60.0
    temperature: float = 0.2
    max_tokens: int | None = None
    enabled: bool = True
    options: dict[str, Any] = Field(default_factory=dict)


class StorageConfig(BaseModel):
    upload_dir: str = "backend/data/uploads"
    export_dir: str = "backend/data/exports"
    audio_dir: str = "backend/data/audio"
    max_file_mb: int = 50


class VoiceConfig(BaseModel):
    """音色条目（抽象描述，实际音色由语音服务决定）。"""

    voice_id: str
    name: str
    gender: str = "neutral"
    speed: float = 1.0
    pitch: float = 1.0
    levels: list[str] = Field(default_factory=list)
    description: str = ""


class TutorConfig(BaseModel):
    """虚拟外教配置。

    voice_provider / asr_provider 留空表示未接入语音服务；
    填 `http` 时使用 HTTP 协议实现（A 自定义协议，不绑定厂商），地址在 voice_base_url / asr_base_url。
    voice_token 支持 `${ENV_VAR}`，用于需要鉴权的自建语音服务。
    """

    voice_provider: str | None = None
    asr_provider: str | None = None
    voice_base_url: str = ""
    asr_base_url: str = ""
    voice_token: str = ""
    tts_reference: bool = False
    asr_reference: bool = False
    # 声音克隆（音色克隆）：填 http 即走 HTTP 克隆服务，留空表示未接入
    clone_provider: str | None = None
    clone_base_url: str = ""
    clone_reference: bool = False
    min_sample_seconds: float = 3.0
    voices: list[VoiceConfig] = Field(default_factory=list)
    blocked_patterns: list[str] = Field(default_factory=list)


class SafetyConfig(BaseModel):
    """内容安全闸门。模式由部署方配置，代码不内置词库。"""

    blocked_patterns: list[str] = Field(default_factory=list)
    screen_input: bool = True
    screen_output: bool = True


class LimitsConfig(BaseModel):
    """并发与限流（0 表示不限）。按任务名计数，作用于每次模型调用。"""

    rate_per_minute: int = 0
    max_concurrency_per_task: int = 0
    acquire_timeout: float = 5.0
    call_timeout: float = 0.0


class QuotaConfig(BaseModel):
    """配额与成本：按用户统计当日模型调用次数与估算 token（0 表示不限）。"""

    daily_calls_per_user: int = 0
    daily_tokens_per_user: int = 0


class AppConfig(BaseModel):
    app_name: str = "中学 AI 学习平台"
    api_prefix: str = "/api/v1"
    db_url: str = "sqlite+aiosqlite:///./data/edu_ai.db"
    default_provider: str | None = None
    providers: list[ProviderConfig] = Field(default_factory=list)
    storage: StorageConfig = Field(default_factory=StorageConfig)
    tutor: TutorConfig = Field(default_factory=TutorConfig)
    safety: SafetyConfig = Field(default_factory=SafetyConfig)
    limits: LimitsConfig = Field(default_factory=LimitsConfig)
    quota: QuotaConfig = Field(default_factory=QuotaConfig)

    def provider(self, name: str | None = None) -> ProviderConfig | None:
        target = name or self.default_provider
        if not target:
            return None
        for p in self.providers:
            if p.name == target and p.enabled:
                return p
        return None


def _expand_env(value: Any) -> Any:
    """把 ${ENV_VAR} 展开为环境变量取值；未定义时保留原字符串。"""

    if isinstance(value, str):

        def repl(match: re.Match[str]) -> str:
            return os.environ.get(match.group(1), match.group(0))

        return _ENV_PATTERN.sub(repl, value)
    if isinstance(value, dict):
        return {k: _expand_env(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_expand_env(v) for v in value]
    return value


def _resolve_path(raw: str) -> Path:
    path = Path(raw)
    if path.is_absolute():
        return path
    return (REPO_ROOT / path).resolve()


def load_config(config_path: str | Path | None = None) -> AppConfig:
    """读取配置文件；文件不存在时返回内置默认配置（仅本地 mock 可用）。"""

    path = Path(config_path) if config_path else Path(
        os.environ.get("EDU_AI_CONFIG", REPO_ROOT / "config.yaml")
    )
    raw: dict[str, Any] = {}
    if path.exists():
        loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            raw = _expand_env(loaded)

    cfg = AppConfig.model_validate(raw)
    if cfg.db_url.startswith("sqlite"):
        # SQLite 相对路径以 backend/ 为基准
        db_path = cfg.db_url.split("///", 1)[-1]
        if not Path(db_path).is_absolute():
            (BACKEND_DIR / db_path).parent.mkdir(parents=True, exist_ok=True)
            cfg.db_url = f"sqlite+aiosqlite:///{(BACKEND_DIR / db_path).as_posix()}"
    return cfg


@lru_cache(maxsize=1)
def get_config() -> AppConfig:
    return load_config()


def reset_config_cache() -> None:
    """测试用：改完配置后重新读取。"""

    get_config.cache_clear()
