import { describe, expect, it } from "vitest";

import {
  buildGraphRequest,
  clampToBox,
  niceTicks,
  plotBox,
  projectPoint,
  projectX,
  projectY,
  toPolyline,
  withParamValue,
  type GraphAxes,
} from "./graphMath";

/** 与后端 function_graph 一致的一组坐标区间。 */
const AXES: GraphAxes = {
  x: { min: -10, max: 10 },
  y: { min: -1, max: 12 },
};

describe("函数图坐标映射", () => {
  it("把 x 轴两端映射到左右边界、y 轴两端映射到上下边界", () => {
    const box = plotBox();
    expect(projectX(AXES.x.min, AXES.x, box)).toBeCloseTo(box.left, 6);
    expect(projectX(AXES.x.max, AXES.x, box)).toBeCloseTo(box.left + box.width, 6);
    expect(projectY(AXES.y.max, AXES.y, box)).toBeCloseTo(box.top, 6);
    expect(projectY(AXES.y.min, AXES.y, box)).toBeCloseTo(box.top + box.height, 6);
  });

  it("原点映射到画布中部（x=0 在 x 区间中点、y=0 按 y 区间换算）", () => {
    const box = plotBox();
    expect(projectX(0, AXES.x, box)).toBeCloseTo(box.left + box.width / 2, 6);
    const zeroY = projectY(0, AXES.y, box);
    expect(zeroY).toBeGreaterThan(box.top);
    expect(zeroY).toBeLessThan(box.top + box.height);
  });

  it("抛物线采样点全部落在可视区内", () => {
    const box = plotBox();
    const points: [number, number][] = [];
    for (let i = 0; i <= 40; i += 1) {
      const x = -10 + (i / 40) * 20;
      points.push([x, x * x - 3 * x + 2]);
    }
    // 服务端的 y 轴区间就是按采样点算出来的，这里照同样的方式取
    const ys = points.map((point) => point[1]);
    const axes: GraphAxes = {
      x: { min: -10, max: 10 },
      y: { min: Math.min(...ys), max: Math.max(...ys) },
    };
    for (const point of points) {
      const p = projectPoint(point, axes, box);
      expect(p.x).toBeGreaterThanOrEqual(box.left - 0.001);
      expect(p.x).toBeLessThanOrEqual(box.left + box.width + 0.001);
      expect(p.y).toBeGreaterThanOrEqual(box.top - 0.001);
      expect(p.y).toBeLessThanOrEqual(box.top + box.height + 0.001);
    }
  });

  it("折线串以 M 开头，且点位被夹在画布内", () => {
    const box = plotBox();
    const path = toPolyline(
      [
        [0, 0],
        [5, 100],
      ],
      AXES,
      box,
    );
    expect(path.startsWith("M")).toBe(true);
    expect(path).toContain("L");
    // y=100 超出 y 轴区间，必须被夹回可视区
    const clamped = clampToBox(projectPoint([5, 100], AXES, box), box);
    expect(clamped.y).toBeLessThanOrEqual(box.top + box.height + 0.001);
  });

  it("刻度取 1/2/5 整数档", () => {
    expect(niceTicks({ min: -10, max: 10 }, 5)).toEqual([-10, -5, 0, 5, 10]);
    expect(niceTicks({ min: 0, max: 1 }, 4)).toEqual([0, 0.5, 1]);
  });
});

describe("可动参数联动", () => {
  const params = [
    { name: "a", value: 1, min: -5, max: 5, step: 1, unit: "" },
    { name: "b", value: 0, min: -5, max: 5, step: 1, unit: "" },
  ];

  it("只改被拖动的那个参数，其余参数原样保留", () => {
    const next = withParamValue(params, "a", 3);
    expect(next[0].value).toBe(3);
    expect(next[1].value).toBe(0);
    expect(params[0].value).toBe(1);
  });

  it("参数越界时被夹回区间内", () => {
    expect(withParamValue(params, "a", 99)[0].value).toBe(5);
    expect(withParamValue(params, "a", -99)[0].value).toBe(-5);
  });

  it("参数变了 → 请求体跟着变 → 重绘的曲线也随之变化", () => {
    const before = buildGraphRequest({
      expr: "a*x**2 + b*x",
      params,
      xmin: -10,
      xmax: 10,
    });
    const after = buildGraphRequest({
      expr: "a*x**2 + b*x",
      params: withParamValue(params, "a", 4),
      xmin: -10,
      xmax: 10,
    });

    expect(before.params?.[0].value).toBe(1);
    expect(after.params?.[0].value).toBe(4);
    expect(before.expr).toBe(after.expr);

    // 服务端按新参数返回的采样点，映射后与旧图不同（可动函数图的"重绘"）
    const box = plotBox();
    const oldPoints: [number, number][] = [[1, 1]];
    const newPoints: [number, number][] = [[1, 4]];
    expect(toPolyline(oldPoints, AXES, box)).not.toBe(toPolyline(newPoints, AXES, box));
  });
});
