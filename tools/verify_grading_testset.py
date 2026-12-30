"""校验判分测试集的自洽性（口径冻结前必须通过）。

检查项：
1. 主观题：各要点分值之和 == full_score；
2. 主观题样例：expected_score == 命中的要点分值之和，且命中的要点都存在；
3. 客观题：答案与题干一致（数值题用算式复算，选择题答案在选项内）；
4. 规则编号都在 grading-rules.json 中定义，且每条规则至少有一道题覆盖；
5. 依据示例（grading-details.example.json）：规则编号有效、命中必带证据、
   参考分 == AI 命中分值之和、总分按 (题号, 要点) 去重后与结果一致。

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
EXAMPLE = ROOT / "docs" / "structured" / "grading-details.example.json"
SOURCE_PRIORITY = {"teacher": 3, "ai": 2, "rule": 1}


def check_example(rule_ids: set[str], problems: list[str]) -> None:
    """依据示例必须自洽：B 会照着它建表，示例自相矛盾会直接变成实现分歧。"""

    example = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    details = example["details"]

    for d in details:
        tag = f"示例 第{d['item_no']}题/{d['point']}"
        if d["rule_id"] not in rule_ids:
            problems.append(f"{tag}: 规则 {d['rule_id']} 未定义")
        if d["hit"] and not d["evidence"]:
            problems.append(f"{tag}: 命中却没有证据")
        if not d["hit"] and d["evidence"]:
            problems.append(f"{tag}: 未命中却带证据")
        if not d["hit"] and d["score"] != 0:
            problems.append(f"{tag}: 未命中但得分 {d['score']}")

    for sub in example["subjective"]:
        ai_sum = sum(
            d["score"]
            for d in details
            if d["item_no"] == sub["item_no"] and d["source"] == "ai"
        )
        if ai_sum != sub["reference_score"]:
            problems.append(
                f"示例 第{sub['item_no']}题: AI 命中分值和 {ai_sum} != reference_score {sub['reference_score']}"
            )
        low, high = sub["score_range"]
        if not low <= sub["reference_score"] <= high:
            problems.append(
                f"示例 第{sub['item_no']}题: 参考分 {sub['reference_score']} 不在区间 [{low}, {high}] 内"
            )
        if sub["pending_review"] is not True:
            problems.append(f"示例 第{sub['item_no']}题: pending_review 必须为 true")

    picked: dict[tuple[int, str], dict] = {}
    for d in details:
        key = (d["item_no"], d["point"])
        current = picked.get(key)
        if current is None or SOURCE_PRIORITY[d["source"]] > SOURCE_PRIORITY[current["source"]]:
            picked[key] = d

    result = example["grading_result"]
    total = sum(d["score"] for d in picked.values())
    if total != result["total_score"]:
        problems.append(f"示例: 去重后总分 {total} != total_score {result['total_score']}")
    full = sum(d["full_score"] for d in picked.values())
    if full != result["full_score"]:
        problems.append(f"示例: 去重后满分 {full} != full_score {result['full_score']}")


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

    coverage: dict[str, int] = {}
    for item in [*data["objective"], *data["subjective"]]:
        coverage[item["rule"]] = coverage.get(item["rule"], 0) + 1
    for rid in sorted(rule_ids):
        print(f"  {rid}: {coverage.get(rid, 0)} 题")
    uncovered = sorted(rule_ids - set(coverage))
    if uncovered:
        problems.append(f"规则没有测试覆盖：{uncovered}")

    check_example(rule_ids, problems)

    if problems:
        print("发现问题：")
        for p in problems:
            print("  -", p)
        return 1
    print("测试集自洽性检查通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
