"""图片批改域测试：上传、隐私、判分口径、降级与失败路径。

模型用测试配置里的 mock provider（不发网络），个别用例直接替换
`_grade_with_model` / `_normalize_questions` 来验证口径。
"""

from __future__ import annotations

import pytest

from app.core.db import get_session_factory
from app.core.errors import AppError, ErrorCode
from app.modules.grading import images

PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06"
    b"\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05"
    b"\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
)

STUDENT = {"X-Student-Id": "student-01", "X-Role": "student"}
OTHER = {"X-Student-Id": "student-02", "X-Role": "student"}
TEACHER = {"X-Student-Id": "teacher-01", "X-Role": "teacher"}


async def _upload(client, data: bytes = PNG_BYTES, filename: str = "hw.png", ctype: str = "image/png"):
    return await client.post(
        "/api/v1/grading/images",
        files={"image": (filename, data, ctype)},
        data={"subject": "数学", "grade": "九年级"},
        headers=STUDENT,
    )


async def _create_row():
    async with get_session_factory()() as session:
        return await images.create_image_grading(
            session,
            student_id="student-01",
            data=PNG_BYTES,
            filename="hw.png",
            mime="image/png",
            subject="数学",
            grade="九年级",
        )


async def test_upload_returns_id_and_pending(client):
    resp = await _upload(client)
    body = resp.json()
    assert body["code"] == 0, body
    assert body["data"]["id"]
    assert body["data"]["status"] in ("pending", "running", "done")


async def test_upload_rejects_non_image(client):
    resp = await _upload(client, data=b"not an image", filename="a.txt", ctype="text/plain")
    body = resp.json()
    assert body["code"] == 10001
    assert "图片" in body["message"]


async def test_upload_rejects_oversized(client):
    big = b"\x89PNG\r\n\x1a\n" + b"0" * (9 * 1024 * 1024)
    resp = await _upload(client, data=big, filename="big.png", ctype="image/png")
    body = resp.json()
    assert body["code"] == 10001


async def test_result_visible_to_owner(client):
    resp = await _upload(client)
    grading_id = resp.json()["data"]["id"]
    mine = await client.get(f"/api/v1/grading/images/{grading_id}", headers=STUDENT)
    assert mine.json()["code"] == 0


async def test_other_student_cannot_see_image_grading(client):
    resp = await _upload(client)
    grading_id = resp.json()["data"]["id"]
    other = await client.get(f"/api/v1/grading/images/{grading_id}", headers=OTHER)
    # 别人的作业照片：业务码 10002（NOT_FOUND）+ HTTP 404，不泄露存在性
    assert other.status_code == 404
    assert other.json()["code"] == 10002


async def test_teacher_can_see_image_grading(client):
    resp = await _upload(client)
    grading_id = resp.json()["data"]["id"]
    seen = await client.get(f"/api/v1/grading/images/{grading_id}", headers=TEACHER)
    assert seen.json()["code"] == 0


async def test_list_only_returns_own(client):
    await _upload(client)
    mine = await client.get("/api/v1/grading/images", headers=STUDENT)
    others = await client.get("/api/v1/grading/images", headers=OTHER)
    assert len(mine.json()["data"]) >= 1
    assert others.json()["data"] == []


async def test_result_payload_has_teaching_fields():
    """结果结构要带讲解、错因、建议、举一反三与识别提醒。"""

    row = await _create_row()
    data = images.result_payload(row)
    assert data["recognition_warning"]
    for key in ("questions", "summary", "suggestions", "practice", "ai_model"):
        assert key in data


def test_normalize_rejects_score_over_full_and_wrong_answer():
    """判错的一律 0 分；得分不超满分。"""

    items = [
        images.ImageQuestion(
            stem="题1",
            answer="-1",
            student_answer="1",
            correct=False,
            score=6,
            full_score=6,
            analysis="讲解",
            error_type="计算失误",
        ),
        images.ImageQuestion(
            stem="题2",
            answer="A",
            student_answer="B",
            correct=True,
            score=99,
            full_score=4,
            analysis="讲解2",
        ),
    ]
    questions, total, full = images._normalize_questions(items)
    assert questions[0]["score"] == 0.0
    assert questions[1]["score"] == 4.0
    assert total == 4.0
    assert full == 10.0


def test_normalize_drops_fabricated_evidence():
    """依据不是学生作答里的原文 → 丢掉。"""

    items = [
        images.ImageQuestion(
            stem="题",
            answer="-1",
            student_answer="所以最小值是 1",
            correct=False,
            score=0,
            full_score=6,
            evidence="学生写的是 -1",
        ),
        images.ImageQuestion(
            stem="题2",
            answer="A",
            student_answer="选了 B",
            correct=True,
            score=2,
            full_score=2,
            evidence="选了 B",
        ),
    ]
    questions, _, _ = images._normalize_questions(items)
    assert questions[0]["evidence"] == ""
    assert questions[1]["evidence"] == "选了 B"


async def test_failed_grading_is_reported_honestly(monkeypatch):
    """模型出错 → status=failed 且写明原因，不返回编造的判分。"""

    async def _boom(session, row, provider_name):
        raise AppError(ErrorCode.MODEL_UNAVAILABLE, "模型服务不可用")

    monkeypatch.setattr(images, "_grade_with_model", _boom)
    row = await _create_row()
    await images.run_image_grading(row.id)
    async with get_session_factory()() as session:
        again = await images.get_image_grading(session, row.id, "student-01")
    assert again.status == "failed"
    assert "模型服务不可用" in again.error


def test_save_image_rejects_unknown_mime():
    with pytest.raises(AppError):
        images.save_image(b"x", "a.gif", "image/gif")


# ---------- 模型输出形状漂移（真机踩到的坑） ----------

def test_practice_as_plain_strings_still_parses():
    """模型把变式题写成一句话 → 收成 title，不能让整次批改作废。"""

    model = images.ImageGradingModel.model_validate(
        {
            "questions": [
                {
                    "stem": "已知二次函数 y=x^2-4x+3，求对称轴与最小值。",
                    "knowledge_point": "二次函数的图像与性质",
                    "answer": "x=2，最小值 -1",
                    "student_answer": "x=2，最小值 1",
                    "correct": False,
                    "score": 0,
                    "full_score": 6,
                    "analysis": "思路：先配方。易错点：符号。",
                    "error_type": "计算失误",
                    "evidence": "最小值 1",
                }
            ],
            "summary": "整体不错",
            "suggestions": ["把今天的 5 道基础题重做一遍"],
            # 真机返回的就是这个样子：practice 每项是一句话，不是对象
            "practice": ["求二次函数 y = x² - 6x + 8 的最小值"],
        }
    )
    assert len(model.questions) == 1
    assert model.practice[0].title.startswith("求二次函数")
    assert model.practice[0].hint == ""
    assert model.suggestions == ["把今天的 5 道基础题重做一遍"]


def test_practice_accepts_alternative_keys():
    """字段名换写法（question/text/tip）也能收。"""

    model = images.ImageGradingModel.model_validate(
        {
            "questions": [],
            "summary": "",
            "suggestions": [],
            "practice": [{"question": "变式题", "tip": "还是配方"}],
        }
    )
    assert model.practice[0].title == "变式题"
    assert model.practice[0].hint == "还是配方"


def test_object_suggestions_flatten_to_text():
    """建议偶尔是对象 → 压成一句话。"""

    model = images.ImageGradingModel.model_validate(
        {
            "questions": [],
            "summary": "",
            "suggestions": [{"title": "重做 5 道", "hint": "先写运算顺序"}],
            "practice": [],
        }
    )
    assert model.suggestions == ["重做 5 道 先写运算顺序"]


def test_plain_string_question_is_kept_without_score():
    """整题退化成一句话：只留题干，不给分（宁可少一道也不编分）。"""

    model = images.ImageGradingModel.model_validate(
        {
            "questions": ["求二次函数的最小值"],
            "summary": "",
            "suggestions": [],
            "practice": [],
        }
    )
    assert model.questions[0].stem == "求二次函数的最小值"
    assert model.questions[0].full_score == 0
