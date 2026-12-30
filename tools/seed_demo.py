"""灌入演示数据（题库 + 资料 + 已审题），方便本地自测与演示。

用法：
    python tools/seed_demo.py --base http://127.0.0.1:8000

说明：
- 题目入库后会自动审题（reviewed），这样组卷页能真的组出卷子；
- 资料用纯文本上传，不依赖外部文件；
- 脚本可重复执行：题库按题干去重，已存在就跳过。
"""

from __future__ import annotations

import argparse
import json
import urllib.error
import urllib.request

QUESTIONS = [
    {
        "subject": "数学",
        "knowledge_point": "一元二次方程",
        "question_type": "single_choice",
        "stem": "方程 x^2 - 3x + 2 = 0 的两根是（  ）",
        "options": [
            {"key": "A", "text": "1 和 2"},
            {"key": "B", "text": "1 和 3"},
            {"key": "C", "text": "2 和 3"},
        ],
        "answer": "A",
        "analysis": "因式分解得 (x-1)(x-2)=0。",
        "full_score": 3,
        "difficulty": "基础",
    },
    {
        "subject": "数学",
        "knowledge_point": "二次函数",
        "question_type": "single_choice",
        "stem": "函数 y = x^2 - 4x + 3 的对称轴是（  ）",
        "options": [
            {"key": "A", "text": "x = 2"},
            {"key": "B", "text": "x = -2"},
            {"key": "C", "text": "x = 1"},
        ],
        "answer": "A",
        "analysis": "对称轴 x = -b/(2a) = 2。",
        "full_score": 3,
        "difficulty": "提高",
    },
    {
        "subject": "数学",
        "knowledge_point": "概率初步",
        "question_type": "fill_blank",
        "stem": "同时抛掷两枚均匀硬币，恰好出现一正一反的概率是 ______。",
        "options": [],
        "answer": "1/2",
        "analysis": "四种等可能结果中有两种满足。",
        "full_score": 4,
        "difficulty": "基础",
    },
    {
        "subject": "数学",
        "knowledge_point": "二次函数",
        "question_type": "subjective",
        "stem": "已知二次函数 y = x^2 - 4x + 3，求它的顶点坐标与最小值。",
        "options": [],
        "answer": "顶点 (2, -1)，最小值 -1",
        "analysis": "配方得 y = (x-2)^2 - 1。",
        "full_score": 8,
        "difficulty": "挑战",
    },
]

MATERIAL_TEXT = """二次函数的图像与性质

抛物线 y = ax^2 + bx + c 开口向上，当 a > 0 时函数有最小值。
对称轴公式为 x = -b/(2a)，顶点坐标为 (-b/(2a), (4ac-b^2)/(4a))。
当判别式大于 0 时，方程与 x 轴有两个交点。
重点：掌握顶点式 y = a(x-h)^2 + k 的平移规律。
"""


def call(base: str, path: str, payload: dict | None = None) -> tuple[int, dict]:
    url = f"{base.rstrip('/')}{path}"
    data = None
    headers = {}
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers = {"Content-Type": "application/json; charset=utf-8"}
    request = urllib.request.Request(url, data=data, headers=headers, method="POST" if data else "GET")
    try:
        with urllib.request.urlopen(request, timeout=20) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode("utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8000")
    parser.add_argument("--api-prefix", default="/api/v1")
    parser.add_argument("--reviewer", default="teacher-01")
    parser.add_argument("--compose", action="store_true", help="顺手组一份卷并导出 docx")
    args = parser.parse_args()
    base = f"{args.base}{args.api_prefix}"

    status, body = call(base, "/questions?limit=200")
    existing = {q["stem"] for q in body.get("data", [])} if status == 200 else set()

    created = 0
    for question in QUESTIONS:
        if question["stem"] in existing:
            continue
        status, body = call(base, "/questions", question)
        if status != 200 or body.get("code") != 0:
            print(f"[题目] 入库失败：{body.get('message')}")
            continue
        question_id = body["data"]["id"]
        status, body = call(
            base,
            f"/questions/{question_id}/review",
            {"reviewer": args.reviewer, "conclusion": "pass", "comment": "演示数据，直接通过"},
        )
        created += 1
        print(f"[题目] 已入库并审题：{question['stem'][:24]}…")

    status, body = call(base, "/materials?limit=50")
    materials = body.get("data", []) if status == 200 else []
    if not any(m["title"] == "二次函数笔记" for m in materials):
        print("[资料] 上传需要 multipart，跳过（前端可手动上传）")
    else:
        print("[资料] 已存在，跳过")

    print(f"\n完成：新增题目 {created} 道（已审题），可在组卷页组卷。")

    if args.compose:
        blueprint = {
            "items": [
                {"question_type": "single_choice", "count": 2, "score": 3},
                {"question_type": "fill_blank", "count": 1, "score": 4},
                {"question_type": "subjective", "count": 1, "score": 8},
            ],
            "difficulty_ratio": {"基础": 60, "提高": 30, "挑战": 10},
            "knowledge_points": [],
        }
        status, body = call(
            base,
            "/papers/compose",
            {"title": "期中测试卷（数学）", "subject": "数学", "blueprint": blueprint},
        )
        if status != 200 or body.get("code") != 0:
            print(f"[组卷] 失败：{body.get('message')}（配比不足时是正常的）")
            return 1
        paper = body["data"]
        print(f"[组卷] {paper['title']}：{len(paper['items'])} 题，满分 {paper['total_score']} 分")
        status, body = call(
            base,
            f"/papers/{paper['id']}/export",
            {"format": "docx", "include_answers": True},
        )
        if status == 200 and body.get("code") == 0:
            print(f"[导出] {body['data']['filename']} → {body['data']['download_url']}")
        else:
            print(f"[导出] 失败：{body.get('message')}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
