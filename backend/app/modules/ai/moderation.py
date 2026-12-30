"""内容安全闸门：输入与模型输出双向过滤，命中写 `moderation_logs`。

- 输入侧：各域在调模型前调 `screen_input`，命中即抛 90003；
- 输出侧：编排层通过 `make_output_guard` 拿到的纯函数检查模型输出，命中抛
  `ContentBlockedError`，由 `ai.service.ai_call` 统一落库并转成 90003。

模式来自 `config.yaml` 的 `safety.blocked_patterns`（外教另可叠加 `tutor.blocked_patterns`），
代码不内置词库：平台面向未成年人，但拦截口径应由部署方按当地要求配置。
"""

from __future__ import annotations

import json
import uuid
from collections.abc import Callable, Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_config
from app.core.errors import AppError, ErrorCode
from app.modules.ai.models import ModerationLog
from edagent.errors import ContentBlockedError
from edagent.tools.content_guard import TOOL_VERSION, scan

EXCERPT_LIMIT = 500


async def _log(
    session: AsyncSession,
    *,
    direction: str,
    hits: list[str],
    text: str,
    target_type: str,
    target_id: str,
    task: str,
) -> None:
    session.add(
        ModerationLog(
            id=uuid.uuid4().hex,
            direction=direction,
            target_type=target_type,
            target_id=target_id,
            task=task,
            hits=json.dumps(hits, ensure_ascii=False),
            excerpt=text[:EXCERPT_LIMIT],
            tool_version=TOOL_VERSION,
        )
    )
    await session.commit()


async def screen_input(
    session: AsyncSession,
    *,
    text: str,
    target_type: str,
    target_id: str = "",
    task: str = "",
    extra_patterns: Sequence[str] = (),
) -> None:
    """输入侧闸门：命中写留痕并抛 90003；放行时不做任何事。"""

    cfg = get_config().safety
    if not cfg.screen_input:
        return
    hits = scan(text, [*cfg.blocked_patterns, *extra_patterns])
    if not hits:
        return
    await _log(
        session,
        direction="input",
        hits=hits,
        text=text,
        target_type=target_type,
        target_id=target_id,
        task=task,
    )
    raise AppError(ErrorCode.CONTENT_BLOCKED, "内容被安全策略拦截", data={"hits": hits})


def make_output_guard() -> Callable[[str], list[str]] | None:
    """输出侧闸门：给编排层用的纯函数；关闭检查时返回 None。"""

    cfg = get_config().safety
    if not cfg.screen_output:
        return None
    patterns = list(cfg.blocked_patterns)
    return lambda text: scan(text, patterns)


async def log_blocked_output(
    session: AsyncSession,
    exc: ContentBlockedError,
    *,
    target_type: str,
    target_id: str = "",
    task: str = "",
) -> None:
    """模型输出命中时补写留痕（拦截动作由调用方抛 90003）。"""

    await _log(
        session,
        direction="output",
        hits=exc.hits,
        text=exc.text,
        target_type=target_type,
        target_id=target_id,
        task=task,
    )


def moderation_payload(row: ModerationLog) -> dict:
    try:
        hits = json.loads(row.hits) if row.hits else []
    except json.JSONDecodeError:
        hits = [row.hits]
    return {
        "id": row.id,
        "direction": row.direction,
        "target_type": row.target_type,
        "target_id": row.target_id,
        "task": row.task,
        "hits": hits,
        "excerpt": row.excerpt,
        "tool_version": row.tool_version,
        "created_at": row.created_at.isoformat() if row.created_at else "",
    }
