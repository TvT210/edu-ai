"""Provider 注册表：按配置构建、按需取用。

规则：
- 不内置任何厂商默认地址；没有配置就没有真实 Provider（只有 mock 可用）。
- 取不到 Provider 时抛 AppError(90001)，由业务层决定是否降级。
"""

from __future__ import annotations

from app.core.config import ProviderConfig, get_config
from app.core.errors import AppError, ErrorCode
from edagent.llm.base import LLMProvider, ProviderError
from edagent.llm.mock import MockProvider
from edagent.llm.openai_compatible import OpenAICompatibleProvider

__all__ = [
    "LLMProvider",
    "ProviderError",
    "build_provider",
    "get_provider",
    "list_providers",
]


def build_provider(cfg: ProviderConfig) -> LLMProvider:
    """按配置构建一个 Provider 实例。"""

    if cfg.protocol == "mock":
        return MockProvider(name=cfg.name, model=cfg.model or "mock-echo")
    if cfg.protocol == "openai_compatible":
        if not cfg.base_url or not cfg.model:
            raise AppError(
                ErrorCode.MODEL_UNAVAILABLE,
                f"Provider[{cfg.name}] 缺少 base_url 或 model 配置",
                http_status=500,
            )
        return OpenAICompatibleProvider(
            name=cfg.name,
            base_url=cfg.base_url,
            model=cfg.model,
            api_key=cfg.api_key,
            timeout=cfg.timeout,
            temperature=cfg.temperature,
            max_tokens=cfg.max_tokens,
            options=cfg.options,
        )
    raise AppError(
        ErrorCode.MODEL_UNAVAILABLE,
        f"未知 Provider 协议：{cfg.protocol}",
        http_status=500,
    )


def list_providers() -> list[dict[str, object]]:
    """已启用 Provider 列表（**不返回密钥**）。"""

    items: list[dict[str, object]] = []
    for cfg in get_config().providers:
        if not cfg.enabled:
            continue
        items.append(
            {
                "name": cfg.name,
                "protocol": cfg.protocol,
                "model": cfg.model,
                "base_url": cfg.base_url,
                "has_key": bool(cfg.api_key),
            }
        )
    return items


def get_provider(name: str | None = None) -> LLMProvider:
    """取 Provider；未配置或未启用则抛业务异常（90001）。"""

    cfg = get_config().provider(name)
    if cfg is None:
        target = name or get_config().default_provider or "（未指定）"
        raise AppError(
            ErrorCode.MODEL_UNAVAILABLE,
            f"未配置可用的模型 Provider：{target}。请在 config.yaml 的 providers 中配置。",
            http_status=503,
        )
    return build_provider(cfg)
