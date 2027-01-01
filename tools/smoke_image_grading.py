"""图片批改真实链路冒烟：上传作业照片 → 等批改 → 打印讲解解析。

用法：
    backend\\.venv\\Scripts\\python.exe tools\\smoke_image_grading.py \
        --image backend/data/uploads/sample_homework.jpg

样例图可用 tools/make_sample_homework.py 生成（本地生成，不联网）。
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

BASE = "http://127.0.0.1:8000/api/v1"
STUDENT = {"X-Student-Id": "student-01", "X-Role": "student"}


def post_multipart(url: str, image: Path, subject: str, grade: str) -> dict:
    boundary = f"----edu-ai-{uuid.uuid4().hex}"
    mime = mimetypes.guess_type(image.name)[0] or "image/jpeg"
    parts: list[bytes] = []

    def field(name: str, value: str) -> None:
        parts.append(
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"\r\n\r\n{value}\r\n".encode()
        )

    field("subject", subject)
    field("grade", grade)
    parts.append(
        (
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"image\"; "
            f"filename=\"{image.name}\"\r\nContent-Type: {mime}\r\n\r\n"
        ).encode()
    )
    parts.append(image.read_bytes())
    parts.append(f"\r\n--{boundary}--\r\n".encode())

    req = urllib.request.Request(
        url,
        data=b"".join(parts),
        headers={
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            **STUDENT,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return json.loads(exc.read().decode("utf-8"))


def get(url: str) -> dict:
    req = urllib.request.Request(url, headers=STUDENT)
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8"))["data"]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default=BASE)
    parser.add_argument("--image", default="backend/data/uploads/sample_homework.jpg")
    parser.add_argument("--subject", default="数学")
    parser.add_argument("--grade", default="九年级")
    parser.add_argument("--timeout", type=float, default=150.0)
    args = parser.parse_args()

    image = Path(args.image)
    if not image.exists():
        print(f"图片不存在：{image}（先用 tools/make_sample_homework.py 生成）")
        return 1

    created = post_multipart(
        f"{args.base.rstrip('/')}/grading/images", image, args.subject, args.grade
    )
    if created.get("code") != 0:
        print(f"[上传] 失败：{created.get('message')}")
        return 1
    grading_id = created["data"]["id"]
    print(f"[上传] {image.name} → 任务 {grading_id}（{image.stat().st_size // 1024} KB）")

    started = time.time()
    last = ""
    while time.time() - started < args.timeout:
        data = get(f"{args.base.rstrip('/')}/grading/images/{urllib.parse.quote(grading_id)}")
        status = data.get("status")
        if status != last:
            print(f"  状态：{status}（{time.time() - started:.1f}s）")
            last = status
        if status == "done":
            result = data.get("result") or {}
            print("\n=== 图片批改结果 ===")
            print(f"总分 {result.get('total_score')} / {result.get('full_score')}（得分率 {result.get('score_rate')}%）")
            print(f"模型：{result.get('ai_provider')} / {result.get('ai_model')}")
            if result.get("recognition_warning"):
                print(f"提醒：{result['recognition_warning']}")
            for q in result.get("questions", []):
                mark = "✓" if q.get("correct") else "✗"
                print(f"\n {mark} 第{q.get('item_no')}题 [{q.get('knowledge_point')}] {q.get('score')}/{q.get('full_score')} 分")
                print(f"   题干：{q.get('stem')}")
                print(f"   标准答案：{q.get('answer')}")
                print(f"   学生作答：{q.get('student_answer')}")
                if q.get("evidence"):
                    print(f"   判分依据：「{q['evidence']}」")
                if q.get("error_type") and q.get("error_type") != "无":
                    print(f"   错因：{q['error_type']}")
                if q.get("analysis"):
                    print(f"   讲解：{q['analysis'][:220]}")
            if result.get("summary"):
                print(f"\n=== 整体评语 ===\n{result['summary']}")
            for s in result.get("suggestions", []):
                print(f"· 建议：{s}")
            for p in result.get("practice", []):
                print(f"· 举一反三：{p.get('title')} —— {p.get('hint')}")
            return 0
        if status == "failed":
            print(f"[批改] 失败：{data.get('error')}")
            return 1
        time.sleep(2)

    print("[批改] 超时未完成")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
