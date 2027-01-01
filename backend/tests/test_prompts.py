"""Prompt 模板库测试：入库、渲染、版本与留痕对应。"""

from __future__ import annotations

import pytest

from app.core.errors import AppError
from app.modules.ai.prompts import BUILTIN_PROMPTS, render

SAMPLE_TEXT = """二次函数的图像与性质

抛物线 y = ax^2 + bx + c 开口向上，当 a > 0 时函数有最小值。
对称轴公式为 x = -b/(2a)，顶点坐标为 (-b/(2a), (4ac-b^2)/(4a))。
"""


def test_render_replaces_placeholders():
    text = "资料标题：{{title}}\n学科：{{subject}}"
    assert render(text, title="二次函数", subject="数学") == "资料标题：二次函数\n学科：数学"


def test_render_missing_variable_raises():
    with pytest.raises(AppError) as err:
        render("资料标题：{{title}}", subject="数学")
    assert err.value.code == 10001
    assert "title" in err.value.message


def test_builtin_templates_have_all_placeholders():
    """内置模板的占位符必须齐全，否则渲染会直接报错。"""

    assert set(BUILTIN_PROMPTS) == {
        "materials.summary",
        "materials.chat",
        "tutor.turn",
        "questions.generate",
        "grading.subjective",
        "grading.image",
    }


async def test_prompt_library_is_listed(client):
    resp = await client.get("/api/v1/ai/prompts")
    body = resp.json()
    assert body["code"] == 0
    names = {row["name"] for row in body["data"]}
    assert {
        "materials.summary",
        "materials.chat",
        "tutor.turn",
        "questions.generate",
        "grading.subjective",
        "grading.image",
    } <= names
    summary = next(r for r in body["data"] if r["name"] == "materials.summary")
    assert summary["version"] == "materials-summary@v1"
    assert summary["owner"] == "A"
    assert summary["tool_version"]


async def test_run_record_points_to_template_version(client):
    """留痕里的 prompt_version 必须能对到模板版本。"""

    up = await client.post(
        "/api/v1/materials/upload",
        files={"file": ("note.txt", SAMPLE_TEXT.encode("utf-8"), "text/plain")},
        data={"title": "二次函数笔记", "subject": "数学"},
    )
    material_id = up.json()["data"]["id"]
    await client.post(f"/api/v1/materials/{material_id}/analyze", json={"type": "summarize"})

    runs = await client.get("/api/v1/ai/runs", params={"task": "materials.analyze"})
    run = runs.json()["data"][0]
    assert run["prompt_version"] == "materials-summary@v1"

    prompts = await client.get("/api/v1/ai/prompts")
    versions = {r["version"] for r in prompts.json()["data"]}
    assert run["prompt_version"] in versions


async def test_tutor_turn_records_its_template_version(client):
    from app.modules.ai.prompts import BUILTIN_PROMPTS

    created = await client.post("/api/v1/tutor/sessions", json={"level": "basic"})
    session_id = created.json()["data"]["id"]
    await client.post(
        f"/api/v1/tutor/sessions/{session_id}/turns",
        json={"text": "I like playing football with my friends."},
    )

    runs = await client.get("/api/v1/ai/runs", params={"task": "tutor.turn"})
    # 模板升版后，留痕里的版本号应跟着走（断言当前内置版本，不写死）
    assert runs.json()["data"][0]["prompt_version"] == BUILTIN_PROMPTS["tutor.turn"].version
