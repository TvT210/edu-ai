"""题图线稿结构分析（OpenCV，确定性）。

用途：有原图的题目做「原图叠加标注」时，把线稿里的主要几何（长直线、圆弧/圆、矩形物块）
提取成归一化坐标摘要给模型参考，避免模型凭空猜位置。坐标统一为 0~100（左上原点，x 向右，y 向下）。
"""

from __future__ import annotations

from typing import Any

TOOL_VERSION = "figure_vision@1.0.0"


def _round(v: float, nd: int = 1) -> float:
    return round(float(v), nd)


def analyze_line_art(data: bytes) -> dict[str, Any]:
    """提取线稿结构摘要；依赖缺失或解码失败时返回空结构（不抛异常）。"""

    try:
        import cv2
        import numpy as np
    except Exception:  # noqa: BLE001
        return {"available": False, "reason": "opencv 不可用", "summary": "", "lines": [], "circles": [], "rects": []}

    try:
        buf = np.frombuffer(data, dtype=np.uint8)
        gray = cv2.imdecode(buf, cv2.IMREAD_GRAYSCALE)
    except Exception as exc:  # noqa: BLE001
        return {"available": False, "reason": f"图像解码失败：{exc}", "summary": "", "lines": [], "circles": [], "rects": []}
    if gray is None:
        return {"available": False, "reason": "图像解码失败", "summary": "", "lines": [], "circles": [], "rects": []}

    h, w = gray.shape[:2]
    if w < 8 or h < 8:
        return {"available": False, "reason": "图像过小", "summary": "", "lines": [], "circles": [], "rects": []}

    # 深色线稿：二值化后让线条为白
    bw = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
    if float(bw.mean()) > 127:  # 背景偏黑（深色主题图）→ 反转
        bw = 255 - bw
    edges = cv2.Canny(gray, 50, 150)

    min_dim = min(w, h)
    lines: list[dict[str, Any]] = []
    try:
        raw_lines = cv2.HoughLinesP(
            edges, 1, np.pi / 180, threshold=max(25, int(min_dim * 0.06)),
            minLineLength=max(16, int(min_dim * 0.12)), maxLineGap=6,
        )
    except Exception:  # noqa: BLE001
        raw_lines = None
    seen: list[tuple[float, float, float, float, float]] = []
    if raw_lines is not None:
        candidates = []
        for row in raw_lines[:, 0, :]:
            x1, y1, x2, y2 = (float(v) for v in row)
            length = float(np.hypot(x2 - x1, y2 - y1))
            angle = float(np.degrees(np.arctan2(y2 - y1, x2 - x1)) % 180)
            candidates.append((length, angle, x1, y1, x2, y2))
        candidates.sort(key=lambda item: -item[0])
        for length, angle, x1, y1, x2, y2 in candidates:
            mx, my = (x1 + x2) / 2, (y1 + y2) / 2
            duplicate = False
            for plen, pangle, px1, py1, px2, py2 in seen:
                pangle_norm = pangle % 180
                ang_diff = min(abs(angle - pangle_norm), 180 - abs(angle - pangle_norm))
                pmx, pmy = (px1 + px2) / 2, (py1 + py2) / 2
                if ang_diff < 8 and np.hypot(mx - pmx, my - pmy) < min_dim * 0.06:
                    duplicate = True
                    break
            if duplicate:
                continue
            seen.append((length, angle, x1, y1, x2, y2))
            lines.append(
                {
                    "x1": _round(x1 / w * 100),
                    "y1": _round(y1 / h * 100),
                    "x2": _round(x2 / w * 100),
                    "y2": _round(y2 / h * 100),
                    "length_pct": _round(length / max(w, h) * 100),
                }
            )
            if len(lines) >= 10:
                break

    circles: list[dict[str, Any]] = []
    try:
        blur = cv2.GaussianBlur(gray, (5, 5), 0)
        raw_circles = cv2.HoughCircles(
            blur, cv2.HOUGH_GRADIENT, dp=1.2, minDist=max(20, min_dim // 4),
            param1=100, param2=28,
            minRadius=max(8, int(min_dim * 0.07)), maxRadius=int(max(w, h) * 0.5),
        )
    except Exception:  # noqa: BLE001
        raw_circles = None
    if raw_circles is not None:
        for row in raw_circles[0][:4]:
            cx, cy, r = (float(v) for v in row)
            circles.append(
                {
                    "cx": _round(cx / w * 100),
                    "cy": _round(cy / h * 100),
                    "rx": _round(r / w * 100),
                    "ry": _round(r / h * 100),
                }
            )

    rects: list[dict[str, Any]] = []
    try:
        contours, _ = cv2.findContours(bw, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    except Exception:  # noqa: BLE001
        contours = []
    area_total = float(w * h)
    rect_candidates = []
    for contour in contours or []:
        area = cv2.contourArea(contour)
        if area < area_total * 0.004 or area > area_total * 0.35:
            continue
        peri = cv2.arcLength(contour, True)
        approx = cv2.approxPolyDP(contour, 0.03 * peri, True)
        if len(approx) < 4:
            continue
        x, y, rw, rh = cv2.boundingRect(contour)
        if rw < min_dim * 0.05 or rh < min_dim * 0.05:
            continue
        # 排除近似圆形/椭圆轮廓（交给 circles）
        if 0.7 < rw / max(rh, 1) < 1.4 and area > 0.55 * rw * rh:
            continue
        rect_candidates.append((area, x, y, rw, rh))
    rect_candidates.sort(key=lambda item: -item[0])
    for area, x, y, rw, rh in rect_candidates[:5]:
        rects.append(
            {
                "x1": _round(x / w * 100),
                "y1": _round(y / h * 100),
                "x2": _round((x + rw) / w * 100),
                "y2": _round((y + rh) / h * 100),
            }
        )

    parts = [f"图像 {w}×{h}px；坐标系 0~100（x 向右、y 向下，左上角原点）"]
    if lines:
        parts.append("长直线：" + "；".join(f"({l['x1']},{l['y1']})→({l['x2']},{l['y2']})" for l in lines[:8]))
    if circles:
        parts.append("圆/弧：" + "；".join(f"圆心({c['cx']},{c['cy']}) 半径约({c['rx']},{c['ry']})" for c in circles))
    if rects:
        parts.append("矩形/物块：" + "；".join(f"({r['x1']},{r['y1']})-({r['x2']},{r['y2']})" for r in rects))
    if len(parts) == 1:
        parts.append("未检测到明显规则图元（可能是手绘/照片）")
    return {
        "available": True,
        "width": w,
        "height": h,
        "lines": lines,
        "circles": circles,
        "rects": rects,
        "summary": "；".join(parts),
    }
