"""真实 AI 批改冒烟：用配置的云端模型（当前是 MiniMax）给一份主观题作答打分。

用法：
    backend\\.venv\\Scripts\\python.exe tools\\smoke_grading_minimax.py --base http://127.0.0.1:8000

打印：参考分、分数区间、逐条评分要点（命中/证据/规则编号）、是否降级、模型留痕。
密钥从环境变量读（配置里写的是 ${MINIMAX_API_KEY}），**不会打印密钥本身**。
"""

from __future__ import annotations

import argparse
import json
import time
import urllib.error
import urllib.parse
import urllib.request

TEACHER = {"X-Student-Id": "teacher-01", "X-Role": "teacher"}
STUDENT = {"X-Student-Id": "student-01", "X-Role": "student"}

#: 一道有标准评分要点的主观题 + 一份学生作答（含一处错误步骤）
ASSIGNMENT = {
    "title": "AI 批改冒烟（二次函数顶点）",
    "subject": "数学",
    "class_id": "class-smoke",
    "items": [
        {
            "question_type": "subjective",
            "stem": "已知二次函数 $y = x^{2} - 4x + 3$，求它的顶点坐标与最小值，并写出对称轴。",
            "answer": "顶点 $(2, -1)$，对称轴 $x = 2$，最小值 $-1$",
            "analysis": "配方得 $y = (x-2)^{2} - 1$。",
            "knowledge_point": "二次函数",
            "difficulty": "提高",
            "full_score": 8,
            "points": [
                {"point": "用配方或顶点公式求出顶点坐标 (2, -1)", "score": 3},
                {"point": "写出对称轴 x = 2", "score": 2},
                {"point": "说明最小值为 -1", "score": 2},
                {"point": "过程书写规范、符号与单位正确", "score": 1},
            ],
        }
    ],
}

ANSWER = (
    "把 y = x^2 - 4x + 3 配方：y = (x-2)^2 - 1，"
    "所以顶点是 (2, -1)，对称轴是 x = 2，最小值是 -1。"
)

#: 同一个题目的**错误作答**：顶点坐标写错（写成 (2, 1)），过程也没写配方
WRONG_ANSWER = (
    "由对称轴公式 x = -b/(2a) = 2 得顶点横坐标是 2，"
    "代入得顶点是 (2, 1)，所以最小值是 1。"
)


def call(base: str, path: str, payload=None, headers=None, method=None):
    url = f"{base.rstrip('/')}{path}"
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    hdrs = dict(headers or {})
    if data is not None:
        hdrs["Content-Type"] = "application/json; charset=utf-8"
    request = urllib.request.Request(
        url, data=data, headers=hdrs, method=method or ("POST" if data is not None else "GET")
    )
    try:
        with urllib.request.urlopen(request, timeout=180) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return {"code": exc.code, "message": raw[:300]}
    except urllib.error.URLError as exc:
        return {"code": -1, "message": str(exc)}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8000")
    parser.add_argument("--api-prefix", default="/api/v1")
    args = parser.parse_args()
    base = f"{args.base}{args.api_prefix}"

    # 1) 当前用的模型
    runs_before = call(base, "/ai/runs?limit=1", headers=TEACHER)
    print("=== 模型接入 ===")
    print(f"服务可达：{runs_before.get('code') == 0}")

    # 2) 布置作业
    created = call(base, "/assignments", ASSIGNMENT, headers=TEACHER)
    if created.get("code") != 0:
        print(f"[布置作业] 失败：{created.get('message')}")
        return 1
    assignment_id = created["data"]["id"]
    print(f"[布置作业] {assignment_id}")

    # 3) 学生提交（触发 AI 批改）
    started = time.time()
    submitted = call(
        base,
        f"/assignments/{assignment_id}/submissions",
        {"answers": {"1": ANSWER}, "idempotency_key": f"minimax-smoke-{time.time_ns()}"},
        headers=STUDENT,
    )
    elapsed = time.time() - started
    if submitted.get("code") != 0:
        print(f"[提交] 失败：{submitted.get('message')}")
        return 1
    task_id = submitted["data"]["grading_task_id"]
    print(f"[提交] 批改任务 {task_id}（耗时 {elapsed:.1f}s）")

    # 4) 结果
    result = call(base, f"/grading-tasks/{task_id}/result", headers=STUDENT)
    if result.get("code") != 0:
        print(f"[结果] 失败：{result.get('message')}")
        return 1
    data = result["data"]
    print("\n=== 批改结果 ===")
    print(f"总分 {data['total_score']} / {data['full_score']}；降级={data['degraded']}")
    if data.get("degrade_reason"):
        print(f"降级原因：{data['degrade_reason']}")
    for row in data["subjective"]:
        print(f"主观题 {row['item_no']}：参考分 {row['reference_score']}，区间 {row['score_range']}，待复核={row['pending_review']}")

    details = call(base, f"/grading-tasks/{task_id}/details", headers=STUDENT)
    print("\n=== 逐步评分依据 ===")
    for row in details["data"]["details"]:
        mark = "✓" if row["hit"] else "✗"
        print(f" {mark} 第{row['item_no']}题 · {row['point']}")
        print(f"     证据「{row['evidence']}」 得分 {row['score']}/{row['full_score']} · {row['rule_id']} · 来源 {row['source']}")

    # 5) 模型留痕
    runs = call(base, "/ai/runs?task=grading.subjective&limit=1", headers=TEACHER)
    print("\n=== 模型留痕 ===")
    for run in (runs.get("data") or [])[:1]:
        print(f"provider={run.get('provider')} model={run.get('model')} "
              f"耗时={run.get('latency_ms')}ms prompt={run.get('prompt_version')} "
              f"状态={run.get('status')} 重试={run.get('attempts')}")

    degraded = bool(data.get("degraded"))
    print("\n结论：" + ("AI 批改已生效（未降级）" if not degraded else "走了降级（规则分），模型不可用或输出不合规"))

    # 6) 反例：答错的同一题必须扣分（AI 不能"一律给满分"）
    wrong = call(
        base,
        f"/assignments/{assignment_id}/submissions",
        {"answers": {"1": WRONG_ANSWER}, "idempotency_key": f"minimax-smoke-wrong-{time.time_ns()}"},
        headers=STUDENT,
    )
    if wrong.get("code") != 0:
        print(f"[反例] 提交失败：{wrong.get('message')}")
        return 1
    wrong_task = wrong["data"]["grading_task_id"]
    wrong_result = call(base, f"/grading-tasks/{wrong_task}/result", headers=STUDENT)["data"]
    wrong_details = call(base, f"/grading-tasks/{wrong_task}/details", headers=STUDENT)["data"]
    print("\n=== 反例：答错的同一题 ===")
    print(f"参考分 {wrong_result['subjective'][0]['reference_score']} / 满分 8")
    for row in wrong_details["details"]:
        mark = "✓" if row["hit"] else "✗"
        print(f" {mark} {row['point']} —— 得分 {row['score']}/{row['full_score']}"
              + (f" 证据「{row['evidence']}」" if row["evidence"] else ""))
    if wrong_result["subjective"][0]["reference_score"] >= 8:
        print("!! 答错仍给满分，判分不可信")
        return 1
    print("答错已扣分：判分可信")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
