"""灌入批改域演示数据：布置作业 → 学生提交 → 批改结果 → 教师复核 → 错题本。

用途：答辩演示、截图取素材、前后端联调时铺数据。

用法：
    backend\\.venv\\Scripts\\python.exe tools\\seed_grading_demo.py --base http://127.0.0.1:8000

说明：
- 需要后端已启动；
- 身份用请求头区分（认证域落地前的方式）：教师 teacher-01 / 学生 student-01；
- 重复跑会新建一份作业（幂等键每次不同），不会污染已有数据。
"""

from __future__ import annotations

import argparse
import json
import urllib.error
import urllib.request
import uuid

TEACHER = {"X-Student-Id": "teacher-01", "X-Role": "teacher"}
STUDENT = {"X-Student-Id": "student-01", "X-Role": "student"}

ASSIGNMENT = {
    "title": "第一章检测（数学）",
    "subject": "数学",
    "class_id": "class-01",
    "items": [
        {
            "question_type": "single_choice",
            "stem": "二次函数 y = x^2 - 4x + 3 的对称轴是（ ）",
            "options": [
                {"key": "A", "text": "x = 2"},
                {"key": "B", "text": "x = -2"},
                {"key": "C", "text": "x = 1"},
            ],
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
            "stem": "求二次函数 y = x^2 - 4x + 3 的顶点坐标与最小值。",
            "knowledge_point": "二次函数的图像与性质",
            "difficulty": "提高",
            "full_score": 8,
            "points": [
                {"point": "写出对称轴公式或配方过程", "score": 2},
                {"point": "求出顶点坐标 (2, -1)", "score": 3},
                {"point": "说明最小值为 -1", "score": 2},
                {"point": "过程书写规范、单位与符号正确", "score": 1},
            ],
        },
    ],
}

ANSWERS = {
    "1": "A",
    "2": "8",
    "3": "对称轴 x = -b/(2a) = 2，顶点是 (2, -1)，最小值是 -1。",
}


def call(
    base: str, path: str, payload: dict | None = None, headers: dict | None = None
) -> tuple[int, dict]:
    url = f"{base.rstrip('/')}{path}"
    data = None
    hdrs = dict(headers or {})
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        hdrs["Content-Type"] = "application/json; charset=utf-8"
    request = urllib.request.Request(
        url, data=data, headers=hdrs, method="POST" if data else "GET"
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        try:
            return exc.code, json.loads(exc.read().decode("utf-8"))
        except Exception:  # noqa: BLE001
            return exc.code, {}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8000")
    parser.add_argument("--api-prefix", default="/api/v1")
    parser.add_argument("--skip-review", action="store_true", help="不演示教师复核")
    args = parser.parse_args()
    base = f"{args.base}{args.api_prefix}"

    status, body = call(base, "/assignments", ASSIGNMENT, headers=TEACHER)
    if status != 200 or body.get("code") != 0:
        print(f"[作业] 布置失败：{body.get('message')}")
        return 1
    assignment_id = body["data"]["id"]
    print(f"[作业] 已布置：{body['data']['title']}（{assignment_id}），满分 {body['data']['full_score']}")

    status, body = call(
        base,
        f"/assignments/{assignment_id}/submissions",
        {"answers": ANSWERS, "idempotency_key": f"demo-{uuid.uuid4().hex[:8]}"},
        headers=STUDENT,
    )
    if status != 200 or body.get("code") != 0:
        print(f"[提交] 失败：{body.get('message')}")
        return 1
    task_id = body["data"]["grading_task_id"]
    print(f"[提交] 已提交，批改任务 {task_id}")

    status, body = call(base, f"/grading-tasks/{task_id}/result", headers=STUDENT)
    if status != 200 or body.get("code") != 0:
        print(f"[结果] 读取失败：{body.get('message')}")
        return 1
    result = body["data"]
    print(f"[结果] 总分 {result['total_score']} / {result['full_score']}，降级={result['degraded']}")
    for row in result["objective"]:
        print(f"       客观题 {row['item_no']}：{row['score']}/{row['full_score']}（{row['rule_id']}）")
    for row in result["subjective"]:
        print(
            f"       主观题 {row['item_no']}：参考分 {row['reference_score']}"
            f"，区间 {row['score_range']}，待复核={row['pending_review']}"
        )

    status, body = call(base, f"/grading-tasks/{task_id}/details", headers=STUDENT)
    if status == 200:
        for row in body["data"]["details"]:
            print(f"       依据 第{row['item_no']}题 · {row['point']} · 命中={row['hit']} · 「{row['evidence']}」")

    if not args.skip_review:
        status, body = call(
            base,
            f"/grading-results/{result['id']}/review",
            {"reviewer": "teacher-01", "final_score": 12, "comment": "过程书写再规范些"},
            headers=TEACHER,
        )
        if status == 200 and body.get("code") == 0:
            print(f"[复核] 教师复核后总分 {body['data']['total_score']}（原记录保留）")

    status, body = call(base, "/error-book", headers=STUDENT)
    if status == 200:
        print(f"[错题本] 当前 {len(body['data'])} 条")
        for row in body["data"][:3]:
            print(f"       {row['status']}：{row['question'][:28]}…（{row['wrong_reason']}）")

    print("\n批改域演示数据就绪")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
