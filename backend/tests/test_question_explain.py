"""题目解析（讲解 + 自动配图）接口测试。"""

from __future__ import annotations

import pytest

from app.modules.exam import explain as explain_service
from app.modules.exam.explain import ExplainModel, ExplainStep, build_question_text
from app.modules.figure import engine


def test_build_question_text_includes_options():
    text = build_question_text("关于电荷，下列说法正确的是（ ）", [{"key": "A", "text": "电荷守恒"}])
    assert "关于电荷" in text and "A. 电荷守恒" in text


async def test_explain_endpoint_degrades_with_mock(client):
    """模型只给得出讲解、给不出合法 diagram → 讲解返回，配图如实降级。"""

    created = await client.post(
        "/api/v1/questions",
        json={
            "subject": "物理",
            "question_type": "single_choice",
            "stem": "关于电荷和静电场，下列说法正确的是（ ）",
            "options": [
                {"key": "A", "text": "电荷的代数和保持不变"},
                {"key": "B", "text": "电场线由低电势指向高电势"},
            ],
            "answer": "A",
            "full_score": 3,
        },
    )
    qid = created.json()["data"]["id"]
    resp = await client.post(f"/api/v1/questions/{qid}/explain")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["code"] == 0
    data = body["data"]
    assert data["answer"]
    assert data["steps"]
    assert data["figure"] is None
    assert data["degraded"] is True
    assert data["reason"]


async def test_explain_endpoint_returns_valid_figure(client, monkeypatch):
    """讲解 + 校验通过的 diagram → 返回算好的图。"""

    created = await client.post(
        "/api/v1/questions",
        json={
            "subject": "物理",
            "question_type": "fill_blank",
            "stem": "一物体沿光滑斜面下滑，求加速度。",
            "answer": "g sinθ",
            "full_score": 3,
        },
    )
    qid = created.json()["data"]["id"]

    async def fake_explanation(session, question, *, user_id="dev"):
        return ExplainModel(
            answer="g sinθ",
            summary="沿斜面方向重力分力提供加速度。",
            steps=[ExplainStep(title="受力分析", content="沿斜面方向合力 $mg\\sin\\theta$。")],
            pitfalls=["不要漏掉支持力不做功"],
            knowledge=["牛顿第二定律"],
        )

    diagram_spec = engine.complete_axes(
        {
            "kind": "diagram",
            "title": "斜面受力",
            "polygons": [
                {
                    "id": "slope",
                    "points": [[-4, 0], [-4, 2.4], [2, 0]],
                    "label": "",
                    "token": "info",
                }
            ],
            "points": [{"id": "P", "x": -1.5, "y": 0.9, "label": "物块", "token": "primary"}],
            "arrows": [{"id": "G", "from": [-1.5, 0.9], "to": [-1.5, -1.1], "label": "G", "token": "danger"}],
            "annotations": [{"id": "a", "text": "a = g sinθ", "x": 0, "y": 1.5, "token": "muted"}],
        }
    )

    async def fake_diagram(session, question, explanation, *, user_id="dev"):
        return {
            "figure": {"spec": diagram_spec, "computed": engine.build_figure(diagram_spec)},
            "spec": diagram_spec,
            "problems": [],
        }

    monkeypatch.setattr(explain_service, "generate_explanation", fake_explanation)
    monkeypatch.setattr(explain_service, "generate_diagram", fake_diagram)

    resp = await client.post(f"/api/v1/questions/{qid}/explain")
    assert resp.status_code == 200, resp.text
    data = resp.json()["data"]
    assert data["answer"] == "g sinθ"
    assert data["degraded"] is False
    assert data["figure"]["spec"]["kind"] == "diagram"
    assert data["figure"]["computed"]["axes"]["show"] is False
    assert len(data["figure"]["computed"]["arrows"]) == 1

    resp2 = await client.post(f"/api/v1/questions/{qid}/explain", params={"with_figure": False})
    data2 = resp2.json()["data"]
    assert data2["figure"] is None
    assert "未开启配图" in data2["reason"]
