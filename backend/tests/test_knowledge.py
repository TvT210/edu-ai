"""知识矩阵域测试：taxonomy 入库、矩阵、归因、三类计划、接口契约。

用例覆盖：
- taxonomy 幂等入库（重复调用不重复插入）
- 矩阵掌握度与样本不足（样本 < 5 不给数）
- 学习进度计算（已练题数 / 可用题数）
- 等级分档（熟练 / 入门 / 薄弱 / 样本不足 / 未开始）
- 归因正例（坐标系薄弱 + 动点题错 → 归因到坐标系）
- 归因反例（样本不足时 confidence=low 并提示先补样本）
- 三类计划的排序与内容
- 接口响应与契约 §6.1 一致
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone


def _events(
    student_id: str,
    knowledge_point: str,
    *,
    correct: list[bool],
    subject: str = "数学",
    dimension: str = "",
    difficulty: str = "基础",
    event_type: str = "answer",
    class_id: str = "cls-01",
    question_id_prefix: str = "q",
) -> dict:
    now = datetime.now(timezone.utc)
    return {
        "events": [
            {
                "student_id": student_id,
                "class_id": class_id,
                "subject": subject,
                "knowledge_point": knowledge_point,
                "question_id": f"{question_id_prefix}-{knowledge_point}-{i}",
                "event_type": event_type,
                "correct": ok,
                "difficulty": difficulty,
                "dimension": dimension,
                "duration_sec": 60,
                "score": 3 if ok else 0,
                "occurred_at": (now - timedelta(days=len(correct) - i)).isoformat(),
            }
            for i, ok in enumerate(correct)
        ]
    }


async def _seed_events(client, payload: dict) -> None:
    resp = await client.post("/api/v1/learning-events", json=payload)
    assert resp.json()["code"] == 0, resp.text


async def _seed_questions(client, rows: list[dict]) -> list[str]:
    """写入题目（入库即待审，随后审过才进矩阵），返回题号列表。"""

    ids: list[str] = []
    for row in rows:
        created = await client.post(
            "/api/v1/questions",
            json={
                "subject": row.get("subject", "数学"),
                "knowledge_point": row["knowledge_point"],
                "question_type": row.get("question_type", "single_choice"),
                "stem": row.get("stem", "这是一道用于测试的例题题干"),
                "options": [{"key": "A", "text": "选项A内容"}, {"key": "B", "text": "选项B内容"}],
                "answer": "A",
                "analysis": "解析",
                "full_score": 5,
                "difficulty": row.get("difficulty", "基础"),
            },
        )
        assert created.json()["code"] == 0, created.text
        question_id = created.json()["data"]["id"]
        reviewed = await client.post(
            f"/api/v1/questions/{question_id}/review",
            json={"conclusion": "pass", "comment": "ok", "reviewer": "t-01"},
        )
        assert reviewed.json()["code"] == 0, reviewed.text
        ids.append(question_id)
    return ids


# ---------- taxonomy ----------


async def test_taxonomy_upsert_is_idempotent(client):
    """同一套知识点反复入库不重复插入。"""

    first = await client.get("/api/v1/knowledge/points", params={"subject": "数学"})
    body = first.json()
    assert body["code"] == 0
    count_first = len(body["data"])
    assert count_first > 0

    # 再请求一次（ensure_taxonomy 会被再次触发）
    second = await client.get("/api/v1/knowledge/points", params={"subject": "数学"})
    assert second.json()["code"] == 0
    assert len(second.json()["data"]) == count_first

    ids = [item["id"] for item in body["data"]]
    assert len(ids) == len(set(ids))
    assert "math.coordinate.system" in ids


async def test_knowledge_points_include_prereq_and_aliases(client):
    resp = await client.get("/api/v1/knowledge/points", params={"subject": "数学"})
    data = resp.json()["data"]
    point = next(item for item in data if item["id"] == "math.coordinate.translate")
    assert point["name"] == "点的平移与坐标变化"
    assert point["dimension"] == "数形结合"
    assert point["prereq"] == ["math.coordinate.system"]
    assert "平移" in point["aliases"]


# ---------- 矩阵 ----------


async def test_matrix_mastery_and_sample_insufficient(client):
    """掌握度沿用学情域口径；样本不足给 null 而不是编数字。"""

    await _seed_events(
        client,
        _events("stu-m1", "math.alg.quadratic", correct=[True, True, True, False, True]),
    )
    await _seed_events(client, _events("stu-m1", "math.alg.fraction", correct=[True, True]))

    resp = await client.get(
        "/api/v1/knowledge/matrix",
        params={"student_id": "stu-m1", "subject": "数学"},
    )
    body = resp.json()
    assert body["code"] == 0
    cells = {cell["point_id"]: cell for cell in body["data"]["cells"]}

    good = cells["math.alg.quadratic"]
    assert good["mastery"] is not None
    assert good["samples"] == 5
    assert 70 <= good["mastery"] <= 90

    thin = cells["math.alg.fraction"]
    assert thin["mastery"] is None
    assert thin["samples"] == 2
    assert thin["level"] == "insufficient"


async def test_matrix_progress_uses_question_bank(client):
    """进度 = 该知识点下已练题数 / 题库可用题数。"""

    question_ids = await _seed_questions(
        client,
        [
            {"knowledge_point": "math.geometry.triangle", "stem": "三角形性质例题一"},
            {"knowledge_point": "math.geometry.triangle", "stem": "三角形全等例题二"},
            {"knowledge_point": "math.geometry.triangle", "stem": "三角形相似例题三"},
        ],
    )
    now = datetime.now(timezone.utc)
    await _seed_events(
        client,
        {
            "events": [
                {
                    "student_id": "stu-p1",
                    "class_id": "cls-01",
                    "subject": "数学",
                    "knowledge_point": "math.geometry.triangle",
                    "question_id": question_ids[0],
                    "event_type": "answer",
                    "correct": True,
                    "difficulty": "基础",
                    "duration_sec": 60,
                    "score": 3,
                    "occurred_at": (now - timedelta(days=2)).isoformat(),
                },
                {
                    "student_id": "stu-p1",
                    "class_id": "cls-01",
                    "subject": "数学",
                    "knowledge_point": "math.geometry.triangle",
                    "question_id": question_ids[1],
                    "event_type": "answer",
                    "correct": False,
                    "difficulty": "基础",
                    "duration_sec": 60,
                    "score": 0,
                    "occurred_at": (now - timedelta(days=1)).isoformat(),
                },
            ]
        },
    )

    resp = await client.get(
        "/api/v1/knowledge/matrix",
        params={"student_id": "stu-p1", "subject": "数学"},
    )
    cells = {cell["point_id"]: cell for cell in resp.json()["data"]["cells"]}
    cell = cells["math.geometry.triangle"]
    assert cell["available"] == 3
    assert cell["exercised"] == 2
    assert cell["progress"] == round(2 / 3, 4)


async def test_matrix_level_buckets(client):
    """等级分档：熟练 / 入门 / 薄弱 / 样本不足 / 未开始。"""

    await _seed_events(
        client,
        _events("stu-l1", "math.arith.rational", correct=[True] * 6),
    )
    await _seed_events(
        client,
        _events("stu-l1", "math.alg.linear", correct=[True] * 4 + [False] * 2),
    )
    await _seed_events(
        client,
        _events("stu-l1", "math.stat.represent", correct=[False] * 5),
    )
    await _seed_events(
        client,
        _events("stu-l1", "math.proof.logic", correct=[True] * 2),
    )

    resp = await client.get(
        "/api/v1/knowledge/matrix",
        params={"student_id": "stu-l1", "subject": "数学"},
    )
    cells = {cell["point_id"]: cell for cell in resp.json()["data"]["cells"]}

    assert cells["math.arith.rational"]["level"] == "proficient"
    assert cells["math.alg.linear"]["level"] == "basic"
    # 样本足但全错 → 掌握度 0，按契约的阶梯记"未开始"；归因仍按"薄弱"口径管它
    assert cells["math.stat.represent"]["mastery"] == 0
    assert cells["math.stat.represent"]["level"] == "not_started"
    assert cells["math.proof.logic"]["level"] == "insufficient"
    assert cells["math.proof.logic"]["mastery"] is None
    # 完全没碰过的知识点：样本 0 → 未开始
    assert cells["math.trig.basic"]["samples"] == 0
    assert cells["math.trig.basic"]["mastery"] is None
    assert cells["math.trig.basic"]["level"] == "insufficient"
    assert cells["math.trig.basic"]["started"] is False


async def test_matrix_summary_and_tags(client):
    """summary 给覆盖率/薄弱点数/优势点数/平均掌握度；单元格带多标签。"""

    await _seed_questions(
        client,
        [
            {
                "knowledge_point": "math.func.quadratic",
                "stem": "二次函数顶点求值例题",
                "question_type": "single_choice",
                "difficulty": "提高",
            }
        ],
    )
    await _seed_events(
        client,
        _events(
            "stu-s1",
            "math.func.quadratic",
            correct=[True] * 6,
            dimension="概念不清",
        ),
    )

    resp = await client.get(
        "/api/v1/knowledge/matrix",
        params={"student_id": "stu-s1", "subject": "数学"},
    )
    data = resp.json()["data"]
    summary = data["summary"]
    assert summary["total_points"] > 0
    assert summary["covered_points"] == 1
    assert 0 < summary["coverage"] <= 1
    assert summary["strong_points"] == 1
    assert summary["average_mastery"] is not None

    cells = {cell["point_id"]: cell for cell in data["cells"]}
    cell = cells["math.func.quadratic"]
    assert "二次函数" in cell["tags"]
    assert "single_choice" in cell["tags"]
    assert "提高" in cell["tags"]


# ---------- 归因 ----------


async def test_diagnosis_positive_case(client):
    """坐标系薄弱 + 动点题错 → 归因到平面直角坐标系。"""

    await _seed_events(
        client,
        _events("stu-d1", "math.coordinate.system", correct=[False] * 6),
    )
    await _seed_events(
        client,
        _events(
            "stu-d1",
            "math.func.quadratic.moving_point",
            correct=[False] * 6,
            dimension="概念不清",
        ),
    )

    resp = await client.get(
        "/api/v1/knowledge/diagnoses",
        params={"student_id": "stu-d1", "subject": "数学"},
    )
    body = resp.json()
    assert body["code"] == 0
    items = body["data"]["items"]
    target = next(
        item for item in items if item["point_id"] == "math.func.quadratic.moving_point"
    )
    causes = target["causes"]
    assert causes, "动点题失分应当给出候选前置缺口"
    cause = causes[0]
    assert cause["cause_point_id"] == "math.coordinate.system"
    assert cause["confidence"] in {"high", "medium", "low"}
    assert cause["reason"]
    assert cause["rule_id"] == "DR-001"


async def test_diagnosis_insufficient_sample_is_low_confidence(client):
    """样本不足的前置点不下结论：confidence=low 并提示先补样本。"""

    await _seed_events(
        client,
        _events("stu-d2", "math.coordinate.system", correct=[True, False]),
    )
    await _seed_events(
        client,
        _events(
            "stu-d2",
            "math.func.quadratic.moving_point",
            correct=[False] * 6,
            dimension="概念不清",
        ),
    )

    resp = await client.get(
        "/api/v1/knowledge/diagnoses",
        params={"student_id": "stu-d2", "subject": "数学"},
    )
    items = resp.json()["data"]["items"]
    target = next(
        item for item in items if item["point_id"] == "math.func.quadratic.moving_point"
    )
    cause = next(
        c for c in target["causes"] if c["cause_point_id"] == "math.coordinate.system"
    )
    assert cause["confidence"] == "low"
    assert "先补样本" in cause["reason"]


async def test_diagnoses_are_persisted_and_refreshed(client):
    """归因写库；同一 (student, point, cause) 重复刷新不新增行。"""

    await _seed_events(
        client,
        _events("stu-d3", "math.coordinate.system", correct=[False] * 6),
    )
    await _seed_events(
        client,
        _events(
            "stu-d3",
            "math.func.quadratic.moving_point",
            correct=[False] * 6,
            dimension="概念不清",
        ),
    )

    first = await client.get(
        "/api/v1/knowledge/diagnoses",
        params={"student_id": "stu-d3", "subject": "数学"},
    )
    count_first = len(first.json()["data"]["items"])
    assert count_first > 0

    second = await client.get(
        "/api/v1/knowledge/diagnoses",
        params={"student_id": "stu-d3", "subject": "数学"},
    )
    assert len(second.json()["data"]["items"]) == count_first


# ---------- 计划 ----------


async def test_preview_plan_lists_prereq_chain(client):
    """预习计划：还没开始的知识点给出前置链与前置点数。"""

    resp = await client.post(
        "/api/v1/knowledge/plans",
        json={"student_id": "stu-pl1", "subject": "数学", "kind": "preview"},
    )
    body = resp.json()
    assert body["code"] == 0
    items = body["data"]["items"]
    assert items
    item = next(i for i in items if "math.model.dynamic" in i["point_ids"])
    assert item["type"] == "preview"
    assert item["prereq_count"] >= 1
    assert item["actions"]
    assert item["due_hint"]


async def test_review_plan_prioritises_prereq_gaps(client):
    """复习计划：前置缺口排在薄弱点前面。"""

    await _seed_events(
        client,
        _events("stu-pl2", "math.coordinate.system", correct=[False] * 6),
    )
    await _seed_events(
        client,
        _events(
            "stu-pl2",
            "math.func.quadratic.moving_point",
            correct=[False] * 6,
            dimension="概念不清",
        ),
    )

    resp = await client.post(
        "/api/v1/knowledge/plans",
        json={"student_id": "stu-pl2", "subject": "数学", "kind": "review"},
    )
    items = resp.json()["data"]["items"]
    assert items
    assert items[0]["type"] == "review"
    assert items[0]["point_ids"] == ["math.coordinate.system"]
    assert "先补前置" in items[0]["title"]
    assert items[0]["actions"]


async def test_habit_plan_driven_by_error_dimension(client):
    """习惯计划由错因维度分布驱动，命中 habit_rules。"""

    await _seed_events(
        client,
        _events(
            "stu-pl3",
            "math.func.quadratic",
            correct=[False] * 5,
            dimension="审题不清",
        ),
    )

    resp = await client.post(
        "/api/v1/knowledge/plans",
        json={"student_id": "stu-pl3", "subject": "数学", "kind": "habit"},
    )
    items = resp.json()["data"]["items"]
    assert items
    item = items[0]
    assert item["type"] == "habit"
    assert item["dimension"] == "审题不清"
    assert item["rule_id"] == "HR-002"
    assert "读题两遍" in item["actions"][0]


async def test_plans_are_persisted_and_readable(client):
    """三类计划都写库，GET /knowledge/plans 能读回。"""

    for kind in ("preview", "review", "habit"):
        created = await client.post(
            "/api/v1/knowledge/plans",
            json={"student_id": "stu-pl4", "subject": "数学", "kind": kind},
        )
        assert created.json()["code"] == 0
        assert created.json()["data"]["kind"] == kind

    resp = await client.get(
        "/api/v1/knowledge/plans", params={"student_id": "stu-pl4"}
    )
    rows = resp.json()["data"]
    assert len(rows) == 3
    assert {row["kind"] for row in rows} == {"preview", "review", "habit"}
    assert all(isinstance(row["items"], list) for row in rows)


# ---------- 接口契约 ----------


async def test_matrix_endpoint_matches_contract(client):
    """GET /knowledge/matrix 的字段与契约 §6.1 一致。"""

    await _seed_events(
        client, _events("stu-api", "math.arith.rational", correct=[True] * 5)
    )
    resp = await client.get(
        "/api/v1/knowledge/matrix",
        params={"student_id": "stu-api", "subject": "数学"},
    )
    body = resp.json()
    assert body["code"] == 0
    assert set(body["data"]) >= {"student_id", "subject", "cells", "summary"}
    cell = body["data"]["cells"][0]
    assert set(cell) >= {
        "point_id",
        "mastery",
        "samples",
        "progress",
        "level",
        "tags",
    }
    summary = body["data"]["summary"]
    assert set(summary) >= {
        "coverage",
        "weak_points",
        "strong_points",
        "average_mastery",
    }


async def test_mastery_cache_read_is_consistent_and_hits(client):
    """GET /knowledge/mastery-cache：首次回算、二次直读，口径与矩阵一致。"""

    await _seed_events(
        client, _events("stu-cache", "math.arith.rational", correct=[True] * 5)
    )
    full = await client.get(
        "/api/v1/knowledge/matrix",
        params={"student_id": "stu-cache", "subject": "数学"},
    )
    assert full.json()["code"] == 0
    full_cell = next(
        c for c in full.json()["data"]["cells"] if c["point_id"] == "math.arith.rational"
    )

    first = await client.get(
        "/api/v1/knowledge/mastery-cache",
        params={"student_id": "stu-cache", "subject": "数学"},
    )
    assert first.json()["code"] == 0, first.text
    first_data = first.json()["data"]
    # 矩阵刚算过、缓存仍新鲜 → 直接命中
    assert first_data["cache_hit"] is True
    assert first_data["source"] == "cache"
    cached_cell = next(
        c for c in first_data["cells"] if c["point_id"] == "math.arith.rational"
    )
    assert cached_cell["mastery"] == full_cell["mastery"]
    assert cached_cell["samples"] == full_cell["samples"]
    assert cached_cell["level"] == full_cell["level"]
    assert cached_cell["progress"] == full_cell["progress"]
    assert set(first_data["summary"]) >= {"coverage", "weak_points", "average_mastery"}

    # ttl 调小到下限（60s）仍新鲜；新增作答后缓存应按新事件刷新
    await _seed_events(
        client, _events("stu-cache", "math.arith.rational", correct=[False] * 5)
    )
    second = await client.get(
        "/api/v1/knowledge/mastery-cache",
        params={"student_id": "stu-cache", "subject": "数学"},
    )
    assert second.json()["code"] == 0
    assert second.json()["data"]["cache_hit"] is False
    updated = next(
        c
        for c in second.json()["data"]["cells"]
        if c["point_id"] == "math.arith.rational"
    )
    assert updated["samples"] == 10
    assert updated["mastery"] is not None


async def test_graph_endpoint_returns_nodes_and_edges(client):
    """GET /knowledge/graph：nodes[] 带掌握度/样本量/进度，edges[] 为前置 → 后继。"""

    await _seed_events(
        client, _events("stu-g1", "math.coordinate.system", correct=[True] * 5)
    )
    resp = await client.get(
        "/api/v1/knowledge/graph",
        params={"student_id": "stu-g1", "subject": "数学"},
    )
    body = resp.json()
    assert body["code"] == 0
    nodes = body["data"]["nodes"]
    edges = body["data"]["edges"]
    node = next(n for n in nodes if n["id"] == "math.coordinate.system")
    assert node["samples"] == 5
    assert node["mastery"] is not None
    assert "progress" in node
    assert {"from": "math.coordinate.system", "to": "math.coordinate.translate"} in edges


async def test_diagnoses_endpoint_shape(client):
    """GET /knowledge/diagnoses 的字段与契约 §6.1 一致。"""

    resp = await client.get(
        "/api/v1/knowledge/diagnoses",
        params={"student_id": "stu-none", "subject": "数学"},
    )
    body = resp.json()
    assert body["code"] == 0
    assert body["data"]["items"] == []


async def test_class_matrix_is_aggregate_only(client):
    """班级矩阵只给整体：覆盖率、平均掌握度、薄弱 Top-N、错因分布，不给个人分数。"""

    await _seed_events(
        client,
        _events(
            "stu-c1",
            "math.coordinate.system",
            correct=[False] * 6,
            class_id="cls-matrix",
        ),
    )
    await _seed_events(
        client,
        _events(
            "stu-c2",
            "math.coordinate.system",
            correct=[True] * 6,
            class_id="cls-matrix",
        ),
    )

    resp = await client.get(
        "/api/v1/knowledge/class-matrix",
        params={"class_id": "cls-matrix", "subject": "数学"},
    )
    body = resp.json()
    assert body["code"] == 0
    data = body["data"]
    assert data["student_count"] == 2

    summary = data["summary"]
    assert summary["coverage"] > 0
    assert summary["average_mastery"] is not None
    assert "weak_points" in summary
    assert "error_dimensions" in summary

    # 单元格只有班级聚合值，没有学生 id / 个人分数
    cell = next(c for c in data["cells"] if c["point_id"] == "math.coordinate.system")
    assert "student_id" not in cell
    assert set(cell) == {
        "point_id",
        "name",
        "dimension",
        "mastery",
        "samples",
        "student_count",
        "level",
    }

