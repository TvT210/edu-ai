"""题目切分测试：工具层识别 + 资料域切题入库 + 审题需答案齐全。"""

from __future__ import annotations

PAPER_TEXT = """一、选择题（每题 3 分）

1. 方程 x^2 - 3x + 2 = 0 的两根是（  ）
A. 1 和 2
B. 1 和 3
C. 2 和 3

2. 下列说法正确的是（  ）（多选）
A. 对角线相等的平行四边形是矩形
B. 对角线互相垂直的平行四边形是菱形
C. 既是矩形又是菱形的平行四边形是正方形

二、填空题

3. 一个三角形的内角和是 ______ 度。

4. 计算 2 + 3 = ______。
"""


def test_split_recognizes_numbers_options_scores_and_types():
    from edagent.tools.question_splitter import split_questions

    questions = split_questions(PAPER_TEXT)
    assert len(questions) == 4

    first = questions[0]
    assert first.number == "1"
    assert first.question_type == "single_choice"
    assert [o.key for o in first.options] == ["A", "B", "C"]
    assert first.options[0].text == "1 和 2"

    second = questions[1]
    assert second.question_type == "multi_choice", "题干含「多选」应判为多选"

    third = questions[2]
    assert third.question_type == "fill_blank"
    assert "______" in third.stem


def test_split_skips_section_headers():
    from edagent.tools.question_splitter import split_questions

    questions = split_questions(PAPER_TEXT)
    # 「一、选择题（每题 3 分）」是大题标题，不该变成第一题
    assert all("选择题" not in q.stem for q in questions)


def test_split_returns_empty_without_numbers():
    from edagent.tools.question_splitter import split_questions

    assert split_questions("这是一段没有题号的说明文字。") == []


async def test_split_endpoint_and_import(client):
    up = await client.post(
        "/api/v1/materials/upload",
        files={"file": ("paper.txt", PAPER_TEXT.encode("utf-8"), "text/plain")},
        data={"title": "随堂练习", "subject": "数学"},
        headers={"X-Student-Id": "stu-split"},
    )
    material_id = up.json()["data"]["id"]

    resp = await client.post(
        f"/api/v1/materials/{material_id}/split-questions",
        json={"import_to_bank": True},
        headers={"X-Student-Id": "stu-split"},
    )
    body = resp.json()
    assert body["code"] == 0, body
    assert body["data"]["count"] == 4
    assert len(body["data"]["imported"]) == 4

    # 入库的草稿没有答案（原文里没有），状态必须是待审
    bank = await client.get("/api/v1/questions", params={"status": "draft"})
    ids = {q["id"] for q in bank.json()["data"]}
    assert set(body["data"]["imported"]) <= ids

    imported_id = body["data"]["imported"][0]
    detail = await client.get(f"/api/v1/questions/{imported_id}")
    assert detail.json()["data"]["status"] == "draft"
    assert detail.json()["data"]["answer"] == ""


async def test_review_requires_answer(client):
    """只有题干的草稿不能直接审过——必须先补答案。"""

    up = await client.post(
        "/api/v1/materials/upload",
        files={"file": ("paper.txt", PAPER_TEXT.encode("utf-8"), "text/plain")},
        data={"title": "随堂练习2", "subject": "数学"},
        headers={"X-Student-Id": "stu-split2"},
    )
    material_id = up.json()["data"]["id"]
    split = await client.post(
        f"/api/v1/materials/{material_id}/split-questions",
        json={"import_to_bank": True},
        headers={"X-Student-Id": "stu-split2"},
    )
    question_id = split.json()["data"]["imported"][0]

    rejected = await client.post(
        f"/api/v1/questions/{question_id}/review",
        json={"reviewer": "teacher-01", "conclusion": "pass"},
    )
    assert rejected.json()["code"] == 10001
    assert "答案" in rejected.json()["message"]

    # 补上答案后可以通过
    passed = await client.post(
        f"/api/v1/questions/{question_id}/review",
        json={"reviewer": "teacher-01", "conclusion": "pass", "answer": "A"},
    )
    assert passed.json()["data"]["question"]["status"] == "reviewed"


def test_sub_numbers_stay_with_parent_question():
    """中文试卷的 (1)/(2) 是上一道大题的小问，不应切成独立题目。"""

    from edagent.tools.question_splitter import split_questions

    text = """三、解答题
5. 已知一次函数 y = 2x - 4（8分）
(1) 求与 x 轴的交点；
(2) 求与坐标轴围成的面积。
6. 计算下列各式（6分）
(1) 2 + 3；
(2) 4 - 1。
"""
    qs = split_questions(text)
    assert [q.number for q in qs] == ["5", "6"]
    assert "(1)" in qs[0].stem and "(2)" in qs[0].stem
    assert qs[0].score == 8.0
