"""统一错误与响应体。

错误码段见 docs/api-contract.md：
1xxxx 通用 / 2xxxx 资料域 / 3xxxx 批改域 / 4xxxx 组卷域 /
5xxxx 教学工具域 / 6xxxx 学情域 / 9xxxx 平台
"""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class ErrorCode:
    # 通用
    PARAM_MISSING = 10001
    NOT_FOUND = 10002
    FORBIDDEN = 10003
    INTERNAL = 10009
    # 资料域
    PARSE_FAILED = 20001
    FILE_TOO_LARGE = 20002
    REFERENCE_LOST = 20003
    UNSUPPORTED_FORMAT = 20004
    # 批改域
    DUPLICATE_SUBMISSION = 30001
    ITEM_MISMATCH = 30002
    PENDING_REVIEW = 30003
    # 组卷域
    NOT_REVIEWED = 40001
    RATIO_UNMET = 40002
    SELFCHECK_FAILED = 40003
    # 教学工具域
    EXPR_PARSE_FAILED = 50001
    VOICE_UNAVAILABLE = 50002
    # 学情域
    SAMPLE_INSUFFICIENT = 60001
    # 平台
    MODEL_UNAVAILABLE = 90001
    DEGRADED = 90002
    CONTENT_BLOCKED = 90003
    RATE_LIMITED = 90004
    QUOTA_EXCEEDED = 90005


class AppError(Exception):
    """业务异常：由全局异常处理器转成统一响应体。"""

    def __init__(
        self,
        code: int,
        message: str,
        *,
        http_status: int = 400,
        data: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status
        self.data = data or {}


def ok(data: Any = None, message: str = "ok") -> dict[str, Any]:
    return {
        "code": 0,
        "message": message,
        "data": data if data is not None else {},
        "request_id": uuid.uuid4().hex,
    }


def error_response(
    code: int, message: str, http_status: int = 400, data: dict[str, Any] | None = None
) -> JSONResponse:
    return JSONResponse(
        status_code=http_status,
        content={
            "code": code,
            "message": message,
            "data": data or {},
            "request_id": uuid.uuid4().hex,
        },
    )


async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    return error_response(exc.code, exc.message, exc.http_status, exc.data)


async def validation_error_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    """请求体/查询参数校验失败 → 统一响应体（10001）。

    不接管的话会返回 FastAPI 默认的 `{"detail": [...]}`，前端按契约解析 `code` 会失败。
    """

    items = [
        {
            "field": ".".join(str(part) for part in err.get("loc", ()) if part != "body"),
            "message": err.get("msg", ""),
        }
        for err in exc.errors()
    ]
    return error_response(
        ErrorCode.PARAM_MISSING, "参数校验失败", 422, {"errors": items}
    )


async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
    return error_response(ErrorCode.INTERNAL, f"服务内部错误：{type(exc).__name__}", 500)
