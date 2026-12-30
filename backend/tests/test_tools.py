"""函数图绘图指令测试（确定性工具，不涉及模型）。"""

from __future__ import annotations


async def test_quadratic_graph_spec(client):
    resp = await client.post(
        "/api/v1/tools/function-graph",
        json={"expr": "x**2 - 3*x + 2", "xmin": -2, "xmax": 5, "samples": 141},
    )
    body = resp.json()
    assert body["code"] == 0
    data = body["data"]
    assert data["tool_version"].startswith("function_graph@")
    assert len(data["points"]) > 50
    # y = x^2 - 3x + 2 的两个零点约为 1 与 2
    zeros = sorted(z[0] for z in data["zeros"])
    assert any(abs(z - 1.0) < 0.15 for z in zeros)
    assert any(abs(z - 2.0) < 0.15 for z in zeros)
    # 顶点约在 (1.5, -0.25)
    vertex = next(p for p in data["key_points"] if p["type"] == "vertex")
    assert abs(vertex["x"] - 1.5) < 0.01
    assert abs(vertex["y"] + 0.25) < 0.01


async def test_invalid_expression(client):
    resp = await client.post("/api/v1/tools/function-graph", json={"expr": "x +* 3"})
    assert resp.json()["code"] == 50001
