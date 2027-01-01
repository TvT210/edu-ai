"""灌入演示数据：题库（已审）+ 资料（上传→整理）+ 试卷（组卷→导出）。

用途：本地自测、答辩演示、截图取素材。一条命令跑完整条链路。

用法：
    backend\\.venv\\Scripts\\python.exe tools\\seed_demo.py --base http://127.0.0.1:8000 --compose
    backend\\.venv\\Scripts\\python.exe tools\\seed_demo.py --base http://127.0.0.1:8000 --all

说明：
- 题目按题干去重，已存在就跳过；
- 资料用纯文本上传（不依赖外部文件），并可触发一次 AI 整理（Mock Provider 也能跑）；
- 组卷按题型配比抽题，配比不足会明确报错（不凑数）。
"""

from __future__ import annotations

import argparse
import json
import urllib.error
import urllib.request
import uuid

QUESTIONS = [
    {
        "subject": "数学",
        "knowledge_point": "一元二次方程",
        "question_type": "single_choice",
        "stem": "方程 $x^{2} - 3x + 2 = 0$ 的两根是（  ）",
        "options": [
            {"key": "A", "text": "1 和 2"},
            {"key": "B", "text": "1 和 3"},
            {"key": "C", "text": "2 和 3"},
        ],
        "answer": "A",
        "analysis": "因式分解得 $(x-1)(x-2)=0$。",
        "full_score": 3,
        "difficulty": "基础",
    },
    {
        "subject": "数学",
        "knowledge_point": "二次函数",
        "question_type": "single_choice",
        "stem": "函数 $y = x^{2} - 4x + 3$ 的对称轴是（  ）",
        "options": [
            {"key": "A", "text": "$x = 2$"},
            {"key": "B", "text": "$x = -2$"},
            {"key": "C", "text": "$x = 1$"},
        ],
        "answer": "A",
        "analysis": "对称轴 $x = -b/(2a) = 2$。",
        "full_score": 3,
        "difficulty": "提高",
    },
    {
        "subject": "数学",
        "knowledge_point": "二次函数",
        "question_type": "subjective",
        "stem": "已知二次函数 $y = x^{2} - 4x + 3$，求它的顶点坐标与最小值。",
        "options": [],
        "answer": "顶点 $(2, -1)$，最小值 $-1$",
        "analysis": "配方得 $y = (x-2)^{2} - 1$。",
        "full_score": 8,
        "difficulty": "挑战",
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
]

MATERIALS = {
    "二次函数笔记": """二次函数的图像与性质

抛物线 y = ax^2 + bx + c 开口向上，当 a > 0 时函数有最小值。
对称轴公式为 x = -b/(2a)，顶点坐标为 (-b/(2a), (4ac-b^2)/(4a))。
当判别式大于 0 时，方程与 x 轴有两个交点。
重点：掌握顶点式 y = a(x-h)^2 + k 的平移规律。
""",
    "一元二次方程练习": """一元二次方程的解法

因式分解法：x^2 - 3x + 2 = 0 可写成 (x-1)(x-2) = 0，所以两根为 1 和 2。
配方法：x^2 - 3x + 2 = 0 两边加 9/4 得 (x - 3/2)^2 = 1/4，所以 x = 1 或 2。
求根公式：x = (3 ± √(9 - 8)) / 2 = 1 或 2。
注意：实际题目里要先确认二次项系数不为 0。
""",
    "期中复习提纲": """期中复习提纲（数学）

一、函数与图像：二次函数的顶点式、对称轴、开口方向。
二、方程与不等式：一元二次方程的四种解法与根的判别式。
三、统计与概率：平均数、方差与古典概型。
重点：函数与方程的综合题，计算要规范、步骤要写全。
""",
}


def call(base: str, path: str, payload: dict | None = None) -> tuple[int, dict]:
    url = f"{base.rstrip('/')}{path}"
    data = None
    headers = {}
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers = {"Content-Type": "application/json; charset=utf-8"}
    request = urllib.request.Request(
        url, data=data, headers=headers, method="POST" if data else "GET"
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        try:
            return exc.code, json.loads(exc.read().decode("utf-8"))
        except Exception:  # noqa: BLE001
            return exc.code, {}


def upload(base: str, title: str, content: str, subject: str = "数学") -> tuple[int, dict]:
    """multipart 上传（标准库手写，不依赖 requests）。"""

    boundary = f"----edu-ai-{uuid.uuid4().hex}"
    filename = f"{title}.txt"
    parts: list[bytes] = []

    def field(name: str, value: str) -> None:
        parts.append(
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"\r\n\r\n{value}\r\n".encode(
                "utf-8"
            )
        )

    field("title", title)
    field("subject", subject)
    parts.append(
        (
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{filename}\"\r\n"
            "Content-Type: text/plain\r\n\r\n"
        ).encode("utf-8")
    )
    parts.append(content.encode("utf-8"))
    parts.append(f"\r\n--{boundary}--\r\n".encode("utf-8"))

    request = urllib.request.Request(
        f"{base.rstrip('/')}/materials/upload",
        data=b"".join(parts),
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        try:
            return exc.code, json.loads(exc.read().decode("utf-8"))
        except Exception:  # noqa: BLE001
            return exc.code, {}


def seed_questions(base: str, api: str) -> int:
    status, body = call(base, "/questions?limit=200")
    rows = body.get("data", []) if status == 200 else []
    existing = {q["stem"]: q for q in rows}

    created = 0
    for question in QUESTIONS:
        found = existing.get(question["stem"])
        if found is not None:
            # 已经在库里：待审的补一次审题（重复跑脚本要幂等）
            if found.get("status") == "draft":
                status, review_body = call(
                    base,
                    f"/questions/{found['id']}/review",
                    {
                        "reviewer": "teacher-01",
                        "conclusion": "pass",
                        "comment": "演示数据，直接通过",
                    },
                )
                if status == 200 and review_body.get("code") == 0:
                    print(f"[题目] 已存在，补审题：{question['stem'][:22]}…")
                else:
                    print(f"[题目] 审题失败：{review_body.get('message')}")
            continue
        status, body = call(base, "/questions", question)
        if status != 200 or body.get("code") != 0:
            print(f"[题目] 入库失败：{body.get('message')}")
            continue
        question_id = body["data"]["id"]
        status, review_body = call(
            base,
            f"/questions/{question_id}/review",
            {"reviewer": "teacher-01", "conclusion": "pass", "comment": "演示数据，直接通过"},
        )
        if status != 200 or review_body.get("code") != 0:
            print(f"[题目] 审题失败：{review_body.get('message')}")
            continue
        created += 1
        print(f"[题目] 已入库并审题：{question['stem'][:22]}…")
    return created


def seed_materials(base: str, api: str, *, analyze: bool) -> int:
    status, body = call(base, "/materials?limit=100")
    rows = body.get("data") or []
    existing = {m["title"]: m.get("id", "") for m in rows}

    created = 0
    for title, content in MATERIALS.items():
        material_id = existing.get(title, "")
        if material_id:
            print(f"[资料] 已存在：{title}")
        else:
            status, body = upload(base, title, content)
            if status != 200 or body.get("code") != 0:
                print(f"[资料] 上传失败：{body.get('message')}")
                continue
            material_id = body["data"]["id"]
            created += 1
            print(f"[资料] 已上传：{title}")

        if not analyze or not material_id:
            continue

        # 已有整理结果就不重复整理（保持幂等）
        status, body = call(base, f"/materials/{material_id}/analyses")
        if status == 200 and body.get("data"):
            print(f"[资料] 已有整理结果，跳过：{title}")
            continue
        status, body = call(
            base, f"/materials/{material_id}/analyze", {"type": "summarize"}
        )
        if status == 200 and body.get("code") == 0:
            kept = len(body["data"]["result"].get("knowledge_points", []))
            print(f"[资料] 已整理（引用逐字校验后保留 {kept} 条要点）")
        else:
            print(f"[资料] 整理未完成：{body.get('message')}")
    return created


def compose_and_export(base: str, api: str) -> None:
    blueprint = {
        "items": [
            {"question_type": "single_choice", "count": 2, "score": 3},
            {"question_type": "fill_blank", "count": 1, "score": 4},
            {"question_type": "subjective", "count": 1, "score": 8},
        ],
        "difficulty_ratio": {"基础": 50, "提高": 50, "挑战": 0},
        "knowledge_points": [],
    }
    status, body = call(
        base,
        "/papers/compose",
        {"title": "期中测试卷（数学）", "subject": "数学", "blueprint": blueprint},
    )
    if status != 200 or body.get("code") != 0:
        print(f"[组卷] 失败：{body.get('message')}（配比不足时是正常的）")
        return
    paper = body["data"]
    print(f"[组卷] {paper['title']}：{len(paper['items'])} 题，满分 {paper['total_score']} 分")

    status, body = call(
        base, f"/papers/{paper['id']}/export", {"format": "docx", "include_answers": True}
    )
    if status == 200 and body.get("code") == 0:
        print(f"[导出] {body['data']['filename']} → {body['data']['download_url']}")
    else:
        print(f"[导出] 失败：{body.get('message')}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8000")
    parser.add_argument("--api-prefix", default="/api/v1")
    parser.add_argument("--reviewer", default="teacher-01")
    parser.add_argument("--compose", action="store_true", help="顺手组一份卷并导出 docx")
    parser.add_argument("--all", action="store_true", help="题库 + 资料 + 整理 + 组卷导出")
    args = parser.parse_args()
    base = f"{args.base}{args.api_prefix}"

    questions = seed_questions(base, args.api_prefix)
    materials = seed_materials(base, args.api_prefix, analyze=args.all)
    print(f"\n完成：新增题目 {questions} 道，资料 {materials} 份")

    if args.compose or args.all:
        compose_and_export(base, args.api_prefix)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
