"""校验契约与实现是否一致（接口清单逐条对照）。

用法：
    python tools/verify_contract.py

规则：
1. 读 `docs/api-contract.md` 的接口表，解析出「方法 + 路径 + 状态」；
2. 取 FastAPI 应用的实际路由；
3. 对照：
   - 契约标了「已实现」但代码里没有 → **报出来**（要么实现漏了，要么契约吹了）；
   - 代码里有但契约没写 → **报出来**（补契约，别让 B 猜）；
   - 契约标了「⛔ 未实现」但代码里其实有 → 也报出来（契约该更新了）。

这是"契约先行"能不能落地的唯一硬证据，所以做成脚本而不是靠人记。
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "docs" / "api-contract.md"

ROW_RE = re.compile(
    r"^\|\s*(?P<methods>[A-Z/]+)\s*\|\s*`(?P<path>[^`]+)`\s*\|(?P<rest>.*)\|\s*$"
)
DONE_RE = re.compile(r"✅\s*已实现")
NOT_DONE_RE = re.compile(r"⛔")
SKIP_PATHS = {"/docs", "/openapi.json", "/redoc", "/docs/oauth2-redirect", "/api/v1"}


def _iter_routes(container) -> list:
    """展开 include_router 产生的嵌套路由（新版 FastAPI 会包一层）。"""

    out: list = []
    for route in getattr(container, "routes", []):
        inner = getattr(route, "original_router", None)
        if inner is not None:
            out.extend(_iter_routes(inner))
            continue
        nested = getattr(route, "routes", None)
        if nested:
            out.extend(_iter_routes(route))
        else:
            out.append(route)
    return out


def _norm(path: str) -> str:
    """路径参数名不重要，统一成 {x} 再比较。"""

    return re.sub(r"\{[^}]+\}", "{x}", path)


def contract_rows() -> list[tuple[set[str], str, bool]]:
    """返回 [(方法集合, 路径, 是否标记已实现)]。"""

    rows: list[tuple[set[str], str, bool]] = []
    for line in CONTRACT.read_text(encoding="utf-8").splitlines():
        match = ROW_RE.match(line.strip())
        if not match:
            continue
        methods = {m.strip() for m in match.group("methods").split("/") if m.strip()}
        path = _norm(match.group("path").strip())
        rest = match.group("rest")
        done = bool(DONE_RE.search(rest))
        not_done = bool(NOT_DONE_RE.search(rest))
        if done or not_done:
            rows.append((methods, path, done))
    return rows


def app_routes() -> set[tuple[str, str]]:
    """应用实际提供的 (方法, 路径)。"""

    sys.path.insert(0, str(ROOT / "backend"))
    sys.path.insert(0, str(ROOT / "backend" / "app" / "packages"))

    from app.main import app  # noqa: E402

    prefix = "/api/v1"
    out: set[tuple[str, str]] = set()
    for route in _iter_routes(app):
        path = getattr(route, "path", "")
        methods = getattr(route, "methods", None)
        if not path or not methods or path in SKIP_PATHS:
            continue
        if path.startswith(prefix):
            path = path[len(prefix) :] or "/"
        path = _norm(path)
        out.update((m, path) for m in methods if m not in {"HEAD", "OPTIONS"})
    return out


def main() -> int:
    rows = contract_rows()
    routes = app_routes()

    missing: list[str] = []
    extra: list[str] = []
    stale: list[str] = []

    for methods, path, done in rows:
        contract_methods = {m for m in methods if m in {"GET", "POST", "PUT", "DELETE", "PATCH"}}
        hit = {m for m in contract_methods if (m, path) in routes}
        if done and not hit:
            missing.append(f"{'/'.join(sorted(contract_methods))} {path}（契约标已实现，代码里没有）")
        if not done and hit:
            stale.append(f"{'/'.join(sorted(hit))} {path}（契约标未实现，代码里其实有）")

    contract_paths = {path for _, path, _ in rows}
    for method, path in sorted(routes):
        if path not in contract_paths:
            extra.append(f"{method} {path}（代码里有，契约没写）")

    print(f"契约接口 {len(rows)} 条；应用路由 {len(routes)} 条")
    if missing:
        print("\n契约标了但代码没有：")
        for item in missing:
            print(f"  - {item}")
    if stale:
        print("\n契约标了未实现但代码有（该更新契约）：")
        for item in stale:
            print(f"  - {item}")
    if extra:
        print("\n代码里有但契约没写（该补契约）：")
        for item in extra:
            print(f"  - {item}")

    if missing or stale or extra:
        return 1
    print("\n契约与实现一致")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
