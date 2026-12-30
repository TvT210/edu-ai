"""校验判分测试集的自洽性（口径冻结前必须通过）。

检查项：
1. 主观题：各要点分值之和 == full_score；
2. 主观题样例：expected_score == 命中的要点分值之和，且命中的要点都存在；
3. 客观题：答案与题干一致（数值题用算式复算，选择题答案在选项内）；
4. 规则编号都在 grading-rules.json 中定义。

用法：python tools/verify_grading_testset.py
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RULES = ROOT / "docs" / "structured" / "grading-rules.json"
TESTSET = ROOT / "docs" / "structured" / "grading-testset.json"


def main() -> int:
    rules = json.loads(RULES.read_text(encoding="utf-8"))
    data = json.loads(TESTSET.read_text(encoding="utf-8"))
    rule_ids = {r["id"] for r in rules["rules"]}
    problems: list[str] = []

    # 客观题
    for item in data["objective"]:
        if item["rule"] not in rule_ids:
            problems.append(f"{item['id']}: 规则 {item['rule']} 未定义")
        if item["type"] in {"single_choice", "multi_choice"}:
            answer = item["answer"]
            options = set(item["options"])
            picks = [answer] if isinstance(answer, str) else answer
            for p in picks:
                if p not in options:
                    problems.append(f"{item['id']}: 答案 {p} 不在选项中")

    # 数值题复算
    recompute = {
        "obj-013": lambda: -(-3) / (2 * 1),          # y=x^2-3x+2 顶点横坐标
        "obj-014": lambda: 2**3,
        "obj-015": lambda: 3.14 * 3 * 3,
        "obj-016": lambda: -6 / 2,
        "obj-017": lambda: 3 / 4,
    }
    for item in data["objective"]:
        if item["type"] != "numeric":
            continue
        if item["id"] in recompute:
            expected = recompute[item["id"]]()
            if not math.isclose(expected, item["answer"], abs_tol=item.get("tol", 0.001)):
                problems.append(
                    f"{item['id']}: 复算值 {expected} 与标准答案 {item['answer']} 不一致"
                )

    # 主观题
    for item in data["subjective"]:
        if item["rule"] not in rule_ids:
            problems.append(f"{item['id']}: 规则 {item['rule']} 未定义")
        point_scores = {p["id"]: p["score"] for p in item["points"]}
        total = sum(point_scores.values())
        if total != item["full_score"]:
            problems.append(
                f"{item['id']}: 要点分值之和 {total} != full_score {item['full_score']}"
            )
        for i, sample in enumerate(item.get("samples", []), start=1):
            hits = sample["expected_hits"]
            unknown = [h for h in hits if h not in point_scores]
            if unknown:
                problems.append(f"{item['id']} 样例{i}: 命中了不存在的要点 {unknown}")
                continue
            expected = sum(point_scores[h] for h in hits)
            if expected != sample["expected_score"]:
                problems.append(
                    f"{item['id']} 样例{i}: 命中分值和 {expected} != expected_score {sample['expected_score']}"
                )

    print(f"客观题 {len(data['objective'])} 道，主观题 {len(data['subjective'])} 道")
    if problems:
        print("发现问题：")
        for p in problems:
            print("  -", p)
        return 1
    print("测试集自洽性检查通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
