"""灌知识矩阵的演示数据：学习事件（做题情况 + 错因维度）。

用途：让「知识矩阵 → 归因 → 复习/习惯计划」在演示时真的有内容，
而不是一片"样本不足"。

用法：
    backend\\.venv\\Scripts\\python.exe tools\\seed_knowledge_demo.py --base http://127.0.0.1:8000

数据是**造出来的**（不含真实学生信息），只用于演示与答辩。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

#: (知识点, 是否正确, 难度, 错因维度, 距今天数)
EVENTS = [
    ("二次函数的图像与性质", True, "基础", "", 9),
    ("二次函数的图像与性质", False, "提高", "审题不清", 8),
    ("二次函数的图像与性质", False, "提高", "审题不清", 7),
    ("平面直角坐标系", False, "基础", "概念不清", 7),
    ("平面直角坐标系", False, "基础", "概念不清", 6),
    ("平面直角坐标系", True, "基础", "", 5),
    ("平面直角坐标系", False, "提高", "概念不清", 4),
    ("平面直角坐标系", False, "提高", "概念不清", 3),
    ("二次函数与动点综合", False, "挑战", "思路偏差", 3),
    ("二次函数与动点综合", False, "挑战", "思路偏差", 2),
    ("二次函数与动点综合", False, "提高", "审题不清", 2),
    ("二次函数与动点综合", True, "提高", "", 1),
    # 动点题要攒够样本（≥5 条）才会进入"薄弱"并触发归因，样本不足不下结论
    ("二次函数与动点综合", False, "挑战", "思路偏差", 1),
    ("二次函数与动点综合", False, "基础", "审题不清", 1),
    ("二次函数与动点综合", False, "提高", "思路偏差", 1),
    ("几何动点与轨迹", False, "提高", "思路偏差", 1),
    ("几何动点与轨迹", True, "基础", "", 1),
    ("函数图象与性质", True, "基础", "", 6),
    ("函数图象与性质", True, "提高", "", 5),
    ("函数图象与性质", False, "提高", "计算失误", 4),
    ("二次函数", True, "基础", "", 4),
    ("二次函数", False, "提高", "公式记错", 3),
    ("二次函数", False, "提高", "公式记错", 2),
    ("二次函数", True, "提高", "", 2),
    ("二次函数", True, "挑战", "", 1),
    ("平面直角坐标系", True, "基础", "", 1),
]


def call(base: str, path: str, payload: dict | None = None) -> tuple[int, dict]:
    url = f"{base.rstrip('/')}{path}"
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json; charset=utf-8"}
    if data is None:
        headers.pop("Content-Type")
    request = urllib.request.Request(
        url, data=data, headers=headers, method="POST" if data is not None else "GET"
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
    parser.add_argument("--student-id", default="student-01")
    parser.add_argument("--class-id", default="class-01")
    args = parser.parse_args()
    base = f"{args.base}{args.api_prefix}"

    now = datetime.now(timezone.utc)
    events = []
    for index, (point, correct, difficulty, dimension, days_ago) in enumerate(EVENTS):
        occurred = now - timedelta(days=days_ago, hours=index % 5)
        # 幂等键按内容算（而不是按序号），这样调整顺序不会把旧数据顶掉
        key = hashlib.md5(
            f"{point}|{correct}|{difficulty}|{dimension}|{days_ago}".encode("utf-8")
        ).hexdigest()[:12]
        events.append(
            {
                "student_id": args.student_id,
                "class_id": args.class_id,
                "subject": "数学",
                "knowledge_point": point,
                "question_id": f"demo-q-{key}",
                "event_type": "homework",
                "correct": correct,
                "difficulty": difficulty,
                "dimension": dimension,
                "duration_sec": 180 + index * 7,
                "score": 3 if correct else 0,
                "occurred_at": occurred.isoformat(),
                "idempotency_key": f"knowledge-demo-{key}",
            }
        )

    status, body = call(base, "/learning-events", {"events": events})
    if status != 200 or body.get("code") != 0:
        print(f"[学习事件] 上报失败：{body.get('message')}")
        return 1
    print(f"[学习事件] 写入 {body['data'].get('accepted')} 条，跳过 {body['data'].get('skipped')} 条")

    for kind in ("preview", "review", "habit"):
        status, body = call(
            base,
            "/knowledge/plans",
            {"student_id": args.student_id, "subject": "数学", "kind": kind},
        )
        if status != 200 or body.get("code") != 0:
            print(f"[计划·{kind}] 生成失败：{body.get('message')}")
            continue
        items = body["data"]["items"]
        print(f"[计划·{kind}] {len(items)} 条")
        for item in items[:3]:
            print(f"    · {item['title']} —— {item['reason'][:48]}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
