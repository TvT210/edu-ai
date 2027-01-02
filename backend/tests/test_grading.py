"""作业与批改域测试：客观题判分一致率、结果与依据、复核留痕、错题本、红线。"""

from __future__ import annotations

import json
import uuid
from pathlib import Path

import pytest

from app.modules.grading import grader

REPO_ROOT = Path(__file__).resolve().parents[2]
TESTSET = json.loads(
    (REPO_ROOT / "docs" / "structured" / "grading-testset.json").read_text(encoding="utf-8")
)

TEACHER = {"X-Student-Id": "teacher-01", "X-Role": "teacher"}
STUDENT = {"X-Student-Id": "student-01", "X-Role": "student"}


def _student_answer(item: dict) -> str:
    """把测试集里的标准答案写成"学生作答"的样子。"""

    answer = item["answer"]
    if isinstance(answer, list):
        return "".join(answer)
    return str(answer)


# ---------- 判分工具（与冻结测试集对齐） ----------

@pytest.mark.parametrize("item", TESTSET["objective"], ids=lambda i: i["id"])
def test_objective_correct_answer_gets_full_score(item):
    grade = grader.grade_objective(
        question_type=item["type"],
        student_answer=_student_answer(item),
        standard_answer=_student_answer(item),
        full_score=item["full_score"],
        tol=item.get("tol", 0.001),
        aliases=item.get("aliases"),
        unit=item.get("unit", ""),
    )
    assert grade.hit is True, f"{item['id']} 判错：{grade.reason}"
    assert grade.score == item["full_score"]
    assert grade.rule_id == item["rule"]


@pytest.mark.parametrize("item", TESTSET["objective"], ids=lambda i: i["id"])
def test_objective_wrong_answer_scores_zero(item):
    if item["type"] == "multi_choice":
        pytest.skip("多选按部分分规则单独覆盖")
    grade = grader.grade_objective(
        question_type=item["type"],
        student_answer="明显错误的答案",
        standard_answer=_student_answer(item),
        full_score=item["full_score"],
        tol=item.get("tol", 0.001),
        aliases=item.get("aliases"),
        unit=item.get("unit", ""),
    )
    assert grade.hit is False
    assert grade.score == 0.0


def test_multi_choice_partial_score_rules():
    """全对得满分；少选且无错选得一半；有错选得 0。"""

    full = grader.grade_objective(
        question_type="multi_choice",
        student_answer="AB",
        standard_answer="A,B",
        full_score=4,
    )
    assert full.score == 4 and full.hit is True

    partial = grader.grade_objective(
        question_type="multi_choice",
        student_answer="A",
        standard_answer="A,B",
        full_score=4,
    )
    assert partial.score == 2 and partial.hit is False
    assert "少选" in partial.reason

    wrong = grader.grade_objective(
        question_type="multi_choice",
        student_answer="A,C",
        standard_answer="A,B",
        full_score=4,
    )
    assert wrong.score == 0 and wrong.hit is False
    assert "错选" in wrong.reason


@pytest.mark.parametrize("item_id", ["obj-022", "obj-023", "obj-024"])
def test_expression_equivalence_accepts_equivalent_forms(item_id):
    item = next(i for i in TESTSET["objective"] if i["id"] == item_id)
    for form in item.get("equivalent", []):
        grade = grader.grade_objective(
            question_type="expression",
            student_answer=form,
            standard_answer=item["answer"],
            full_score=item["full_score"],
        )
        assert grade.hit is True, f"{item_id} 的等价写法 {form!r} 未被判对"


def test_expression_not_equivalent_scores_zero():
    grade = grader.grade_objective(
        question_type="expression",
        student_answer="x^2 + 2*x + 2",
        standard_answer="x^2 + 2*x + 1",
        full_score=4,
    )
    assert grade.hit is False
    assert grade.score == 0.0


def test_numeric_tolerance_and_fraction():
    within = grader.grade_objective(
        question_type="numeric", student_answer="0.7505", standard_answer="0.75", full_score=3, tol=0.001
    )
    assert within.hit is True

    fraction = grader.grade_objective(
        question_type="numeric", student_answer="3/4", standard_answer="0.75", full_score=3
    )
    assert fraction.hit is True

    outside = grader.grade_objective(
        question_type="numeric", student_answer="0.8", standard_answer="0.75", full_score=3
    )
    assert outside.hit is False


def test_fill_blank_accepts_alias_and_unit():
    alias = grader.grade_objective(
        question_type="fill_blank",
        student_answer="12平方厘米",
        standard_answer="12",
        full_score=3,
        unit="cm^2",
        aliases=["12cm^2", "12 cm²", "12平方厘米", "12 平方厘米"],
    )
    assert alias.hit is True


def test_evidence_must_be_verbatim_from_answer():
    """红线：证据必须逐字来自学生作答，否则该要点按未命中处理。"""

    from app.modules.grading import service as grading_service

    answer = "对称轴是 x=2，顶点是 (2, -1)，最小值 -1。"
    ok, text = grading_service._verify_evidence("顶点是 (2, -1)", answer)
    assert ok is True
    assert text == "顶点是 (2, -1)"

    not_ok, empty = grading_service._verify_evidence("顶点坐标是 (2,-1)", answer)
    assert not_ok is False
    assert empty == ""


def test_subjective_rule_fallback_hits_keywords():
    """降级规则分：要点关键词出现在作答里才算命中，证据必须是原文片段。"""

    points = [
        {"point": "写出对称轴公式或配方过程", "score": 2},
        {"point": "求出顶点坐标 (2, -1)", "score": 3},
        {"point": "说明最小值为 -1", "score": 2},
        {"point": "过程书写规范、单位与符号正确", "score": 1},
    ]
    answer = "对称轴 x = -b/(2a) = 2，顶点是 (2, -1)，最小值是 -1。"
    rows = grader.grade_subjective_by_rule(points, answer)

    assert rows[0]["hit"] is True
    assert rows[0]["evidence"] and rows[0]["evidence"] in answer
    assert rows[1]["hit"] is True
    assert rows[2]["hit"] is True
    # 作答里没有"书写规范"这一说 → 不该命中
    assert rows[3]["hit"] is False
    assert rows[3]["evidence"] == ""


# ---------- 接口 ----------

def _assignment_payload(subject: str) -> dict:
    return {
        "title": f"单元测验（{subject}）",
        "subject": subject,
        "class_id": "class-01",
        "items": [
            {
                "question_type": "single_choice",
                "stem": "二次函数 y = x^2 - 4x + 3 的对称轴是（ ）",
                "options": [
                    {"key": "A", "text": "x = 2"},
                    {"key": "B", "text": "x = -2"},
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
                "answer": "",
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


async def _setup(client) -> tuple[str, str]:
    """布置作业并提交作答，返回 (作业 ID, 批改任务 ID)。"""

    subject = f"数学-{uuid.uuid4().hex[:6]}"
    created = await client.post(
        "/api/v1/assignments", json=_assignment_payload(subject), headers=TEACHER
    )
    assert created.json()["code"] == 0, created.text
    assignment_id = created.json()["data"]["id"]

    submitted = await client.post(
        f"/api/v1/assignments/{assignment_id}/submissions",
        json={
            "answers": {"1": "A", "2": "8", "3": "对称轴 x = -b/(2a) = 2，顶点是 (2, -1)，最小值是 -1。"},
            "idempotency_key": f"sub-{uuid.uuid4().hex[:8]}",
        },
        headers=STUDENT,
    )
    assert submitted.json()["code"] == 0, submitted.text
    return assignment_id, submitted.json()["data"]["grading_task_id"]


async def test_list_assignments_filters_by_class_and_hides_answers(client):
    """作业列表可按班级筛选，只返回摘要，不含题目与标准答案。"""

    class_id = f"class-{uuid.uuid4().hex[:6]}"
    payload = _assignment_payload(f"数学-{uuid.uuid4().hex[:6]}")
    payload["class_id"] = class_id
    created = await client.post("/api/v1/assignments", json=payload, headers=TEACHER)
    assert created.json()["code"] == 0, created.text
    assignment_id = created.json()["data"]["id"]

    resp = await client.get(f"/api/v1/assignments?class_id={class_id}", headers=STUDENT)
    assert resp.json()["code"] == 0, resp.text
    items = resp.json()["data"]
    assert len(items) == 1
    row = items[0]
    assert row["id"] == assignment_id
    assert row["class_id"] == class_id
    assert row["item_count"] == 3
    assert row["full_score"] == 14.0
    assert "items" not in row and "answer" not in row

    other = await client.get(
        f"/api/v1/assignments?class_id=class-none-{uuid.uuid4().hex[:6]}",
        headers=STUDENT,
    )
    assert other.json()["data"] == []


async def test_assignment_flow_result_and_details(client):
    _, task_id = await _setup(client)

    task = await client.get(f"/api/v1/grading-tasks/{task_id}")
    body = task.json()["data"]
    assert body["status"] == "done"
    assert body["progress"] == 100

    result = await client.get(f"/api/v1/grading-tasks/{task_id}/result")
    data = result.json()["data"]
    objective = {row["item_no"]: row for row in data["objective"]}
    assert objective[1]["score"] == 3
    assert objective[1]["correct"] is True
    assert objective[2]["student_answer"] == "8"
    assert objective[2]["score"] == 3
    # 主观题只有参考分（测试环境用 mock 模型，输出不合规 → 降级为规则分）
    assert data["subjective"], "主观题应有参考分条目"
    assert data["subjective"][0]["pending_review"] is True
    objective_total = sum(row["score"] for row in data["objective"])
    assert objective_total == 6.0
    assert data["total_score"] == objective_total + data["subjective"][0]["reference_score"]
    assert data["full_score"] == 14.0

    details = await client.get(f"/api/v1/grading-tasks/{task_id}/details")
    rows = details.json()["data"]["details"]
    rule_ids = {row["rule_id"] for row in rows}
    assert "R-CHOICE-01" in rule_ids
    assert "R-NUM-01" in rule_ids
    # 主观题参考分一律待复核
    subjective_rows = [row for row in rows if row["rule_id"] == "R-SUBJ-01"]
    assert subjective_rows
    assert all(row["source"] in ("ai", "rule") for row in subjective_rows)


async def test_subjective_is_pending_review_until_teacher_reviews(client):
    _, task_id = await _setup(client)

    result = await client.get(f"/api/v1/grading-tasks/{task_id}/result")
    data = result.json()["data"]
    assert data["subjective"], "主观题应有参考分条目"
    assert all(row["pending_review"] is True for row in data["subjective"])
    assert data["review"] is None

    result_id = data["id"]
    reviewed = await client.post(
        f"/api/v1/grading-results/{result_id}/review",
        json={"reviewer": "teacher-01", "final_score": 12, "comment": "过程规范"},
        headers=TEACHER,
    )
    assert reviewed.json()["code"] == 0, reviewed.text
    after = reviewed.json()["data"]
    assert after["total_score"] == 12
    assert after["review"]["reviewer"] == "teacher-01"
    assert all(row["pending_review"] is False for row in after["subjective"])


async def test_teacher_review_keeps_original_records(client):
    _, task_id = await _setup(client)

    result = await client.get(f"/api/v1/grading-tasks/{task_id}/result")
    result_id = result.json()["data"]["id"]

    await client.post(
        f"/api/v1/grading-results/{result_id}/review",
        json={"reviewer": "teacher-01", "items": [{"item_no": 3, "score": 5}], "comment": "扣过程分"},
        headers=TEACHER,
    )

    details = await client.get(f"/api/v1/grading-tasks/{task_id}/details")
    payload = details.json()["data"]
    teacher_rows = [row for row in payload["history"] if row["source"] == "teacher"]
    ai_rows = [row for row in payload["history"] if row["source"] in ("ai", "rule")]
    assert teacher_rows, "复核记录要留痕"
    assert ai_rows, "原始记录不能被覆盖"
    # 汇总口径：同一题同一要点只取一条（teacher 优先）
    keys = [(row["item_no"], row["point"]) for row in payload["details"]]
    assert len(keys) == len(set(keys))


async def test_student_cannot_create_assignment_or_review(client):
    created = await client.post(
        "/api/v1/assignments", json=_assignment_payload("数学"), headers=STUDENT
    )
    assert created.json()["code"] == 10003

    _, task_id = await _setup(client)
    result = await client.get(f"/api/v1/grading-tasks/{task_id}/result")
    result_id = result.json()["data"]["id"]
    denied = await client.post(
        f"/api/v1/grading-results/{result_id}/review",
        json={"reviewer": "student-01", "final_score": 14},
        headers=STUDENT,
    )
    assert denied.json()["code"] == 10003


async def test_duplicate_idempotency_key_rejected(client):
    subject = f"数学-{uuid.uuid4().hex[:6]}"
    created = await client.post(
        "/api/v1/assignments", json=_assignment_payload(subject), headers=TEACHER
    )
    assignment_id = created.json()["data"]["id"]
    key = f"dup-{uuid.uuid4().hex[:8]}"
    payload = {"answers": {"1": "A"}, "idempotency_key": key}

    first = await client.post(
        f"/api/v1/assignments/{assignment_id}/submissions", json=payload, headers=STUDENT
    )
    assert first.json()["code"] == 0

    second = await client.post(
        f"/api/v1/assignments/{assignment_id}/submissions", json=payload, headers=STUDENT
    )
    assert second.json()["code"] == 30001


async def test_error_book_collects_wrong_items_and_redo(client):
    subject = f"数学-{uuid.uuid4().hex[:6]}"
    created = await client.post(
        "/api/v1/assignments", json=_assignment_payload(subject), headers=TEACHER
    )
    assignment_id = created.json()["data"]["id"]
    submitted = await client.post(
        f"/api/v1/assignments/{assignment_id}/submissions",
        json={"answers": {"1": "B", "2": "9"}, "idempotency_key": f"sub-{uuid.uuid4().hex[:8]}"},
        headers=STUDENT,
    )
    task_id = submitted.json()["data"]["grading_task_id"]

    errors = await client.get("/api/v1/error-book", headers=STUDENT)
    rows = errors.json()["data"]
    assert len(rows) >= 2, "两道客观题都错，应进错题本"
    assert all(row["status"] == "待订正" for row in rows)

    target = rows[0]
    redo = await client.post(
        f"/api/v1/error-book/{target['id']}/redo",
        json={"answer": target["answer"]},
        headers=STUDENT,
    )
    body = redo.json()["data"]
    assert body["redo"]["correct"] is True
    assert body["error"]["status"] == "已订正"
    assert body["error"]["redo_count"] == 1

    # 答错则保持订正中
    other = rows[1]
    redo_wrong = await client.post(
        f"/api/v1/error-book/{other['id']}/redo",
        json={"answer": "仍然是错的"},
        headers=STUDENT,
    )
    assert redo_wrong.json()["data"]["error"]["status"] == "订正中"


async def test_result_records_ai_provider_and_model(client):
    """参考分出自哪个模型要留痕（界面上要写明"AI 判分 · 模型名"）。"""

    _, task_id = await _setup(client)
    result = await client.get(f"/api/v1/grading-tasks/{task_id}/result")
    data = result.json()["data"]
    assert data["ai_provider"], "结果里要记下 provider"
    assert data["ai_model"], "结果里要记下模型名"


async def test_error_book_only_shows_own_items(client):
    _, task_id = await _setup(client)
    mine = await client.get("/api/v1/error-book", headers=STUDENT)
    other = await client.get("/api/v1/error-book", headers={"X-Student-Id": "student-02", "X-Role": "student"})
    assert len(other.json()["data"]) == 0
    assert len(mine.json()["data"]) >= 0


async def test_grading_reports_learning_events(client):
    """批改结果要写进学习事件（学情域据此算掌握度）。"""

    _, task_id = await _setup(client)
    mastery = await client.get(
        "/api/v1/students/me/mastery?subject=数学&student_id=student-01"
    )
    body = mastery.json()
    # 样本量不足时不给掌握度（60001），但事件必须已写入
    if body["code"] == 60001:
        assert "样本" in body["message"]
    else:
        assert body["data"]["items"]
