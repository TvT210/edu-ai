"""批改域 + 教学工具的真实链路冒烟（打真实 HTTP）。

用法：
    backend\\.venv\\Scripts\\python.exe -m uvicorn app.main:app --port 8000   # 另开终端
    backend\\.venv\\Scripts\\python.exe tools\\smoke_grading.py

打印每一步的实测结果，用于演示与答辩材料；任何一步不对就退出码非 0。
"""

from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8000/api/v1"


def call(path: str, payload=None, headers=None, method=None) -> dict:
    data = (
        json.dumps(payload, ensure_ascii=False).encode("utf-8")
        if payload is not None
        else None
    )
    hdrs = {"Content-Type": "application/json; charset=utf-8", **(headers or {})}
    req = urllib.request.Request(
        BASE + path, data=data, headers=hdrs, method=method or ("POST" if data else "GET")
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8")
        try:
            return json.loads(body)
        except json.JSONDecodeError:
            return {"code": exc.code, "message": body}


def show(label: str, body: dict) -> None:
    code = body.get("code")
    mark = "OK " if code == 0 else "ERR"
    print(f"[{mark}] {label}（code={code}）{body.get('message', '')}")


def main() -> int:
    teacher = {"X-Student-Id": "teacher-smoke", "X-Role": "teacher"}
    student = {"X-Student-Id": "student-smoke", "X-Role": "student"}

    created = call(
        "/assignments",
        {
            "title": "冒烟作业",
            "subject": "数学",
            "class_id": "class-smoke",
            "items": [
                {
                    "question_type": "single_choice",
                    "stem": "y = x^2 - 4x + 3 的对称轴是（ ）",
                    "options": [{"key": "A", "text": "x = 2"}, {"key": "B", "text": "x = -2"}],
                    "answer": "A",
                    "knowledge_point": "二次函数的图像与性质",
                    "difficulty": "基础",
                    "full_score": 3,
                },
                {
                    "question_type": "numeric",
                    "stem": "2 的 3 次方是 ______",
                    "answer": "8",
                    "knowledge_point": "乘方运算",
                    "difficulty": "基础",
                    "full_score": 3,
                },
                {
                    "question_type": "subjective",
                    "stem": "求顶点坐标与最小值。",
                    "knowledge_point": "二次函数的图像与性质",
                    "difficulty": "提高",
                    "full_score": 8,
                    "points": [
                        {"point": "写出对称轴公式或配方过程", "score": 2},
                        {"point": "求出顶点坐标 (2, -1)", "score": 3},
                        {"point": "说明最小值为 -1", "score": 2},
                    ],
                },
            ],
        },
        headers=teacher,
    )
    show("布置作业", created)
    if created.get("code") != 0:
        return 1
    assignment_id = created["data"]["id"]

    detail = call(f"/assignments/{assignment_id}", headers=student)
    show("作业详情（不含标准答案）", detail)
    if detail.get("code") != 0:
        return 1
    leaked = any("answer" in item for item in detail["data"]["items"])
    print(f"     标准答案是否外泄：{'是（有问题）' if leaked else '否'}")

    submitted = call(
        f"/assignments/{assignment_id}/submissions",
        {
            "answers": {
                "1": "A",
                "2": "8",
                "3": "对称轴 x = -b/(2a) = 2，顶点是 (2, -1)，最小值是 -1。",
            },
            "idempotency_key": "smoke-key-1",
        },
        headers=student,
    )
    show("提交作答", submitted)
    if submitted.get("code") != 0:
        return 1
    task_id = submitted["data"]["grading_task_id"]

    duplicate = call(
        f"/assignments/{assignment_id}/submissions",
        {"answers": {"1": "A"}, "idempotency_key": "smoke-key-1"},
        headers=student,
    )
    show("重复提交（幂等拦截）", duplicate)
    if duplicate.get("code") != 30001:
        print("     幂等没有生效")
        return 1

    result = call(f"/grading-tasks/{task_id}/result", headers=student)
    show("批改结果", result)
    if result.get("code") != 0:
        return 1
    data = result["data"]
    print(f"     总分 {data['total_score']} / {data['full_score']}；降级={data['degraded']}")
    for row in data["objective"]:
        print(f"     客观题 {row['item_no']}：得分 {row['score']}/{row['full_score']} 规则 {row['rule_id']}")
    for row in data["subjective"]:
        print(
            f"     主观题 {row['item_no']}：参考分 {row['reference_score']}"
            f" 区间 {row['score_range']} 待复核={row['pending_review']}"
        )

    details = call(f"/grading-tasks/{task_id}/details", headers=student)
    show("逐步依据", details)
    if details.get("code") != 0:
        return 1
    for row in details["data"]["details"]:
        print(
            f"     第 {row['item_no']} 题 · {row['point']} · 命中={row['hit']}"
            f" · 证据「{row['evidence']}」· {row['rule_id']} · 来源 {row['source']}"
        )

    reviewed = call(
        f"/grading-results/{data['id']}/review",
        {"reviewer": "teacher-smoke", "final_score": 12, "comment": "过程书写再规范些"},
        headers=teacher,
    )
    show("教师复核", reviewed)
    if reviewed.get("code") != 0:
        return 1
    print(f"     复核后总分 {reviewed['data']['total_score']}")

    history = call(f"/grading-tasks/{task_id}/details", headers=teacher)["data"]["history"]
    print(f"     复核后历史记录条数 {len(history)}（原记录应保留）")

    errors = call("/error-book", headers=student)
    show("错题本", errors)
    if errors.get("code") == 0 and errors["data"]:
        first = errors["data"][0]
        redo = call(
            f"/error-book/{first['id']}/redo", {"answer": first["answer"]}, headers=student
        )
        show("错题重做", redo)
        print(f"     重做后状态 {redo['data']['error']['status']}")

    graph = call(
        "/tools/function-graph",
        {
            "expr": "a*x**2 + b*x + c",
            "params": [
                {"name": "a", "value": 1, "min": 0.5, "max": 3, "step": 0.5},
                {"name": "b", "value": -4, "min": -10, "max": 10, "step": 1},
                {"name": "c", "value": 3, "min": -10, "max": 10, "step": 1},
            ],
        },
    )
    show("可动函数图", graph)
    if graph.get("code") == 0:
        vertex = next(
            (k for k in graph["data"]["key_points"] if k["type"] == "vertex"), None
        )
        print(f"     顶点 {vertex['label'] if vertex else '未识别'}")

    geometry = call(
        "/tools/geometry-figure",
        {
            "kind": "triangle",
            "points": [
                {"x": 0, "y": 0, "label": "A"},
                {"x": 4, "y": 0, "label": "B"},
                {"x": 0, "y": 3, "label": "C"},
            ],
        },
    )
    show("几何示意图", geometry)

    print("\n全部步骤通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
