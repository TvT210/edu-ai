"""题库错误校验（漏公式/漏选项/漏图/题图绑定）与 PDF AI 提取测试。"""

from __future__ import annotations

import fitz
import pytest

from app.modules.exam.ai_import import AIOption, AIQuestionModel, _finalize_item
from app.modules.figure import engine, templates
from edagent.tools.question_audit import audit_question
from edagent.tools.question_splitter import SplitQuestion


def _simple_pdf() -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((50, 50), "1. Which statement about electric charge is correct? (3 points)", fontsize=11)
    page.insert_text((50, 70), "A. Charge is conserved", fontsize=11)
    page.insert_text((50, 90), "B. Field lines go from low to high potential", fontsize=11)
    page.insert_text((50, 110), "C. A point charge always loses potential energy", fontsize=11)
    page.insert_text((50, 130), "D. Charge flows from low to high potential only", fontsize=11)
    page.insert_text((50, 170), "2. Compute 2 + 3 (4 points)", fontsize=11)
    pdf = doc.tobytes()
    doc.close()
    return pdf


def test_audit_detects_missing_formula_and_options():
    result = audit_question(
        stem="已知二次函数的图象经过点，但不经过原点，则该二次函数的表达式可以是（ ）",
        options=[{"key": "A", "text": "x^2"}, {"key": "C", "text": "x^2-1"}],
        question_type="single_choice",
        image_count=0,
    )
    codes = {i["code"] for i in result["issues"]}
    assert "MISSING_FORMULA" in codes
    assert "MISSING_OPTIONS" in codes
    messages = " ".join(i["message"] for i in result["issues"])
    assert "缺 B、D" in messages
    assert result["passed"] is False


def test_audit_detects_missing_figure_and_binding_anomalies():
    missing = audit_question(stem="如图所示，求阴影部分面积。", question_type="subjective", image_count=0)
    assert any(i["code"] == "MISSING_FIGURE" and i["severity"] == "error" for i in missing["issues"])

    suspicious = audit_question(
        stem="计算 1+1。",
        question_type="subjective",
        image_count=3,
    )
    codes = {i["code"] for i in suspicious["issues"]}
    assert "FIGURE_BINDING" in codes

    ok = audit_question(stem="如图所示，物体沿光滑斜面下滑。", question_type="subjective", image_count=1)
    assert ok["passed"] is True
    assert ok["issues"] == []


def test_audit_clean_choice_passes():
    result = audit_question(
        stem="关于电荷和静电场，下列说法正确的是（ ）",
        options=[
            {"key": "A", "text": "电荷的代数和保持不变"},
            {"key": "B", "text": "电场线由低电势指向高电势"},
            {"key": "C", "text": "点电荷电势能一定减小"},
            {"key": "D", "text": "正电荷向低电势运动"},
        ],
        question_type="single_choice",
        image_count=0,
    )
    assert result["passed"] is True
    assert result["issues"] == []


def test_finalize_ai_prefers_valid_ai_output():
    item = SplitQuestion(number="1", stem="如图所示，光滑轨道 AB 上放一物块。", options=[], question_type="subjective", score=0.0)
    ai = AIQuestionModel(
        stem="如图所示，光滑水平轨道 $AB$ 上放一质量为 $m$ 的物块。",
        options=[AIOption(key="A", text="选项一"), AIOption(key="B", text="选项二"), AIOption(key="C", text="选项三"), AIOption(key="D", text="选项四")],
        question_type="single_choice",
        knowledge_point="牛顿第二定律",
        difficulty="提高",
        full_score=3.0,
    )
    final = _finalize_item(item, subject="物理", ai=ai, ai_error="")
    assert final["ai_used"] is True
    assert "$AB$" in final["stem"]
    assert len(final["options"]) == 4
    assert final["knowledge_point"] == "牛顿第二定律"
    assert final["problems"] == []


def test_finalize_ai_falls_back_on_invalid_output():
    item = SplitQuestion(number="1", stem="计算 2+3 的值。", options=[], question_type="numeric", score=4.0)
    ai = AIQuestionModel(stem="", options=[], question_type="single_choice")
    final = _finalize_item(item, subject="数学", ai=ai, ai_error="")
    assert final["ai_used"] is False
    assert final["stem"] == "计算 2+3 的值。"
    assert any("回退" in note for note in final["quality_notes"])


@pytest.mark.asyncio
async def test_extract_pdf_preview_with_mock_falls_back(client):
    """mock 模型给不出可用结构化结果时，提取预览仍返回规则结果并标记回退。"""

    resp = await client.post(
        "/api/v1/questions/extract-pdf",
        files={"file": ("charge.pdf", _simple_pdf(), "application/pdf")},
        data={"subject": "物理", "use_ai": "true"},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()["data"]
    assert len(body["items"]) == 2
    assert body["ai"]["requested"] is True
    assert body["items"][0]["question_type"] == "single_choice"
    assert len(body["items"][0]["options"]) == 4
    assert "audit" in body["items"][0]
    assert body["images"] == []


@pytest.mark.asyncio
async def test_import_pdf_with_ai_flag(client):
    resp = await client.post(
        "/api/v1/questions/import-pdf",
        files={"file": ("charge.pdf", _simple_pdf(), "application/pdf")},
        data={"subject": "物理", "use_ai": "true"},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()["data"]
    assert len(body["imported"]) == 2
    assert "ai" in body
    assert len(body["audits"]) == 2
    assert all("issues" in item for item in body["audits"])


@pytest.mark.asyncio
async def test_audit_endpoint_and_selfcheck_issues(client):
    created = await client.post(
        "/api/v1/questions",
        json={
            "subject": "数学",
            "question_type": "single_choice",
            "stem": "已知二次函数的图象经过点，但不经过原点，则表达式可以是（ ）",
            "options": [{"key": "A", "text": "$y=x^2$"}, {"key": "B", "text": "$y=-x^2$"}],
            "answer": "A",
            "full_score": 3,
        },
    )
    qid = created.json()["data"]["id"]
    check = await client.get(f"/api/v1/questions/{qid}/selfcheck")
    data = check.json()["data"]
    codes = {i["code"] for i in data["issues"]}
    assert "MISSING_FORMULA" in codes
    assert "MISSING_OPTIONS" in codes
    names = {c["name"]: c["passed"] for c in data["checks"]}
    assert names["formula_integrity"] is False
    assert names["options_complete"] is False

    audit = await client.get("/api/v1/questions/audit", params={"subject": "数学"})
    body = audit.json()["data"]
    assert body["with_issues"] >= 1
    assert body["by_code"].get("MISSING_OPTIONS", 0) >= 1


def test_all_templates_validate_and_are_selected():
    cases = {
        "spring_semicircle": "光滑水平轨道AB与半圆形轨道BC连接，一小物体将轻弹簧压缩至A点",
        "conveyor_belt": "水平传送带匀速运动，将一物体无初速度放到传送带上",
        "orbit_transfer": "空间站在P点喷气变轨，变轨后轨道半长轴大于原轨道半径",
        "vertical_throw": "将小球竖直向上抛出，空气阻力大小与速度成正比",
        "can_thermometer": "用铝制易拉罐制作温度计，吸管里有一段油柱",
        "lever": "杠杆的支点为O，画出动力臂和阻力臂",
        "inclined_plane": "光滑斜面上有一物块由静止释放",
    }
    for name, stem in cases.items():
        assert templates.select_template(stem) == name
        spec = engine.complete_axes(templates.build_template(name))
        assert engine.validate_figure(spec) == []
        computed = engine.build_figure(spec)
        assert computed["axes"]["show"] is False
    # 无关键词不硬套模板
    assert templates.select_template("关于电荷和静电场，下列说法正确的是（ ）") is None
