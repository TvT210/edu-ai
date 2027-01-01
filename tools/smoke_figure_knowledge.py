"""新能力的真实链路冒烟：复合制图 + LaTeX 题目 + 知识矩阵与计划。

用法：
    backend\\.venv\\Scripts\\python.exe -m uvicorn app.main:app --port 8000   # 另开终端
    backend\\.venv\\Scripts\\python.exe tools\\smoke_figure_knowledge.py

逐步打印实测结果；任何一步不符合预期就退出码非 0。
"""

from __future__ import annotations

import json
import sys
import urllib.error
import urllib.parse
import urllib.request

BASE = "http://127.0.0.1:8000/api/v1"
TEACHER = {"X-Student-Id": "teacher-01", "X-Role": "teacher"}
STUDENT = {"X-Student-Id": "student-01", "X-Role": "student"}

FIGURE_SPEC = {
    "kind": "coordinate",
    "title": "抛物线与直线",
    "axes": {"x": {"min": -10, "max": 10, "label": "x"}, "y": {"min": -10, "max": 10, "label": "y"}},
    "functions": [
        {"id": "f1", "expr": "x**2 - 3*x + 2", "label": "y = x^2 - 3x + 2", "token": "primary"},
        {"id": "f2", "expr": "2*x + 1", "label": "y = 2x + 1", "token": "accent"},
    ],
    "points": [{"id": "A", "x": 1, "y": 0, "label": "A", "token": "accent"}],
}


def call(path: str, payload=None, headers=None):
    url = BASE + path
    if "?" in path:
        base, query = path.split("?", 1)
        parts = []
        for item in query.split("&"):
            key, _, value = item.partition("=")
            parts.append(f"{key}={urllib.parse.quote(value)}")
        path = base + "?" + "&".join(parts)
        url = BASE + path
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    hdrs = dict(headers or {})
    if data is not None:
        hdrs["Content-Type"] = "application/json; charset=utf-8"
    request = urllib.request.Request(
        url, data=data, headers=hdrs, method="POST" if data is not None else "GET"
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8")
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return {"code": exc.code, "message": raw[:200]}
    except urllib.error.URLError as exc:
        return {"code": -1, "message": str(exc)}


def show(label: str, body: dict, expect: int = 0) -> bool:
    code = body.get("code")
    ok = code == expect
    print(f"[{'OK ' if ok else 'ERR'}] {label:<24} code={code} {body.get('message', '')[:60]}")
    return ok


def main() -> int:
    failed = 0

    # 1) 复合图
    body = call("/tools/figure", FIGURE_SPEC)
    if not show("复合制图", body):
        failed += 1
    else:
        data = body["data"]
        print(f"     函数 {len(data['functions'])} 条，交点 {len(data['intersections'])} 个")
        print(f"     f1 零点 {data['functions'][0]['zeros']}，关键点 {len(data['functions'][0]['key_points'])} 个")
        if not data["functions"][0]["points"] or not data["intersections"]:
            print("     采样点或交点为空")
            failed += 1

    # 2) 从题干推图
    body = call(
        "/tools/figure/from-text",
        {"text": "已知函数 y=x^2-3x+2，求它的零点。", "subject": "数学"},
        headers=STUDENT,
    )
    if not show("从题干推图", body):
        failed += 1
    else:
        print(f"     来源 {body['data'].get('source')}，降级={body['data'].get('degraded')}")
        zeros = body["data"]["figure"]["functions"][0]["zeros"]
        print(f"     推出零点 {zeros}")
        if not zeros:
            failed += 1

    # 3) 理科题目：LaTeX 合规 + 配图
    body = call(
        "/questions",
        {
            "subject": "数学",
            "knowledge_point": "二次函数",
            "question_type": "single_choice",
            "stem": "函数 $y = x^{2} - 4x + 3$ 的对称轴是（  ）",
            "options": [
                {"key": "A", "text": "$x = 2$"},
                {"key": "B", "text": "$x = -2$"},
            ],
            "answer": "A",
            "analysis": "对称轴 $x = -b/(2a) = 2$。",
            "full_score": 3,
            "difficulty": "基础",
            "figure": FIGURE_SPEC,
        },
        headers=TEACHER,
    )
    if not show("录入带图题目", body):
        failed += 1
    else:
        data = body["data"]
        print(f"     stem_plain={data['stem_plain']!r}")
        print(f"     配图函数 {len(data['figure'].get('functions', []))} 条，采样点已算好")
        if not data.get("stem_plain"):
            failed += 1

    # 4) 裸公式要被拦下（理科 LaTeX 规范）
    body = call(
        "/questions",
        {
            "subject": "数学",
            "question_type": "single_choice",
            "stem": "函数 y = x^2 - 4x + 3 的对称轴是（  ）",
            "options": [{"key": "A", "text": "x = 2"}],
            "answer": "A",
            "full_score": 3,
        },
        headers=TEACHER,
    )
    if not show("裸公式被拦（期望 10001）", body, expect=10001):
        failed += 1
    else:
        print(f"     原因：{body['message'][:90]}")

    # 5) 知识矩阵
    for label, path in [
        ("知识点列表", "/knowledge/points?subject=数学"),
        ("知识矩阵", "/knowledge/matrix?student_id=student-01&subject=数学"),
        ("归因", "/knowledge/diagnoses?student_id=student-01&subject=数学"),
        ("前置关系图", "/knowledge/graph?subject=数学"),
    ]:
        body = call(path, headers=STUDENT)
        if not show(label, body):
            failed += 1
        else:
            data = body["data"]
            size = len(data) if isinstance(data, list) else (
                len(data.get("cells", [])) or len(data.get("items", [])) or len(data.get("nodes", []))
            )
            print(f"     条目 {size}")

    # 6) 三类计划
    for kind in ("preview", "review", "habit"):
        body = call(
            "/knowledge/plans",
            {"student_id": "student-01", "subject": "数学", "kind": kind},
            headers=STUDENT,
        )
        if not show(f"生成计划 · {kind}", body):
            failed += 1
        else:
            items = body["data"]["items"]
            print(f"     计划 {len(items)} 条：{items[0]['title'] if items else '（空）'}")

    print("\n全部步骤通过" if not failed else f"\n有 {failed} 步不符合预期")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
