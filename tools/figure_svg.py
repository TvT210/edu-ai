"""把 figure-spec@2.0 的算好的图渲染成静态 SVG（用于离线效果图 / 导出，与前端 FigureView 同口径）。

口径：
- 画布 760×460，可视区 left=58 / top=26 / width=676 / height=388；
- 数学坐标 y 向上，投影时翻转；
- 颜色取主题 mist 的语义令牌色（导出的静态图不依赖前端 CSS）。
"""

from __future__ import annotations

import html
import math
from typing import Any

FIGURE_WIDTH = 760
FIGURE_HEIGHT = 460
PAD_LEFT = 58
PAD_RIGHT = 26
PAD_TOP = 26
PAD_BOTTOM = 46
BOX = {
    "left": PAD_LEFT,
    "top": PAD_TOP,
    "width": FIGURE_WIDTH - PAD_LEFT - PAD_RIGHT,
    "height": FIGURE_HEIGHT - PAD_TOP - PAD_BOTTOM,
}

#: mist 主题的语义色（RGB 三元组，与 frontend globals.css 一致）
PALETTE = {
    "bg": "#f5f4ef",
    "surface": "#ffffff",
    "surface2": "#faf9f5",
    "line": "#e3e1d8",
    "line_strong": "#cdcabe",
    "fg": "#12312e",
    "muted": "#5a6b68",
    "primary": "#0f766e",
    "accent": "#be4e3a",
    "success": "#2f8f5b",
    "warning": "#a66a14",
    "danger": "#c2453c",
    "info": "#3b7ea1",
}
SOFT = {
    "primary": "#d6ece8",
    "accent": "#fae2dd",
    "success": "#ddf0e4",
    "warning": "#faecd0",
    "danger": "#fae0dd",
    "info": "#ddecf5",
    "muted": "#e7e6df",
}
FONT = "'Microsoft YaHei', 'PingFang SC', 'Noto Sans SC', sans-serif"


def _token(token: Any, soft: bool = False) -> str:
    name = str(token or "primary")
    if name not in PALETTE:
        name = "primary"
    if soft:
        return SOFT.get(name, PALETTE[name])
    return PALETTE[name]


def _num(value: Any, default: float = 0.0) -> float:
    try:
        out = float(value)
    except (TypeError, ValueError):
        return default
    return out if math.isfinite(out) else default


def _range(axes: dict[str, Any], key: str) -> tuple[float, float]:
    raw = (axes or {}).get(key) or {}
    low, high = _num(raw.get("min"), -10.0), _num(raw.get("max"), 10.0)
    if high <= low:
        high = low + 1.0
    return low, high


def _px(x: float, x_range: tuple[float, float]) -> float:
    return BOX["left"] + (x - x_range[0]) / (x_range[1] - x_range[0]) * BOX["width"]


def _py(y: float, y_range: tuple[float, float]) -> float:
    return BOX["top"] + (y_range[1] - y) / (y_range[1] - y_range[0]) * BOX["height"]


def _pt(point: list[float] | tuple[float, float], xr, yr) -> tuple[float, float]:
    return _px(_num(point[0]), xr), _py(_num(point[1]), yr)


def _fmt_tick(value: float) -> str:
    if abs(value - round(value)) < 1e-9:
        return str(int(round(value)))
    return f"{value:.2f}".rstrip("0").rstrip(".")


def _nice_step(span: float, count: int = 6) -> float:
    if span <= 0:
        return 1.0
    raw = span / count
    mag = 10 ** math.floor(math.log10(raw))
    norm = raw / mag
    factor = 1 if norm < 1.5 else 2 if norm < 3 else 5 if norm < 7 else 10
    return factor * mag


def _ticks(low: float, high: float, step: float) -> list[float]:
    if step <= 0 or high <= low:
        return []
    start = math.ceil((low - 1e-9) / step)
    end = math.floor((high + 1e-9) / step)
    return [round(i * step, 10) for i in range(start, end + 1)]


def _text(
    x: float,
    y: float,
    content: str,
    *,
    fill: str,
    size: int = 13,
    anchor: str = "start",
    halo: str | None = PALETTE["surface2"],
    weight: str = "400",
) -> str:
    esc = html.escape(str(content))
    halo_attr = (
        f' stroke="{halo}" stroke-width="3" paint-order="stroke" stroke-linejoin="round"'
        if halo
        else ""
    )
    return (
        f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size}" text-anchor="{anchor}" '
        f'fill="{fill}" font-weight="{weight}" font-family="{FONT}"{halo_attr}>{esc}</text>'
    )


def _annotation_offset(anchor: str | None) -> tuple[float, float, str]:
    table = {
        "nw": (-8, -6, "end"),
        "se": (8, 14, "start"),
        "sw": (-8, 14, "end"),
        "n": (0, -8, "middle"),
        "s": (0, 16, "middle"),
        "e": (10, 4, "start"),
        "w": (-10, 4, "end"),
    }
    return table.get(str(anchor or "ne"), (8, -6, "start"))


def _arrow_svg(
    frm: tuple[float, float],
    to: tuple[float, float],
    color: str,
    *,
    dashed: bool = False,
    width: float = 2.4,
) -> str:
    x1, y1 = frm
    x2, y2 = to
    dx, dy = x2 - x1, y2 - y1
    length = math.hypot(dx, dy) or 1.0
    ux, uy = dx / length, dy / length
    head_len = min(11.0, max(7.0, length * 0.32))
    half = head_len * 0.42
    bx, by = x2 - ux * head_len, y2 - uy * head_len
    # 垂直于箭头方向的单位向量
    px, py = -uy, ux
    p1 = (x2, y2)
    p2 = (bx + px * half, by + py * half)
    p3 = (bx - px * half, by - py * half)
    dash = ' stroke-dasharray="8 6"' if dashed else ""
    line = (
        f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{bx:.2f}" y2="{by:.2f}" '
        f'stroke="{color}" stroke-width="{width}" stroke-linecap="round"{dash}/>'
    )
    head = (
        f'<polygon points="{p1[0]:.2f},{p1[1]:.2f} {p2[0]:.2f},{p2[1]:.2f} '
        f'{p3[0]:.2f},{p3[1]:.2f}" fill="{color}" stroke="{color}" stroke-width="1"/>'
    )
    return line + head


def render_figure_svg(
    spec: dict[str, Any],
    computed: dict[str, Any] | None = None,
    *,
    width: int = FIGURE_WIDTH,
) -> str:
    """渲染一张图为 SVG 字符串。`computed` 缺省时只用 `spec` 的几何对象。"""

    spec = spec or {}
    computed = computed or {}
    axes = computed.get("axes") or spec.get("axes") or {}
    xr = _range(axes, "x")
    yr = _range(axes, "y")
    show_axes = axes.get("show", str(spec.get("kind") or "") != "diagram")
    grid = axes.get("grid", True) is not False
    kind = str(spec.get("kind") or computed.get("kind") or "")

    parts: list[str] = []
    parts.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {FIGURE_WIDTH} {FIGURE_HEIGHT}" '
        f'width="{width}" height="{width * FIGURE_HEIGHT / FIGURE_WIDTH:.0f}" role="img">'
    )
    parts.append(
        f'<rect x="0" y="0" width="{FIGURE_WIDTH}" height="{FIGURE_HEIGHT}" fill="{PALETTE["bg"]}"/>'
    )
    parts.append(
        f'<rect x="{BOX["left"] - 8}" y="{BOX["top"] - 8}" '
        f'width="{BOX["width"] + 16}" height="{BOX["height"] + 16}" rx="14" '
        f'fill="{PALETTE["surface"]}" stroke="{PALETTE["line"]}" stroke-width="1"/>'
    )

    # ---------- 坐标轴与网格 ----------
    if show_axes:
        x_step = _num((computed.get("ticks") or {}).get("x_step"), _nice_step(xr[1] - xr[0]))
        y_step = _num((computed.get("ticks") or {}).get("y_step"), _nice_step(yr[1] - yr[0], 5))
        xticks = _ticks(xr[0], xr[1], x_step)
        yticks = _ticks(yr[0], yr[1], y_step)
        if grid:
            for t in xticks:
                x = _px(t, xr)
                parts.append(
                    f'<line x1="{x:.2f}" y1="{BOX["top"]}" x2="{x:.2f}" '
                    f'y2="{BOX["top"] + BOX["height"]}" stroke="{PALETTE["line"]}" stroke-width="1" opacity="0.7"/>'
                )
            for t in yticks:
                y = _py(t, yr)
                parts.append(
                    f'<line x1="{BOX["left"]}" y1="{y:.2f}" x2="{BOX["left"] + BOX["width"]}" '
                    f'y2="{y:.2f}" stroke="{PALETTE["line"]}" stroke-width="1" opacity="0.7"/>'
                )
        zero_y = min(max(_py(0, yr), BOX["top"]), BOX["top"] + BOX["height"])
        zero_x = min(max(_px(0, xr), BOX["left"]), BOX["left"] + BOX["width"])
        parts.append(
            f'<line x1="{BOX["left"]}" y1="{zero_y:.2f}" x2="{BOX["left"] + BOX["width"]}" '
            f'y2="{zero_y:.2f}" stroke="{PALETTE["line_strong"]}" stroke-width="1.5"/>'
        )
        parts.append(
            f'<line x1="{zero_x:.2f}" y1="{BOX["top"]}" x2="{zero_x:.2f}" '
            f'y2="{BOX["top"] + BOX["height"]}" stroke="{PALETTE["line_strong"]}" stroke-width="1.5"/>'
        )
        for t in xticks:
            parts.append(
                _text(_px(t, xr), BOX["top"] + BOX["height"] + 20, _fmt_tick(t),
                      fill=PALETTE["muted"], size=12, anchor="middle", halo=None)
            )
        for t in yticks:
            parts.append(
                _text(BOX["left"] - 8, _py(t, yr) + 4, _fmt_tick(t),
                      fill=PALETTE["muted"], size=12, anchor="end", halo=None)
            )
        x_label = str(((axes.get("x") or {}).get("label")) or "x")
        y_label = str(((axes.get("y") or {}).get("label")) or "y")
        parts.append(_text(BOX["left"] + BOX["width"], zero_y - 6, x_label,
                           fill=PALETTE["fg"], size=13, anchor="end"))
        parts.append(_text(zero_x + 8, BOX["top"] + 14, y_label, fill=PALETTE["fg"], size=13))

    def collect(key: str) -> list[dict[str, Any]]:
        items = computed.get(key)
        if items is None:
            items = spec.get(key)
        return [item for item in (items or []) if isinstance(item, dict)]

    points = collect("points")
    segments = collect("segments")
    polygons = collect("polygons")
    circles = collect("circles")
    arrows = collect("arrows")
    ellipses = collect("ellipses")
    polylines = collect("polylines")
    fulcrums = collect("fulcrums")
    annotations = collect("annotations")
    marks = collect("marks")

    # ---------- 多边形 ----------
    for poly in polygons:
        verts = [v for v in (poly.get("points") or []) if isinstance(v, (list, tuple)) and len(v) >= 2]
        if len(verts) < 3:
            continue
        pts = " ".join(f"{_px(_num(v[0]), xr):.2f},{_py(_num(v[1]), yr):.2f}" for v in verts)
        parts.append(
            f'<polygon points="{pts}" fill="{_token(poly.get("token"), soft=True)}" '
            f'stroke="{_token(poly.get("token"))}" stroke-width="2" stroke-linejoin="round"/>'
        )
        label = str(poly.get("label") or "")
        if label:
            cx = sum(_px(_num(v[0]), xr) for v in verts) / len(verts)
            cy = sum(_py(_num(v[1]), yr) for v in verts) / len(verts)
            parts.append(_text(cx, cy + 4, label, fill=PALETTE["fg"], anchor="middle"))

    # ---------- 圆 ----------
    for circle in circles:
        center = circle.get("center") or [0, 0]
        cx, cy = _pt(center, xr, yr)
        radius = _num(circle.get("radius"), 0)
        rx = abs(_px(_num(center[0], 0) + radius, xr) - _px(_num(center[0], 0), xr))
        ry = abs(_py(_num(center[1], 0) + radius, yr) - _py(_num(center[1], 0), yr))
        if rx <= 0 or ry <= 0:
            continue
        style = str(circle.get("style") or "solid")
        dash = ' stroke-dasharray="8 6"' if style == "dashed" else ""
        parts.append(
            f'<ellipse cx="{cx:.2f}" cy="{cy:.2f}" rx="{rx:.2f}" ry="{ry:.2f}" '
            f'fill="{_token(circle.get("token"), soft=True)}" fill-opacity="0.55" '
            f'stroke="{_token(circle.get("token"))}" stroke-width="2"{dash}/>'
        )
        label = str(circle.get("label") or "")
        if label:
            lx = min(cx + rx + 6, BOX["left"] + BOX["width"] - 6)
            anchor = "end" if cx + rx + 6 > BOX["left"] + BOX["width"] - 90 else "start"
            parts.append(_text(lx, cy + 4, label, fill=_token(circle.get("token")), anchor=anchor))

    # ---------- 椭圆 ----------
    for ellipse in ellipses:
        center = ellipse.get("center") or [0, 0]
        cx, cy = _pt(center, xr, yr)
        rx_val = _num(ellipse.get("rx"), 0)
        ry_val = _num(ellipse.get("ry"), 0)
        rx = abs(_px(_num(center[0], 0) + rx_val, xr) - _px(_num(center[0], 0), xr))
        ry = abs(_py(_num(center[1], 0) + ry_val, yr) - _py(_num(center[1], 0), yr))
        if rx <= 0 or ry <= 0:
            continue
        rotation = _num(ellipse.get("rotation"), 0.0)
        style = str(ellipse.get("style") or "dashed")
        dash = ' stroke-dasharray="9 6"' if style == "dashed" else ""
        transform = f' transform="rotate({-rotation:.2f} {cx:.2f} {cy:.2f})"' if rotation else ""
        parts.append(
            f'<ellipse cx="{cx:.2f}" cy="{cy:.2f}" rx="{rx:.2f}" ry="{ry:.2f}" '
            f'fill="{_token(ellipse.get("token"), soft=True)}" fill-opacity="0.28" '
            f'stroke="{_token(ellipse.get("token"))}" stroke-width="2"{dash}{transform}/>'
        )
        label = str(ellipse.get("label") or "")
        if label:
            rot_rad = math.radians(rotation)
            half_w = sum(13.0 if ord(ch) > 127 else 7.5 for ch in label) / 2
            raw_x = cx + (rx * 0.0 - rx * math.sin(rot_rad))
            ly = cy + ry + 16 + rx * (1 - math.cos(rot_rad))
            lx = min(max(raw_x, BOX["left"] + half_w + 2), BOX["left"] + BOX["width"] - half_w - 2)
            ly = min(ly, BOX["top"] + BOX["height"] - 4)
            parts.append(_text(lx, ly, label, fill=_token(ellipse.get("token")), anchor="middle"))

    # ---------- 线段 ----------
    for segment in segments:
        a = segment.get("from") or [0, 0]
        b = segment.get("to") or [0, 0]
        x1, y1 = _pt(a, xr, yr)
        x2, y2 = _pt(b, xr, yr)
        dashed = str(segment.get("style") or "solid") == "dashed"
        dash = ' stroke-dasharray="8 6"' if dashed else ""
        parts.append(
            f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" '
            f'stroke="{_token(segment.get("token"))}" stroke-width="2.5" '
            f'stroke-linecap="round"{dash}/>'
        )
        label = str(segment.get("label") or "")
        if label:
            parts.append(_text((x1 + x2) / 2, (y1 + y2) / 2 - 7, label,
                               fill=PALETTE["fg"], anchor="middle"))

    # ---------- 折线 ----------
    for polyline in polylines:
        verts = [v for v in (polyline.get("points") or []) if isinstance(v, (list, tuple)) and len(v) >= 2]
        if len(verts) < 2:
            continue
        pts = " ".join(f"{_px(_num(v[0]), xr):.2f},{_py(_num(v[1]), yr):.2f}" for v in verts)
        dashed = str(polyline.get("style") or "solid") == "dashed"
        dash = ' stroke-dasharray="8 6"' if dashed else ""
        tag = "polygon" if polyline.get("closed") else "polyline"
        fill = _token(polyline.get("token"), soft=True) if polyline.get("closed") else "none"
        parts.append(
            f'<{tag} points="{pts}" fill="{fill}" stroke="{_token(polyline.get("token"))}" '
            f'stroke-width="2.4" stroke-linejoin="round" stroke-linecap="round"{dash}/>'
        )
        label = str(polyline.get("label") or "")
        if label:
            xs = [_px(_num(v[0]), xr) for v in verts]
            ys = [_py(_num(v[1]), yr) for v in verts]
            parts.append(
                _text((min(xs) + max(xs)) / 2, min(ys) - 8, label,
                      fill=_token(polyline.get("token")), anchor="middle")
            )

    # ---------- 支点 ----------
    for fulcrum in fulcrums:
        at = fulcrum.get("at") or [0, 0]
        size = _num(fulcrum.get("size"), 0.8) or 0.8
        ax, ay = _pt(at, xr, yr)
        left = (_px(_num(at[0]) - size * 0.6, xr), _py(_num(at[1]) - size, yr))
        right = (_px(_num(at[0]) + size * 0.6, xr), _py(_num(at[1]) - size, yr))
        color = _token(fulcrum.get("token"))
        parts.append(
            f'<polygon points="{ax:.2f},{ay:.2f} {left[0]:.2f},{left[1]:.2f} {right[0]:.2f},{right[1]:.2f}" '
            f'fill="{PALETTE["surface"]}" stroke="{color}" stroke-width="2.2" stroke-linejoin="round"/>'
        )
        label = str(fulcrum.get("label") or "")
        if label:
            parts.append(_text(right[0] + 6, right[1] + 4, label, fill=color, anchor="start"))

    # ---------- 箭头 ----------
    for arrow in arrows:
        frm = arrow.get("from") or [0, 0]
        to = arrow.get("to") or [0, 0]
        p1 = _pt(frm, xr, yr)
        p2 = _pt(to, xr, yr)
        color = _token(arrow.get("token"))
        parts.append(
            _arrow_svg(p1, p2, color, dashed=str(arrow.get("style") or "solid") == "dashed")
        )
        label = str(arrow.get("label") or "")
        if label:
            mx, my = (p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2
            parts.append(_text(mx, my - 8, label, fill=color, anchor="middle"))

    # ---------- 函数曲线 ----------
    functions = computed.get("functions") or []
    for fn in functions:
        if fn.get("visible") is False:
            continue
        pts = fn.get("points") or []
        if len(pts) < 2:
            continue
        d = " ".join(
            ("M" if i == 0 else "L") + f"{_px(_num(p[0]), xr):.2f},{_py(_num(p[1]), yr):.2f}"
            for i, p in enumerate(pts)
        )
        dash = ' stroke-dasharray="8 6"' if fn.get("style") == "dashed" else ""
        parts.append(
            f'<path d="{d}" fill="none" stroke="{_token(fn.get("token"))}" '
            f'stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"{dash}/>'
        )
    for fn in functions:
        for zero in fn.get("zeros") or []:
            if isinstance(zero, (list, tuple)) and len(zero) >= 2:
                zx, zy = _pt(zero, xr, yr)
                parts.append(
                    f'<circle cx="{zx:.2f}" cy="{zy:.2f}" r="4" fill="{PALETTE["warning"]}"/>'
                )
    for hit in computed.get("intersections") or []:
        hx, hy = _pt([_num(hit.get("x")), _num(hit.get("y"))], xr, yr)
        parts.append(
            f'<rect x="{hx - 3:.2f}" y="{hy - 3:.2f}" width="6" height="6" fill="{PALETTE["accent"]}"/>'
        )

    # ---------- 直角标记 ----------
    for mark in marks:
        x, y = _num(mark.get("x")), _num(mark.get("y"))
        size = _num(mark.get("size"), 0.4) or 0.4
        corner = _pt([x, y], xr, yr)
        right = _pt([x + size, y], xr, yr)
        down = _pt([x, y - size], xr, yr)
        parts.append(
            f'<path d="M{right[0]:.2f},{right[1]:.2f} L{right[0]:.2f},{down[1]:.2f} '
            f'L{down[0]:.2f},{down[1]:.2f}" fill="none" stroke="{PALETTE["fg"]}" stroke-width="1.5"/>'
        )

    # ---------- 点 ----------
    for point in points:
        px_, py_ = _pt([_num(point.get("x")), _num(point.get("y"))], xr, yr)
        color = _token(point.get("token", "accent"))
        parts.append(
            f'<circle cx="{px_:.2f}" cy="{py_:.2f}" r="4.5" fill="{color}" '
            f'stroke="{PALETTE["surface"]}" stroke-width="1.5"/>'
        )
        label = str(point.get("label") or point.get("id") or "")
        if label:
            parts.append(_text(px_ + 8, py_ - 6, label, fill=PALETTE["fg"], anchor="start"))

    # ---------- 文字标注 ----------
    for annotation in annotations:
        px_, py_ = _pt([_num(annotation.get("x")), _num(annotation.get("y"))], xr, yr)
        dx, dy, anchor = _annotation_offset(annotation.get("anchor"))
        text = str(annotation.get("text") or "")
        tx, ty = px_ + dx, py_ + dy
        # 估算文本宽度（中文按 13px，英文数字按 7.5px），把标注夹在画布内避免被裁切
        width = sum(13.0 if ord(ch) > 127 else 7.5 for ch in text)
        box_left, box_right = BOX["left"] + 2, BOX["left"] + BOX["width"] - 2
        if anchor == "start":
            tx = min(tx, box_right - width)
            tx = max(tx, box_left)
        elif anchor == "end":
            tx = max(tx, box_left + width)
            tx = min(tx, box_right)
        else:
            tx = min(max(tx, box_left + width / 2), box_right - width / 2)
        ty = min(max(ty, BOX["top"] + 14), BOX["top"] + BOX["height"] - 4)
        parts.append(
            _text(tx, ty, text, fill=_token(annotation.get("token", "muted")), anchor=anchor)
        )

    parts.append("</svg>")
    return "".join(parts)


def render_overlay_svg(
    image_data_uri: str,
    image_width: int,
    image_height: int,
    layer: dict[str, Any],
    *,
    width: int = 460,
) -> str:
    """在原图上叠加标注层（坐标 0~100，左上原点、y 向下）。

    ``layer``：``notes[]``（文字）、``arrows[]``（from→to 箭头）、``marks[]``（圆圈高亮 + 标签），
    可来自 ``/questions/{id}/explain`` 返回的 ``figure.overlay``。
    """

    src_w = max(int(image_width or 1), 1)
    src_h = max(int(image_height or 1), 1)
    height = round(width * src_h / src_w)

    def px(x: float) -> float:
        return float(x) / 100.0 * width

    def py(y: float) -> float:
        return float(y) / 100.0 * height

    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}" role="img">',
        f'<image href="{image_data_uri}" x="0" y="0" width="{width}" height="{height}" '
        f'preserveAspectRatio="xMidYMid meet"/>',
    ]

    for mark in layer.get("marks") or []:
        cx, cy = px(_num(mark.get("x"), 50)), py(_num(mark.get("y"), 50))
        r = max(_num(mark.get("r"), 5), 1.0) / 100.0 * min(width, height)
        color = _token(mark.get("token", "warning"))
        parts.append(
            f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{r:.2f}" fill="none" stroke="{color}" '
            f'stroke-width="2.4" stroke-dasharray="5 3"/>'
        )
        label = str(mark.get("label") or "")
        if label:
            parts.append(_text(cx + r + 3, cy - r - 2, label, fill=color, size=13, anchor="start"))

    for arrow in layer.get("arrows") or []:
        frm = arrow.get("from") or [50, 50]
        to = arrow.get("to") or [60, 50]
        color = _token(arrow.get("token", "danger"))
        parts.append(_arrow_svg((px(_num(frm[0])), py(_num(frm[1]))), (px(_num(to[0])), py(_num(to[1]))), color))
        label = str(arrow.get("label") or "")
        if label:
            mx = (px(_num(frm[0])) + px(_num(to[0]))) / 2
            my = (py(_num(frm[1])) + py(_num(to[1]))) / 2
            parts.append(_text(mx + 6, my - 4, label, fill=color, size=13, anchor="start"))

    for note in layer.get("notes") or []:
        text = str(note.get("text") or "")
        if not text:
            continue
        tx, ty = px(_num(note.get("x"), 50)), py(_num(note.get("y"), 50))
        dx, dy, anchor = _annotation_offset(note.get("anchor"))
        approx = sum(13.0 if ord(ch) > 127 else 7.0 for ch in text)
        if anchor == "start":
            tx = min(tx + dx, width - approx - 2)
            tx = max(tx, 2)
        elif anchor == "end":
            tx = max(tx + dx, approx + 2)
            tx = min(tx, width - 2)
        else:
            tx = min(max(tx + dx, approx / 2 + 2), width - approx / 2 - 2)
        ty = min(max(ty + dy, 14), height - 6)
        parts.append(_text(tx, ty, text, fill=_token(note.get("token", "muted")), size=13, anchor=anchor, halo=PALETTE["surface"]))

    parts.append("</svg>")
    return "".join(parts)
