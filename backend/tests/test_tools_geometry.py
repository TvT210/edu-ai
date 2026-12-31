"""教学工具域测试：可动函数图（参数绑定）与几何示意图。"""

from __future__ import annotations


async def test_function_graph_without_params(client):
    resp = await client.post("/api/v1/tools/function-graph", json={"expr": "x**2 - 3*x + 2"})
    body = resp.json()
    assert body["code"] == 0, body
    data = body["data"]
    assert data["points"]
    assert data["zeros"]
    assert data["tool_version"].startswith("function_graph@")


async def test_function_graph_with_params_is_animatable(client):
    """带参数 → 可动函数图：参数变，顶点跟着变。"""

    payload = {
        "expr": "a*x**2 + b*x + c",
        "params": [
            {"name": "a", "value": 1, "min": 0.5, "max": 3, "step": 0.5},
            {"name": "b", "value": -4, "min": -10, "max": 10, "step": 1},
            {"name": "c", "value": 3, "min": -10, "max": 10, "step": 1},
        ],
    }
    resp = await client.post("/api/v1/tools/function-graph", json=payload)
    body = resp.json()
    assert body["code"] == 0, body
    data = body["data"]
    # 符号表达式保留，另有代入后的表达式
    assert data["expr"] == "a*x**2 + b*x + c"
    assert data["evaluated_expr"] == "1*x**2 + -4*x + 3"
    assert [p["name"] for p in data["params"]] == ["a", "b", "c"]
    assert data["params"][0]["min"] == 0.5

    vertex = next((k for k in data["key_points"] if k["type"] == "vertex"), None)
    assert vertex is not None
    assert abs(vertex["x"] - 2) < 0.01

    # 改参数 → 顶点跟着动
    moved = {**payload, "params": [dict(p) for p in payload["params"]]}
    moved["params"][0] = {**moved["params"][0], "value": 2}
    moved["params"][1] = {**moved["params"][1], "value": 0}
    moved["params"][2] = {**moved["params"][2], "value": 0}
    resp2 = await client.post("/api/v1/tools/function-graph", json=moved)
    data2 = resp2.json()["data"]
    vertex2 = next((k for k in data2["key_points"] if k["type"] == "vertex"), None)
    assert vertex2 is not None
    assert abs(vertex2["x"]) < 0.01


async def test_function_graph_rejects_bad_param(client):
    resp = await client.post(
        "/api/v1/tools/function-graph",
        json={"expr": "a*x", "params": [{"name": "2x", "value": 1, "min": 0, "max": 2}]},
    )
    body = resp.json()
    assert body["code"] == 10001


async def test_geometry_triangle(client):
    resp = await client.post(
        "/api/v1/tools/geometry-figure",
        json={
            "kind": "triangle",
            "points": [
                {"x": 0, "y": 0, "label": "A"},
                {"x": 4, "y": 0, "label": "B"},
                {"x": 0, "y": 3, "label": "C"},
            ],
        },
    )
    body = resp.json()
    assert body["code"] == 0, body
    data = body["data"]
    assert data["kind"] == "triangle"
    assert len(data["points"]) == 3
    assert len(data["edges"]) == 3
    assert {label["text"] for label in data["labels"]} == {"A", "B", "C"}
    assert data["axes"]["x"]["max"] > 4


async def test_geometry_circle_and_angle(client):
    circle = await client.post(
        "/api/v1/tools/geometry-figure",
        json={"kind": "circle", "center": {"x": 0, "y": 0}, "radius": 2},
    )
    data = circle.json()["data"]
    assert data["kind"] == "circle"
    assert len(data["points"]) == 121

    angle = await client.post(
        "/api/v1/tools/geometry-figure",
        json={"kind": "angle", "vertex": {"x": 0, "y": 0}, "angle": 60, "length": 3},
    )
    data = angle.json()["data"]
    assert data["kind"] == "angle"
    assert any("60" in label["text"] for label in data["labels"])


async def test_geometry_rejects_unknown_kind(client):
    resp = await client.post("/api/v1/tools/geometry-figure", json={"kind": "五角星"})
    body = resp.json()
    assert body["code"] == 10001
