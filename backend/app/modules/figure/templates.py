"""理科题图的确定性构图模板（「重塑构图」核心）。

思路：模型只负责讲解与少量说明文字，**几何构图交给模板引擎**——按题型选择经典场景，
用参数化几何精确画出原题结构（半圆弧真正只画半圆、弹簧用折线、相切关系准确），
避免模型自由发挥画出与原题差异很大的示意图。

每个模板返回 figure-spec@2.0 的 ``kind=diagram`` 规格（数学坐标，y 向上）。
"""

from __future__ import annotations

import math
from typing import Any, Callable

TOOL_VERSION = "figure_templates@1.0.0"

Point = list[float]


# ---------- 基础图元构造 ----------

def _seg(id: str, a: Point, b: Point, label: str = "", token: str = "info", style: str = "solid") -> dict[str, Any]:
    return {"id": id, "from": [round(a[0], 3), round(a[1], 3)], "to": [round(b[0], 3), round(b[1], 3)],
            "label": label, "token": token, "style": style}


def _arrow(id: str, a: Point, b: Point, label: str = "", token: str = "danger", style: str = "solid") -> dict[str, Any]:
    return {"id": id, "from": [round(a[0], 3), round(a[1], 3)], "to": [round(b[0], 3), round(b[1], 3)],
            "label": label, "token": token, "style": style}


def _poly(id: str, pts: list[Point], label: str = "", token: str = "warning") -> dict[str, Any]:
    return {"id": id, "points": [[round(x, 3), round(y, 3)] for x, y in pts], "label": label, "token": token}


def _polyline(id: str, pts: list[Point], label: str = "", token: str = "primary", style: str = "solid", closed: bool = False) -> dict[str, Any]:
    return {"id": id, "points": [[round(x, 3), round(y, 3)] for x, y in pts], "closed": closed,
            "label": label, "token": token, "style": style}


def _circle(id: str, center: Point, radius: float, label: str = "", token: str = "info", style: str = "solid") -> dict[str, Any]:
    return {"id": id, "center": [round(center[0], 3), round(center[1], 3)], "radius": round(radius, 3),
            "label": label, "token": token, "style": style}


def _ellipse(id: str, center: Point, rx: float, ry: float, rotation: float = 0.0, label: str = "", token: str = "accent", style: str = "dashed") -> dict[str, Any]:
    return {"id": id, "center": [round(center[0], 3), round(center[1], 3)], "rx": round(rx, 3), "ry": round(ry, 3),
            "rotation": rotation, "label": label, "token": token, "style": style}


def _note(id: str, text: str, x: float, y: float, anchor: str = "w", token: str = "muted") -> dict[str, Any]:
    return {"id": id, "text": text, "x": round(x, 3), "y": round(y, 3), "anchor": anchor, "token": token}


def _arc(cx: float, cy: float, r: float, start_deg: float, end_deg: float, n: int = 36) -> list[Point]:
    """数学坐标下的圆弧采样点（角度逆时针，0° 指向 +x）。"""

    pts: list[Point] = []
    for i in range(n + 1):
        ang = math.radians(start_deg + (end_deg - start_deg) * i / n)
        pts.append([cx + r * math.cos(ang), cy + r * math.sin(ang)])
    return pts


def _spring(a: Point, b: Point, coils: int = 7, amp: float = 0.26) -> list[Point]:
    """沿 a→b 的锯齿弹簧折线（两端各留一小段直线）。"""

    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    length = math.hypot(dx, dy) or 1.0
    ux, uy = dx / length, dy / length
    px, py = -uy, ux
    lead = min(0.35, length * 0.08)
    body = length - 2 * lead
    pts: list[Point] = [[ax, ay]]
    start_x, start_y = ax + ux * lead, ay + uy * lead
    pts.append([start_x, start_y])
    n = coils * 2
    for i in range(1, n):
        t = i / n
        sign = 1 if i % 2 else -1
        pts.append([start_x + ux * body * t + px * amp * sign, start_y + uy * body * t + py * amp * sign])
    pts.append([start_x + ux * body, start_y + uy * body])
    pts.append([bx, by])
    return pts


def _spec(title: str, **parts: Any) -> dict[str, Any]:
    spec: dict[str, Any] = {"kind": "diagram", "title": title}
    for key, value in parts.items():
        if value:
            spec[key] = value
    return spec


# ---------- 模板：弹簧 + 半圆轨道 ----------

def spring_semicircle() -> dict[str, Any]:
    """水平轨道 AB + 弹簧 + 物块 + 竖直面内右侧半圆轨道 BC（B 为最低点，C 为最高点）。"""

    R = 1.5
    x_wall, x_block_l, x_block_r = -6.4, -3.1, -2.1
    segments = [
        _seg("track", [x_wall, 0.0], [0.0, 0.0], token="primary"),
        _seg("wall", [x_wall, 0.0], [x_wall, 2.0], token="primary"),
    ]
    # 墙面剖面线
    for i in range(4):
        y = 0.25 + i * 0.42
        segments.append(_seg(f"hatch{i}", [x_wall, y], [x_wall - 0.32, y + 0.3], token="muted"))
    polylines = [
        _polyline("spring", _spring([x_wall, 0.28], [x_block_l, 0.28], coils=6, amp=0.24), token="warning"),
        # 右半圆：从 B(-90°) 经右侧到 C(+90°)
        _polyline("arcBC", _arc(0.0, R, R, -90.0, 90.0, 40), token="primary"),
    ]
    polygons = [
        _poly("block", [[x_block_l, 0.0], [x_block_r, 0.0], [x_block_r, 0.95], [x_block_l, 0.95]], token="accent"),
    ]
    segments.append(_seg("diameterBC", [0.0, 0.0], [0.0, 2 * R], token="muted", style="dashed"))
    arrows = [
        _arrow("mgAtC", [0.0, 2 * R], [0.0, 2 * R - 0.6], label="mg", token="danger"),
        _arrow("vAtC", [0.0, 2 * R], [0.72, 2 * R], label="v_C", token="success"),
    ]
    annotations = [
        _note("lblM", "m", -2.6, 0.45, "n", "accent"),
        _note("lblA", "A", -2.6, -0.05, "s", "primary"),
        _note("lblB", "B", 0.18, -0.05, "s", "primary"),
        _note("lblC", "C", -0.14, 2 * R + 0.06, "w", "primary"),
        _note("lblO", "O", 0.14, R - 0.04, "e", "muted"),
        _note("noteCrit", "恰好到达 C：N = 0，mg = mv_C²/R", -4.8, 3.2, "e", "info"),
        _note("noteEnergy", "E_p = ½mv_C² + mg·2R", -4.6, -0.85, "e", "muted"),
    ]
    return _spec(
        "弹簧 + 半圆轨道示意图",
        segments=segments,
        polylines=polylines,
        polygons=polygons,
        arrows=arrows,
        annotations=annotations,
    )


# ---------- 模板：水平传送带 ----------

def conveyor_belt() -> dict[str, Any]:
    circles = [
        _circle("rollerL", [-3.2, 0.75], 0.55, token="muted"),
        _circle("rollerR", [3.2, 0.75], 0.55, token="muted"),
    ]
    segments = [
        _seg("beltTop", [-3.2, 1.30], [3.2, 1.30], token="primary"),
        _seg("beltBottom", [-3.2, 0.20], [3.2, 0.20], token="primary"),
    ]
    polygons = [
        _poly("block", [[-2.0, 1.30], [-0.7, 1.30], [-0.7, 2.25], [-2.0, 2.25]], token="info"),
    ]
    arrows = [
        _arrow("friction", [-0.7, 1.78], [0.55, 1.78], label="f = μmg", token="danger"),
        _arrow("beltV", [0.9, 0.75], [2.8, 0.75], label="v（传送带）", token="success"),
    ]
    annotations = [
        _note("lblBlock", "m", -1.35, 1.78, "n", "info"),
        _note("note1", "刚放上：v₀ = 0，相对带向左滑", -3.4, 2.95, "e", "muted"),
        _note("note2", "与带同速后：摩擦力为零", 0.7, 2.95, "e", "muted"),
        _note("note3", "加速阶段：a = μg，t = v/(μg)", -1.8, -0.55, "e", "muted"),
    ]
    return _spec("水平传送带示意图", circles=circles, segments=segments, polygons=polygons, arrows=arrows, annotations=annotations)


# ---------- 模板：空间站变轨 ----------

def orbit_transfer() -> dict[str, Any]:
    circles = [
        _circle("earth", [0.0, 0.0], 1.0, token="info"),
        _circle("orbitOld", [0.0, 0.0], 3.2, token="primary"),
    ]
    ellipses = [
        _ellipse("orbitNew", [0.0, 0.35], 3.4, 2.85, 0.0, token="accent", style="dashed"),
    ]
    arrows = [
        _arrow("v0", [0.0, 3.2], [1.05, 3.2], label="v₀", token="success"),
        _arrow("vr", [0.0, 3.2], [0.0, 4.45], label="vᵣ", token="danger"),
        _arrow("jet", [0.0, 3.2], [0.0, 2.35], label="喷气", token="warning", style="dashed"),
    ]
    annotations = [
        _note("lblEarth", "地球", 0.0, -0.15, "s", "info"),
        _note("lblP", "P", 0.16, 3.42, "e", "primary"),
        _note("lblOld", "原轨道", 3.4, 0.15, "e", "primary"),
        _note("lblNew", "变轨后轨道（a > r）", 0.4, -3.1, "n", "accent"),
        _note("noteA", "P 点：a = GM/r² 不变", -4.7, 4.3, "e", "muted"),
        _note("noteT", "半长轴变大 → 周期 T 变大", 3.9, 4.25, "e", "muted"),
    ]
    return _spec("空间站变轨示意图", circles=circles, ellipses=ellipses, arrows=arrows, annotations=annotations)


# ---------- 模板：竖直上抛（阻力 f=kv） ----------

def vertical_throw() -> dict[str, Any]:
    segments = [
        _seg("path", [0.0, -1.3], [0.0, 3.6], token="muted", style="dashed"),
    ]
    circles = [
        _circle("ballStart", [0.0, -1.3], 0.26, token="accent"),
        _circle("ballMid", [0.0, 1.1], 0.26, token="accent"),
        _circle("ballTop", [0.0, 3.6], 0.26, token="primary"),
    ]
    arrows = [
        _arrow("upNet", [-0.55, 2.3], [-0.55, 1.3], label="上升：mg + f", token="danger"),
        _arrow("downNet", [0.55, 2.3], [0.55, 1.3], label="下降：mg − f", token="success"),
    ]
    annotations = [
        _note("lblTop", "最高点：v = 0", 0.38, 3.62, "e", "primary"),
        _note("lblStart", "抛出点", 0.38, -1.3, "e", "muted"),
        _note("noteUp", "上升：a上 = g + kv/m（更大）", -0.75, 2.95, "w", "danger"),
        _note("noteDown", "下降：a下 = g − kv/m（更小）", 0.75, 2.95, "e", "success"),
        _note("noteTime", "上升时间 < 下降时间", -0.75, 0.35, "w", "muted"),
    ]
    return _spec("竖直上抛受力示意图", segments=segments, circles=circles, arrows=arrows, annotations=annotations)


# ---------- 模板：易拉罐温度计 ----------

def can_thermometer() -> dict[str, Any]:
    polygons = [
        _poly("can", [[-3.6, -1.4], [-1.8, -1.4], [-1.8, 1.4], [-3.6, 1.4]], token="muted"),
        _poly("oil", [[0.2, -0.16], [0.55, -0.16], [0.55, 0.16], [0.2, 0.16]], token="danger"),
    ]
    segments = [
        _seg("tubeTop", [-1.8, 0.16], [3.2, 0.16], token="primary"),
        _seg("tubeBottom", [-1.8, -0.16], [3.2, -0.16], token="primary"),
    ]
    arrows = [
        _arrow("xAxis", [-1.8, -0.85], [0.55, -0.85], label="x（油柱离罐口）", token="info"),
    ]
    annotations = [
        _note("lblCan", "铝罐 V₀ = 330 cm³", -2.7, 0.0, "n", "muted"),
        _note("lblMouth", "罐口", -1.85, 0.42, "e", "primary"),
        _note("lblTube", "薄吸管（总长 20 cm，S = 0.5 cm²）", -0.9, -0.55, "w", "primary"),
        _note("noteHot", "油柱到最外端 x = 20 cm：T_max ≈ 31.5 ℃", 0.85, 1.05, "e", "warning"),
        _note("noteCold", "油柱在罐口 x = 0：T_min ≈ 22.5 ℃", 0.85, -1.25, "e", "muted"),
    ]
    return _spec("易拉罐温度计示意图", polygons=polygons, segments=segments, arrows=arrows, annotations=annotations)


# ---------- 模板：杠杆 ----------

def lever() -> dict[str, Any]:
    segments = [
        _seg("bar", [-3.6, 2.0], [3.6, 2.0], token="primary"),
        _seg("arm1", [0.0, 1.55], [3.3, 1.55], token="info", style="dashed"),
        _seg("arm2", [0.0, 1.55], [-2.8, 1.55], token="info", style="dashed"),
    ]
    fulcrums = [{"id": "fulcrum", "at": [0.0, 2.0], "size": 0.95, "token": "primary", "label": ""}]
    arrows = [
        _arrow("F1", [3.3, 2.0], [3.3, 0.85], label="F₁", token="danger"),
        _arrow("F2", [-2.8, 2.0], [-2.8, 0.85], label="F₂", token="info"),
    ]
    marks = [
        {"id": "ra1", "x": 3.3, "y": 1.55, "kind": "right_angle", "size": 0.28},
        {"id": "ra2", "x": -2.8, "y": 1.55, "kind": "right_angle", "size": 0.28},
    ]
    annotations = [
        _note("lblO", "支点 O", -0.25, 1.05, "n", "primary"),
        _note("lblL1", "l₁（动力臂）", 1.6, 1.25, "n", "info"),
        _note("lblL2", "l₂（阻力臂）", -1.6, 1.25, "n", "info"),
        _note("noteBalance", "平衡条件：F₁l₁ = F₂l₂", -3.4, 2.65, "e", "muted"),
    ]
    return _spec("杠杆示意图", segments=segments, fulcrums=fulcrums, arrows=arrows, marks=marks, annotations=annotations)


# ---------- 模板：斜面 ----------

def inclined_plane() -> dict[str, Any]:
    angle = math.atan2(2.4, 7.0)
    ux, uy = math.cos(angle), math.sin(angle)
    nx, ny = -uy, ux
    # 斜面上物块中心（沿斜面 55% 处再沿法向抬 0.32）
    bx0, by0 = -4.0 + 0.55 * 7.0, 0.55 * 2.4
    cx, cy = bx0 + nx * 0.34, by0 + ny * 0.34
    w, h = 0.55, 0.34
    corners = [
        [cx - ux * w - nx * h, cy - uy * w - ny * h],
        [cx + ux * w - nx * h, cy + uy * w - ny * h],
        [cx + ux * w + nx * h, cy + uy * w + ny * h],
        [cx - ux * w + nx * h, cy - uy * w + ny * h],
    ]
    polygons = [
        _poly("slope", [[-4.0, 0.0], [3.0, 0.0], [3.0, 2.4]], token="info"),
        _poly("block", corners, token="accent"),
    ]
    arrows = [
        _arrow("gravity", [cx, cy], [cx, cy - 0.85], label="mg", token="danger"),
        _arrow("normal", [cx + nx * 0.34, cy + ny * 0.34], [cx + nx * 1.05, cy + ny * 1.05], label="N", token="primary"),
    ]
    annotations = [
        _note("lblTheta", "θ", 2.05, 0.28, "w", "muted"),
        _note("noteA", "沿斜面：mg sinθ = ma → a = g sinθ", -4.1, 2.95, "e", "muted"),
        _note("noteN", "垂直斜面：N = mg cosθ", 1.5, 2.95, "e", "primary"),
    ]
    return _spec("斜面受力示意图", polygons=polygons, arrows=arrows, annotations=annotations)


TEMPLATES: dict[str, Callable[[], dict[str, Any]]] = {
    "spring_semicircle": spring_semicircle,
    "conveyor_belt": conveyor_belt,
    "orbit_transfer": orbit_transfer,
    "vertical_throw": vertical_throw,
    "can_thermometer": can_thermometer,
    "lever": lever,
    "inclined_plane": inclined_plane,
}


def select_template(stem: str) -> str | None:
    """按题干关键词选择最匹配的经典构图模板；匹配不到返回 None（交给模型兜底）。"""

    text = stem or ""
    if "弹簧" in text and ("半圆" in text or "圆弧" in text):
        return "spring_semicircle"
    if "传送带" in text:
        return "conveyor_belt"
    if "变轨" in text or ("椭圆" in text and "半长轴" in text and ("轨道" in text or "空间站" in text or "卫星" in text)):
        return "orbit_transfer"
    if "上抛" in text or "竖直向上抛出" in text:
        return "vertical_throw"
    if "易拉罐" in text or ("吸管" in text and "油柱" in text):
        return "can_thermometer"
    if "杠杆" in text and ("力臂" in text or "支点" in text):
        return "lever"
    if "斜面" in text and any(word in text for word in ("物块", "滑块", "小物体", "木板", "小滑块")):
        return "inclined_plane"
    return None


def build_template(name: str) -> dict[str, Any]:
    builder = TEMPLATES.get(name)
    if builder is None:
        raise KeyError(name)
    return builder()
