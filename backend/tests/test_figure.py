"""复合制图域测试：引擎（确定性计算）+ 校验器 + 从题干推图。

覆盖：坐标映射（数据坐标 ↔ 生效区间）、多函数交点、参数代入后关键点变化、
刻度建议、校验器挑错、从题干抽函数式与点、模型不可用时如实降级、接口字段与契约一致。
"""

from __future__ import annotations

import math

import pytest

from app.modules.figure import engine, service


def _spec(**overrides) -> dict:
    """一份基础的坐标系图（两条函数 + 一个点）。"""

    spec = {
        "kind": "coordinate",
        "axes": {"x": {"min": -10, "max": 10}, "y": {"min": -10, "max": 10}},
        "functions": [
            {"id": "f1", "expr": "x**2 - 3*x + 2", "label": "y = x^2 - 3x + 2", "token": "primary"},
            {"id": "f2", "expr": "2*x + 1", "label": "y = 2x + 1", "token": "accent"},
        ],
        "points": [{"id": "A", "x": 1, "y": 0, "label": "A", "token": "accent"}],
    }
    spec.update(overrides)
    return spec


# ---------- 引擎：采样、关键点、交点、刻度 ----------

def test_build_figure_samples_zeros_and_key_points():
    """函数图算齐：采样点、零点、顶点与对称轴。"""

    figure = engine.build_figure(_spec())
    first = figure["functions"][0]
    assert first["points"], "应返回采样点"
    assert first["zeros"] == [[1.0, 0.0], [2.0, 0.0]]
    vertex = next(k for k in first["key_points"] if k["type"] == "vertex")
    assert abs(vertex["x"] - 1.5) < 1e-6
    assert abs(vertex["y"] + 0.25) < 1e-6
    axis = next(k for k in first["key_points"] if k["type"] == "axis")
    assert abs(axis["x"] - 1.5) < 1e-6
    assert figure["tool_version"].startswith("figure@")


def test_build_figure_computes_pairwise_intersections():
    """两条函数的交点：x^2-3x+2 = 2x+1 → x = (5±√21)/2。"""

    figure = engine.build_figure(_spec())
    intersections = figure["intersections"]
    assert len(intersections) == 2
    # 按 x 排序
    assert intersections[0]["x"] < intersections[1]["x"]
    expected = [(5 - math.sqrt(21)) / 2, (5 + math.sqrt(21)) / 2]
    for point, want in zip(intersections, expected):
        assert abs(point["x"] - want) < 1e-4
        assert abs(point["y"] - (2 * want + 1)) < 1e-4
        assert point["functions"] == ["f1", "f2"]


def test_build_figure_maps_coordinates_into_axis_ranges():
    """数据坐标落在生效区间内（坐标映射的输入侧）。"""

    figure = engine.build_figure(_spec())
    axes = figure["axes"]
    for point in figure["functions"][0]["points"]:
        assert axes["x"]["min"] <= point[0] <= axes["x"]["max"]
    # 采样点按 x 升序
    xs = [point[0] for point in figure["functions"][0]["points"]]
    assert xs == sorted(xs)


def test_params_substitution_moves_key_points():
    """可动函数图：参数代入后顶点跟着变。"""

    spec = _spec(
        functions=[
            {
                "id": "f1",
                "expr": "a*x**2 - 3*x + 2",
                "params": [
                    {"name": "a", "value": 1, "min": 0.5, "max": 3, "step": 0.5, "label": "a"}
                ],
            }
        ]
    )
    figure = engine.build_figure(spec)
    first = figure["functions"][0]
    assert first["expr"] == "a*x**2 - 3*x + 2"
    assert "1" in first["evaluated_expr"]
    vertex = next(k for k in first["key_points"] if k["type"] == "vertex")
    assert abs(vertex["x"] - 1.5) < 1e-6

    moved = _spec(
        functions=[
            {
                "id": "f1",
                "expr": "a*x**2 - 3*x + 2",
                "params": [
                    {"name": "a", "value": 2, "min": 0.5, "max": 3, "step": 0.5, "label": "a"}
                ],
            }
        ]
    )
    vertex2 = next(
        k for k in engine.build_figure(moved)["functions"][0]["key_points"] if k["type"] == "vertex"
    )
    assert abs(vertex2["x"] - 0.75) < 1e-6, "参数变大 → 顶点往原点靠"


def test_ticks_are_nice_numbers():
    """刻度间隔是 1/2/5×10^n，刻度值落在区间内。"""

    figure = engine.build_figure(_spec())
    ticks = figure["ticks"]
    for step in (ticks["x_step"], ticks["y_step"]):
        mantissa = step / (10 ** math.floor(math.log10(step)))
        assert round(mantissa, 6) in (1.0, 2.0, 5.0, 10.0)
    axes = figure["axes"]
    assert ticks["x"] == [-10, -5, 0, 5, 10]
    for value in ticks["y"]:
        assert axes["y"]["min"] <= value <= axes["y"]["max"]


def test_axes_suggestion_follows_data():
    """坐标轴建议是数据驱动的 nice 区间（没给 axes 时）。"""

    spec = _spec(axes=None)
    spec.pop("axes")
    figure = engine.build_figure(spec)
    suggested = figure["axes_suggested"]
    assert suggested["x"]["min"] <= -10 and suggested["x"]["max"] >= 10
    assert suggested["y"]["max"] >= 72  # x^2-3x+2 在 [-10,10] 上的最大值
    # 没给 axes 时，生效区间就是建议区间
    assert figure["axes"]["x"]["min"] == suggested["x"]["min"]
    assert figure["axes"]["y"]["max"] == suggested["y"]["max"]


def test_geometry_objects_pass_through():
    """点 / 线段 / 多边形 / 圆 / 标注 / 直角标记原样透传。"""

    spec = {
        "kind": "geometry",
        "axes": {"x": {"min": -10, "max": 10}, "y": {"min": -10, "max": 10}},
        "points": [{"id": "A", "x": 0, "y": 0, "label": "A"}],
        "segments": [{"id": "s1", "from": [0, 0], "to": [4, 0], "label": "AB"}],
        "polygons": [{"id": "p1", "points": [[0, 0], [4, 0], [0, 3]], "label": "△ABC"}],
        "circles": [{"id": "c1", "center": [0, 0], "radius": 2, "label": "⊙O"}],
        "annotations": [{"id": "a1", "text": "顶点", "x": 2, "y": -1, "anchor": "ne"}],
        "marks": [{"id": "m1", "x": 2, "y": -1, "kind": "right_angle", "size": 0.4}],
    }
    figure = engine.build_figure(spec)
    assert figure["points"] == spec["points"]
    assert figure["segments"] == spec["segments"]
    assert figure["polygons"] == spec["polygons"]
    assert figure["circles"] == spec["circles"]
    assert figure["annotations"] == spec["annotations"]
    assert figure["marks"] == spec["marks"]
    assert figure["problems"] == []


# ---------- 校验器 ----------

def test_validate_rejects_point_outside_viewport():
    """点超出视窗要报出来。"""

    spec = _spec(points=[{"id": "A", "x": 30, "y": 0}])
    problems = engine.validate_figure(spec)
    assert problems, "越界的点应被挑出来"
    assert any("A" in problem and "超出视窗" in problem for problem in problems)


def test_validate_rejects_bad_expression():
    """表达式解析不了要报出来。"""

    spec = _spec(functions=[{"id": "f1", "expr": "x**2 +"}])
    problems = engine.validate_figure(spec)
    assert any("无法解析" in problem for problem in problems)


def test_validate_rejects_bad_geometry():
    """多边形不足 3 个点、圆半径非正要报出来。"""

    spec = {
        "kind": "geometry",
        "polygons": [{"id": "p1", "points": [[0, 0], [1, 1]]}],
        "circles": [{"id": "c1", "center": [0, 0], "radius": 0}],
    }
    problems = engine.validate_figure(spec)
    assert any("3 个顶点" in problem for problem in problems)
    assert any("半径" in problem for problem in problems)


def test_validate_checks_kind_consistency():
    """kind 与内容自洽：coordinate 没有坐标系轴要报错。"""

    problems = engine.validate_figure(
        {"kind": "coordinate", "functions": [{"id": "f1", "expr": "x"}]}
    )
    assert any("axes" in problem for problem in problems)

    problems = engine.validate_figure({"kind": "geometry", "functions": [{"id": "f1", "expr": "x"}]})
    assert any("geometry" in problem for problem in problems)


def test_validate_rejects_unknown_param_and_bad_anchor():
    """参数名没出现在表达式里、标注锚点不合法都要报出来。"""

    spec = _spec(
        functions=[
            {
                "id": "f1",
                "expr": "x**2",
                "params": [{"name": "k", "value": 1, "min": 0, "max": 2}],
            }
        ],
        annotations=[{"id": "a1", "text": "顶点", "x": 0, "y": 0, "anchor": "zz"}],
    )
    problems = engine.validate_figure(spec)
    assert any("参数 k" in problem for problem in problems)
    assert any("anchor" in problem for problem in problems)


def test_figure_for_question_clips_interactive_parts():
    """题目用图：去掉 params 等交互部分，并再跑一次校验。"""

    spec = _spec(
        functions=[
            {
                "id": "f1",
                "expr": "a*x**2",
                "params": [{"name": "a", "value": 1, "min": 0.5, "max": 3, "step": 0.5}],
            }
        ]
    )
    clipped = engine.figure_for_question(spec)
    assert "params" not in clipped["functions"][0]
    assert clipped["functions"][0]["expr"] == "a*x**2"

    bad = _spec(points=[{"id": "A", "x": 99, "y": 0}])
    with pytest.raises(engine.FigureError) as excinfo:
        engine.figure_for_question(bad)
    assert excinfo.value.problems


# ---------- 从题干推图（确定性） ----------

def test_extract_function_expression_from_text():
    """题干里的 `y=x^2-3x+2` 能抽出表达式。"""

    spec = service.extract_figure_spec("已知函数 y=x^2-3x+2 的图象，求它与 x 轴的交点。")
    assert spec is not None
    assert spec["kind"] == "coordinate"
    assert spec["functions"][0]["expr"] == "x**2-3*x+2"


def test_extract_points_from_text():
    """题干里的点坐标 `P(1,2)` 能抽出来。"""

    spec = service.extract_figure_spec("如图，点 P(1,2) 与 Q(3,4) 在直线 y=2x+1 上。")
    assert spec is not None
    labels = {point["id"]: (point["x"], point["y"]) for point in spec["points"]}
    assert labels["P"] == (1.0, 2.0)
    assert labels["Q"] == (3.0, 4.0)
    assert spec["functions"][0]["expr"] == "2*x+1"


def test_extract_geometry_description_from_text():
    """几何描述（三角形 / 圆）能抽出来。"""

    spec = service.extract_figure_spec("三角形 ABC 的三个顶点为 A(0,0)、B(4,0)、C(0,3)。")
    assert spec is not None
    assert spec["kind"] == "geometry"
    assert spec["polygons"][0]["points"] == [[0.0, 0.0], [4.0, 0.0], [0.0, 3.0]]

    circle = service.extract_figure_spec("圆 O 的圆心为 (0,0)，半径为 2。")
    assert circle is not None
    assert circle["circles"][0]["radius"] == 2.0


def test_extract_returns_none_without_figure_content():
    """题干里没有图 → 不硬凑。"""

    assert service.extract_figure_spec("如图所示，求阴影部分面积。") is None


# ---------- 接口 ----------

async def test_figure_endpoint_matches_contract(client):
    """`POST /tools/figure` 响应字段与契约一致。"""

    resp = await client.post("/api/v1/tools/figure", json=_spec())
    body = resp.json()
    assert body["code"] == 0, body
    data = body["data"]
    assert data["tool_version"].startswith("figure@")
    assert data["functions"][0]["points"]
    assert data["functions"][0]["zeros"]
    assert data["functions"][0]["key_points"]
    assert "intersections" in data
    assert "ticks" in data
    assert data["axes"]["x"]["min"] == -10
    assert data["axes"]["y"]["max"] == 10


async def test_figure_endpoint_rejects_invalid_spec(client):
    """校验不过 → code=10001，并给出原因。"""

    resp = await client.post(
        "/api/v1/tools/figure",
        json=_spec(points=[{"id": "A", "x": 30, "y": 0}]),
    )
    body = resp.json()
    assert body["code"] == 10001, body
    assert body["data"]["problems"]


async def test_figure_endpoint_can_skip_validation(client):
    """关掉校验也照算，但 problems 仍带着问题清单。"""

    resp = await client.post(
        "/api/v1/tools/figure",
        json=_spec(points=[{"id": "A", "x": 30, "y": 0}], validate=False),
    )
    body = resp.json()
    assert body["code"] == 0, body
    assert body["data"]["problems"]


async def test_from_text_endpoint_returns_figure(client):
    """`POST /tools/figure/from-text` 能从题干推出图。"""

    resp = await client.post(
        "/api/v1/tools/figure/from-text",
        json={"text": "已知函数 y=x^2-3x+2，求它的零点。", "subject": "数学"},
    )
    body = resp.json()
    assert body["code"] == 0, body
    data = body["data"]
    assert data["degraded"] is False
    assert data["figure"]["functions"][0]["zeros"] == [[1.0, 0.0], [2.0, 0.0]]
    assert data["source"] == "deterministic"


async def test_from_text_degrades_when_model_unavailable(client, monkeypatch):
    """模型不可用 → 如实降级，不返回半成品图。"""

    from edagent.llm.base import ProviderError
    from edagent.orchestrator import Orchestrator

    async def boom(self, **kwargs):
        raise ProviderError("模型不可用")

    monkeypatch.setattr(Orchestrator, "run_structured", boom)
    resp = await client.post(
        "/api/v1/tools/figure/from-text",
        json={"text": "如图所示，求阴影部分面积。"},
    )
    body = resp.json()
    assert body["code"] == 10002, body
    assert body["data"]["degraded"] is True
    assert body["data"]["figure"] is None
    assert "模型不可用" in body["data"]["reason"]


async def test_from_text_degrades_when_model_output_invalid(client):
    """模型给的图过不了校验 → 如实降级。"""

    resp = await client.post(
        "/api/v1/tools/figure/from-text",
        json={"text": "如图所示，求阴影部分面积。"},
    )
    body = resp.json()
    assert body["code"] == 10002, body
    assert body["data"]["degraded"] is True
    assert body["data"]["figure"] is None
    assert body["data"]["reason"]
