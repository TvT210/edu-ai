"""教学工具域：几何示意图（确定性）。

前端只渲染，不计算：这里把"图形长什么样"算成一份 `graph_spec`，
与 `function_graph` 的输出格式保持一致（`points` / `axes` / `labels`）。

支持的图形：三角形、矩形（两点定对角）、圆、角（顶角 + 角度）、直线（两点 + 斜率）。
"""

from __future__ import annotations

import math
from typing import Any

TOOL_VERSION = "geometry_figure@1.0.0"


class GeometryError(ValueError):
    """几何参数不合法。"""


def _point(x: float, y: float) -> list[float]:
    return [round(float(x), 4), round(float(y), 4)]


def _label_of(point: dict[str, Any], fallback: str) -> str:
    name = str(point.get("label", "")).strip()
    if name:
        return name
    return fallback


def build_geometry_spec(params: dict[str, Any]) -> dict[str, Any]:
    """由结构化参数生成几何绘图指令。"""

    kind = str(params.get("kind", "")).strip()
    if kind == "triangle":
        return _triangle(params)
    if kind == "rectangle":
        return _rectangle(params)
    if kind == "circle":
        return _circle(params)
    if kind == "angle":
        return _angle(params)
    if kind == "line":
        return _line(params)
    raise GeometryError(f"不支持的几何图形：{kind or '(空)'}")


def _points_of(params: dict[str, Any], count: int) -> list[dict[str, Any]]:
    raw = params.get("points") or []
    if not isinstance(raw, list) or len(raw) < count:
        raise GeometryError(f"该图形需要 {count} 个点")
    out: list[dict[str, Any]] = []
    for item in raw:
        if not isinstance(item, dict) or "x" not in item or "y" not in item:
            raise GeometryError("点的格式应为 {x, y}")
        out.append({"x": float(item["x"]), "y": float(item["y"]), "label": str(item.get("label", ""))})
    return out


def _axes_of(points: list[list[float]], margin: float = 1.0) -> dict[str, Any]:
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    return {
        "x": {"min": round(min(xs) - margin, 4), "max": round(max(xs) + margin, 4)},
        "y": {"min": round(min(ys) - margin, 4), "max": round(max(ys) + margin, 4)},
    }


def _triangle(params: dict[str, Any]) -> dict[str, Any]:
    pts = _points_of(params, 3)
    coords = [_point(p["x"], p["y"]) for p in pts]
    labels = [
        {"text": _label_of(p, f"点{chr(65 + i)}"), "x": p["x"], "y": p["y"], "kind": "point"}
        for i, p in enumerate(pts)
    ]
    return {
        "type": "geometry",
        "kind": "triangle",
        "points": coords,
        "edges": [
            {"from": 0, "to": 1},
            {"from": 1, "to": 2},
            {"from": 2, "to": 0},
        ],
        "labels": labels,
        "axes": _axes_of(coords),
        "tool_version": TOOL_VERSION,
    }


def _rectangle(params: dict[str, Any]) -> dict[str, Any]:
    pts = _points_of(params, 2)
    (x1, y1), (x2, y2) = pts[0]["x"], pts[0]["y"], pts[1]["x"], pts[1]["y"]
    corners = [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]
    coords = [_point(x, y) for x, y in corners]
    return {
        "type": "geometry",
        "kind": "rectangle",
        "points": coords,
        "edges": [
            {"from": 0, "to": 1},
            {"from": 1, "to": 2},
            {"from": 2, "to": 3},
            {"from": 3, "to": 0},
        ],
        "labels": [
            {"text": _label_of(p, f"点{chr(65 + i)}"), "x": p["x"], "y": p["y"], "kind": "point"}
            for i, p in enumerate(pts)
        ],
        "axes": _axes_of(coords),
        "tool_version": TOOL_VERSION,
    }


def _circle(params: dict[str, Any]) -> dict[str, Any]:
    center = params.get("center") or {}
    try:
        cx = float(center["x"])
        cy = float(center["y"])
        radius = float(params.get("radius", 1))
    except (KeyError, TypeError, ValueError) as exc:
        raise GeometryError("圆需要 {center:{x,y}, radius}") from exc
    if radius <= 0:
        raise GeometryError("圆的半径必须为正")
    samples = int(params.get("samples", 121))
    points = [
        _point(cx + radius * math.cos(2 * math.pi * i / (samples - 1)),
               cy + radius * math.sin(2 * math.pi * i / (samples - 1)))
        for i in range(samples)
    ]
    return {
        "type": "geometry",
        "kind": "circle",
        "points": points,
        "edges": [{"from": i, "to": (i + 1) % len(points)} for i in range(len(points))],
        "labels": [
            {"text": str(params.get("label", "圆")), "x": cx, "y": cy + radius, "kind": "title"}
        ],
        "axes": _axes_of(points),
        "tool_version": TOOL_VERSION,
    }


def _angle(params: dict[str, Any]) -> dict[str, Any]:
    vertex = params.get("vertex") or {}
    try:
        vx = float(vertex["x"])
        vy = float(vertex["y"])
        angle = float(params.get("angle", 60))
        length = float(params.get("length", 4))
    except (KeyError, TypeError, ValueError) as exc:
        raise GeometryError("角需要 {vertex:{x,y}, angle, length}") from exc
    if not 0 < angle < 360:
        raise GeometryError("角的度数必须在 0~360 之间")
    base = math.radians(params.get("direction", 0))
    p1 = (vx + length * math.cos(base), vy + length * math.sin(base))
    p2 = (
        vx + length * math.cos(base + math.radians(angle)),
        vy + length * math.sin(base + math.radians(angle)),
    )
    coords = [_point(vx, vy), _point(*p1), _point(*p2)]
    return {
        "type": "geometry",
        "kind": "angle",
        "points": coords,
        "edges": [{"from": 0, "to": 1}, {"from": 0, "to": 2}],
        "labels": [
            {"text": f"{angle:g}°", "x": vx, "y": vy, "kind": "angle"},
            {"text": str(params.get("label", "∠")), "x": vx, "y": vy, "kind": "title"},
        ],
        "axes": _axes_of(coords),
        "tool_version": TOOL_VERSION,
    }


def _line(params: dict[str, Any]) -> dict[str, Any]:
    pts = _points_of(params, 2)
    (x1, y1), (x2, y2) = pts[0]["x"], pts[0]["y"], pts[1]["x"], pts[1]["y"]
    if x1 == x2:
        slope_text = "垂直于 x 轴"
    else:
        slope = (y2 - y1) / (x2 - x1)
        slope_text = f"k = {slope:.2f}"
    coords = [_point(x1, y1), _point(x2, y2)]
    return {
        "type": "geometry",
        "kind": "line",
        "points": coords,
        "edges": [{"from": 0, "to": 1}],
        "labels": [{"text": slope_text, "x": (x1 + x2) / 2, "y": (y1 + y2) / 2, "kind": "title"}],
        "axes": _axes_of(coords),
        "tool_version": TOOL_VERSION,
    }
