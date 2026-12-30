"""接口冒烟脚本：验证后端各域最小链路是否可用。

用法：
    python tools/smoke_api.py --base http://127.0.0.1:8000

覆盖：健康检查 → 资料上传 → AI 整理 → 检索 → 函数图绘图指令。
只依赖标准库（urllib），不额外安装依赖。
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid


def request(base: str, path: str, *, method: str = "GET", payload: dict | None = None) -> dict:
    url = f"{base.rstrip('/')}{path}"
    data = None
    headers = {}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return json.loads(exc.read().decode("utf-8"))


def upload(base: str, title: str, text: str) -> dict:
    """multipart 上传一份文本资料。"""

    boundary = uuid.uuid4().hex
    body = b""
    body += f"--{boundary}\r\n".encode()
    body += b'Content-Disposition: form-data; name="title"\r\n\r\n'
    body += title.encode("utf-8") + b"\r\n"
    body += f"--{boundary}\r\n".encode()
    body += b'Content-Disposition: form-data; name="subject"\r\n\r\n'
    body += "\u6570\u5b66".encode("utf-8") + b"\r\n"
    body += f"--{boundary}\r\n".encode()
    body += b'Content-Disposition: form-data; name="file"; filename="note.txt"\r\n'
    body += b"Content-Type: text/plain\r\n\r\n"
    body += text.encode("utf-8") + b"\r\n"
    body += f"--{boundary}--\r\n".encode()

    req = urllib.request.Request(
        f"{base.rstrip('/')}/api/v1/materials/upload",
        data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8000")
    args = parser.parse_args()

    failures = 0

    def check(name: str, ok: bool, detail: str = "") -> None:
        nonlocal failures
        mark = "OK " if ok else "FAIL"
        if not ok:
            failures += 1
        print(f"[{mark}] {name}{(' | ' + detail) if detail else ''}")

    health = request(args.base, "/api/v1/meta/health")
    check("健康检查", health.get("code") == 0, f"providers={health.get('data', {}).get('providers')}")

    text = (
        "二次函数的图像与性质\n\n"
        "抛物线 y = ax^2 + bx + c 开口向上，a > 0 时有最小值。\n"
        "对称轴公式 x = -b/(2a)，顶点坐标 (-b/(2a), (4ac-b^2)/(4a))。\n"
        "当判别式大于 0 时，方程与 x 轴有两个交点。\n"
    )
    uploaded = upload(args.base, "\u4e8c\u6b21\u51fd\u6570\u7b14\u8bb0", text)
    material_id = uploaded.get("data", {}).get("id", "")
    check("资料上传与解析", bool(material_id), f"material_id={material_id}")

    analysis = request(args.base, f"/api/v1/materials/{material_id}/analyze", method="POST", payload={"type": "summarize"})
    check(
        "AI 整理（结构化输出）",
        analysis.get("code") == 0,
        f"provider={analysis.get('data', {}).get('provider')} prompt={analysis.get('data', {}).get('prompt_version')}",
    )

    query = urllib.parse.quote("顶点")
    search = request(args.base, f"/api/v1/materials/search?q={query}&top_k=3")
    hits = search.get("data", [])
    check("跨资料检索", search.get("code") == 0 and len(hits) > 0, f"hits={len(hits)}")

    graph = request(
        args.base,
        "/api/v1/tools/function-graph",
        method="POST",
        payload={"expr": "y = x**2 - 3*x + 2", "label": "\u4e8c\u6b21\u51fd\u6570"},
    )
    data = graph.get("data", {})
    check(
        "函数图绘图指令",
        graph.get("code") == 0 and len(data.get("points", [])) > 0,
        f"points={len(data.get('points', []))} zeros={len(data.get('zeros', []))}",
    )

    print()
    print("全部通过" if failures == 0 else f"{failures} 项未通过")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
