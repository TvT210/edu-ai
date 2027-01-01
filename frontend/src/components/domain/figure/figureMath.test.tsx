import { describe, expect, it } from "vitest";

import {
  contentBBox,
  figureBox,
  fitToContent,
  formatTick,
  mathFromPixel,
  niceStep,
  niceTicks,
  panView,
  parseExpression,
  projectPoint,
  projectX,
  projectY,
  resampleWithParams,
  sampleExpression,
  substituteParams,
  tokenClass,
  toPolyline,
  viewFromAxes,
  zoomView,
  type FigureSpec,
  type FigureView,
} from "./figureMath";

const VIEW: FigureView = {
  x: { min: -10, max: 10 },
  y: { min: -10, max: 10 },
};

const SPEC: FigureSpec = {
  kind: "coordinate",
  axes: { x: { min: -10, max: 10 }, y: { min: -10, max: 10 } },
  functions: [
    { id: "f1", expr: "x**2 - 3*x + 2", label: "y = x^2 - 3x + 2", token: "primary" },
    { id: "f2", expr: "2*x + 1", label: "y = 2x + 1", token: "accent" },
  ],
  points: [{ id: "A", x: 1, y: 0, label: "A", token: "accent" }],
  segments: [{ id: "s1", from: [0, 0], to: [4, 0], label: "AB", token: "info" }],
  polygons: [{ id: "p1", points: [[0, 0], [4, 0], [0, 3]], label: "ABC", token: "warning" }],
  circles: [{ id: "c1", center: [0, 0], radius: 2, label: "⊙O", token: "danger" }],
};

describe("复合图坐标映射", () => {
  it("把 x/y 两端映射到画布边界", () => {
    const box = figureBox();
    expect(projectX(VIEW.x.min, VIEW.x, box)).toBeCloseTo(box.left, 6);
    expect(projectX(VIEW.x.max, VIEW.x, box)).toBeCloseTo(box.left + box.width, 6);
    expect(projectY(VIEW.y.max, VIEW.y, box)).toBeCloseTo(box.top, 6);
    expect(projectY(VIEW.y.min, VIEW.y, box)).toBeCloseTo(box.top + box.height, 6);
  });

  it("原点映射到 x 区间中点，y 按区间换算", () => {
    const box = figureBox();
    expect(projectX(0, VIEW.x, box)).toBeCloseTo(box.left + box.width / 2, 6);
    const origin = projectPoint([0, 0], VIEW, box);
    expect(origin.y).toBeCloseTo(box.top + box.height / 2, 6);
  });

  it("像素坐标能反算回数学坐标", () => {
    const box = figureBox();
    const pixel = projectPoint([3, -2], VIEW, box);
    const back = mathFromPixel(pixel.x, pixel.y, VIEW, box);
    expect(back.x).toBeCloseTo(3, 6);
    expect(back.y).toBeCloseTo(-2, 6);
  });

  it("折线路径以 M 开头", () => {
    const path = toPolyline(
      [
        [-10, 132],
        [0, 2],
        [10, 72],
      ],
      VIEW,
      figureBox(),
    );
    expect(path.startsWith("M")).toBe(true);
    expect(path).toContain("L");
  });
});

describe("刻度与坐标轴建议", () => {
  it("刻度间隔取 1/2/5 档", () => {
    expect(niceStep(20, 6)).toBe(5);
    expect(niceStep(20, 10)).toBe(2);
    expect(niceStep(1, 5)).toBeCloseTo(0.2, 6);
    expect(niceTicks({ min: -10, max: 10 }, 5)).toEqual([-10, -5, 0, 5, 10]);
  });

  it("刻度文字整数不带小数点", () => {
    expect(formatTick(5)).toBe("5");
    expect(formatTick(0.5)).toBe("0.5");
  });

  it("初始视窗取自坐标轴区间", () => {
    const view = viewFromAxes({ x: { min: -5, max: 5 }, y: { min: 0, max: 10 } });
    expect(view.x).toEqual({ min: -5, max: 5 });
    expect(view.y).toEqual({ min: 0, max: 10 });
  });

  it("适应窗口把视窗扩到刚好装下内容", () => {
    const bbox = contentBBox(SPEC);
    expect(bbox).not.toBeNull();
    const fitted = fitToContent(bbox, VIEW);
    expect(fitted.x.min).toBeLessThanOrEqual((bbox as { minX: number }).minX);
    expect(fitted.x.max).toBeGreaterThanOrEqual((bbox as { maxX: number }).maxX);
  });
});

describe("缩放与平移", () => {
  it("以光标为锚点缩放：锚点位置不变，区间变小", () => {
    const box = figureBox();
    const anchor = { x: 2, y: -1 };
    const before = projectPoint([anchor.x, anchor.y], VIEW, box);
    const zoomed = zoomView(VIEW, 0.5, anchor);
    const after = projectPoint([anchor.x, anchor.y], zoomed, box);
    expect(after.x).toBeCloseTo(before.x, 6);
    expect(after.y).toBeCloseTo(before.y, 6);
    expect(zoomed.x.max - zoomed.x.min).toBeCloseTo(10, 6);
  });

  it("平移按数学坐标整体移动", () => {
    const moved = panView(VIEW, 3, -2);
    expect(moved.x.min).toBe(-7);
    expect(moved.x.max).toBe(13);
    expect(moved.y.min).toBe(-12);
    expect(moved.y.max).toBe(8);
  });
});

describe("表达式与参数联动", () => {
  it("解析常见表达式", () => {
    const fn = parseExpression("x**2 - 3*x + 2");
    expect(fn).not.toBeNull();
    expect(fn?.(2)).toBeCloseTo(0, 9);
    expect(parseExpression("2*sin(x)")?.(0)).toBeCloseTo(0, 9);
    expect(parseExpression("x**")).toBeNull();
  });

  it("采样点按 x 升序", () => {
    const points = sampleExpression("x**2", -2, 2, 5);
    expect(points.length).toBe(5);
    expect(points[0][0]).toBe(-2);
    expect(points[4][0]).toBe(2);
  });

  it("参数代入后曲线跟着变", () => {
    const params = [{ name: "a", value: 1, min: 0.5, max: 3, step: 0.5 }];
    expect(substituteParams("a*x**2", params)).toBe("1*x**2");
    const before = resampleWithParams("a*x**2", params, -5, 5, 11);
    const after = resampleWithParams(
      "a*x**2",
      [{ ...params[0], value: 2 }],
      -5,
      5,
      11,
    );
    const at = (points: [number, number][]) =>
      points.find((point) => Math.abs(point[0] - 2) < 1e-6)?.[1];
    expect(at(before)).toBeCloseTo(4, 6);
    expect(at(after)).toBeCloseTo(8, 6);
  });
});

describe("语义色令牌", () => {
  it("只输出语义类名，不写死颜色", () => {
    expect(tokenClass("accent", "stroke")).toBe("stroke-accent");
    expect(tokenClass("primary", "fill")).toBe("fill-primary");
    expect(tokenClass("warning", "fill-soft")).toBe("fill-warning-soft");
    expect(tokenClass("muted", "fill-soft")).toBe("fill-muted");
    expect(tokenClass(undefined, "stroke")).toBe("stroke-primary");
  });
});
