"""引用逐字校验测试：工具层定位 + 资料整理的剔除与定位。"""

from __future__ import annotations

from edagent.orchestrator import RunResult
from edagent.tools.chunker import split_blocks
from edagent.tools.citation import locate, verify

TEXT = """二次函数的图像与性质

抛物线 y = ax^2 + bx + c 开口向上，当 a > 0 时函数有最小值。
对称轴公式为 x = -b/(2a)，顶点坐标为 (-b/(2a), (4ac-b^2)/(4a))。
"""


def test_locate_exact_and_normalized():
    blocks = split_blocks(TEXT)

    exact = locate("对称轴公式为 x = -b/(2a)", blocks)
    assert exact is not None
    assert exact.normalized is False
    assert TEXT[exact.char_start : exact.char_end] == "对称轴公式为 x = -b/(2a)"

    # 多空格差异 → 归一化命中，但区间仍指向原文真实位置
    fuzzy = locate("开口向上，当   a > 0", blocks)
    assert fuzzy is not None
    assert fuzzy.normalized is True
    sliced = TEXT[fuzzy.char_start : fuzzy.char_end]
    assert " ".join(sliced.split()) == " ".join("开口向上，当   a > 0".split())


def test_locate_missing_and_empty():
    blocks = split_blocks(TEXT)
    assert locate("这句话原文里没有", blocks) is None
    assert locate("   ", blocks) is None


def test_verify_splits_verified_and_unverified():
    blocks = split_blocks(TEXT)
    verified, unverified = verify(["对称轴公式", "编造的句子"], blocks)
    assert len(verified) == 1
    assert unverified == ["编造的句子"]


class _StubOrchestrator:
    """跳过模型，直接返回给定结构化结果（用于验证引用校验逻辑）。"""

    def __init__(self, parsed) -> None:
        self._parsed = parsed

    async def run_structured(self, **kwargs) -> RunResult:
        return RunResult(
            data=self._parsed, run_id="stub", attempts=1, provider="stub", model="stub-1"
        )


async def test_analyze_keeps_verbatim_evidence_with_location(client, monkeypatch):
    from app.modules.materials import service as materials_service
    from app.modules.materials.schemas import (
        DifficultPointModel,
        KnowledgePointModel,
        SummaryModel,
    )

    parsed = SummaryModel(
        summary="二次函数的顶点与对称轴",
        knowledge_points=[
            KnowledgePointModel(
                name="对称轴",
                summary="x = -b/(2a)",
                evidence=["对称轴公式为 x = -b/(2a)"],
                difficulty="基础",
            ),
            KnowledgePointModel(
                name="编造", summary="原文没有", evidence=["这句话原文里没有"], difficulty="基础"
            ),
        ],
        difficult_points=[
            DifficultPointModel(
                point="顶点坐标",
                reason="易错",
                evidence=["顶点坐标为 (-b/(2a), (4ac-b^2)/(4a))"],
            )
        ],
        suggestions=["多练配方"],
    )
    monkeypatch.setattr(
        materials_service,
        "make_orchestrator",
        lambda session, **kwargs: _StubOrchestrator(parsed),
    )

    up = await client.post(
        "/api/v1/materials/upload",
        files={"file": ("note.txt", TEXT.encode("utf-8"), "text/plain")},
        data={"title": "二次函数笔记", "subject": "数学"},
    )
    material_id = up.json()["data"]["id"]

    body = (
        await client.post(f"/api/v1/materials/{material_id}/analyze", json={"type": "summarize"})
    ).json()
    result = body["data"]["result"]

    # 找不到原文依据的要点被剔除，留下的带原文定位
    assert [p["name"] for p in result["knowledge_points"]] == ["对称轴"]
    kept = result["knowledge_points"][0]
    citation = kept["citations"][0]
    assert citation["char_end"] > citation["char_start"]
    assert TEXT[citation["char_start"] : citation["char_end"]] == "对称轴公式为 x = -b/(2a)"
    assert len(result["difficult_points"]) == 1

    check = result["citation_check"]
    assert check["verified"] == 2
    assert check["dropped"] == 1
    assert check["dropped_points"][0]["name"] == "编造"
    assert check["dropped_points"][0]["reason"] == "evidence_not_in_source"


async def test_analyze_with_mock_drops_unverifiable_points(client):
    """Mock Provider 的 evidence 是占位串，定位不到原文 → 全部剔除，不留无据结论。"""

    up = await client.post(
        "/api/v1/materials/upload",
        files={"file": ("note.txt", TEXT.encode("utf-8"), "text/plain")},
        data={"title": "二次函数笔记", "subject": "数学"},
    )
    material_id = up.json()["data"]["id"]

    body = (
        await client.post(f"/api/v1/materials/{material_id}/analyze", json={"type": "summarize"})
    ).json()
    result = body["data"]["result"]

    assert result["knowledge_points"] == []
    assert result["difficult_points"] == []
    assert result["citation_check"]["dropped"] == 2
    assert result["summary"]  # 摘要本身不带引用，保留
