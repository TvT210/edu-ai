"""当前用户解析（临时实现，认证域落地时只改这一处）。

认证域（契约 §1）还没做，先用请求头兜底，方便本地联调与权限校验：

    X-Student-Id: 用户标识（缺省 dev）
    X-Role: student | teacher（缺省 student）

**接入正式登录后**：把这里的 header 解析换成 token 校验即可，
调用方（`current_user(request)`）不用改——权限判断都集中在这一处。
"""

from __future__ import annotations

from dataclasses import dataclass

from fastapi import Request

ROLE_STUDENT = "student"
ROLE_TEACHER = "teacher"


@dataclass(slots=True)
class CurrentUser:
    """当前操作者。"""

    user_id: str
    role: str = ROLE_STUDENT

    @property
    def is_teacher(self) -> bool:
        return self.role == ROLE_TEACHER

    @property
    def can_manage(self) -> bool:
        """能管理他人资源（分享、删除、审题）的角色。"""

        return self.is_teacher


def current_user(request: Request) -> CurrentUser:
    """从请求头解析当前用户（临时方案，见模块说明）。"""

    user_id = (
        request.headers.get("X-Student-Id")
        or request.headers.get("X-User-Id")
        or "dev"
    )
    role = request.headers.get("X-Role") or ROLE_STUDENT
    if role not in (ROLE_STUDENT, ROLE_TEACHER):
        role = ROLE_STUDENT
    return CurrentUser(user_id=user_id, role=role)
