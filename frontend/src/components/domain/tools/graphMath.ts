/**
 * 函数图渲染用的纯函数：坐标映射、刻度、请求体拼装、参数联动。
 *
 * 这些函数不碰 DOM，所以既能保证 SVG 映射正确（可单测），
 * 也能让"拖参数 → 重新请求 → 重绘"这条链路只有一份实现。
 */

import type { GraphSpecOut, ParamOut } from "@/lib/types";

/** 画布尺寸固定：viewBox 固定后缩放不会把图拉歪，坐标映射也可复算。 */
export const CANVAS_WIDTH = 720;
export const CANVAS_HEIGHT = 420;

const PAD_LEFT = 56;
const PAD_RIGHT = 24;
const PAD_TOP = 24;
const PAD_BOTTOM = 44;

export type PlotBox = {
  left: number;
  top: number;
  width: number;
  height: number;
};

export type AxisRange = {
  min: number;
  max: number;
};

export type GraphAxes = {
  x: AxisRange;
  y: AxisRange;
};

/** 可视区（去掉坐标轴刻度文字占位）。 */
export function plotBox(): PlotBox {
  return {
    left: PAD_LEFT,
    top: PAD_TOP,
    width: CANVAS_WIDTH - PAD_LEFT - PAD_RIGHT,
    height: CANVAS_HEIGHT - PAD_TOP - PAD_BOTTOM,
  };
}

/** x 轴区间：优先用 domain（采样区间），退化时用 axes.x。 */
export function xRangeOf(spec: GraphSpecOut): AxisRange {
  const [min, max] = spec.domain;
  if (Number.isFinite(min) && Number.isFinite(max) && max > min) {
    return { min, max };
  }
  return { min: spec.axes.x.min, max: spec.axes.x.max };
}

/** y 轴区间：服务端按采样点算好，直接用。 */
export function yRangeOf(spec: GraphSpecOut): AxisRange {
  return { min: spec.axes.y.min, max: spec.axes.y.max };
}

/** 数据坐标 → SVG 横坐标（x 越大越靠右）。 */
export function projectX(x: number, range: AxisRange, box: PlotBox): number {
  const span = range.max - range.min;
  if (!Number.isFinite(span) || span === 0) return box.left + box.width / 2;
  return box.left + ((x - range.min) / span) * box.width;
}

/** 数据坐标 → SVG 纵坐标（y 越大越靠上）。 */
export function projectY(y: number, range: AxisRange, box: PlotBox): number {
  const span = range.max - range.min;
  if (!Number.isFinite(span) || span === 0) return box.top + box.height / 2;
  return box.top + ((range.max - y) / span) * box.height;
}

/** 把一个数据点投到画布上。 */
export function projectPoint(
  point: [number, number],
  axes: GraphAxes,
  box: PlotBox,
): { x: number; y: number } {
  return {
    x: projectX(point[0], axes.x, box),
    y: projectY(point[1], axes.y, box),
  };
}

/** 夹到可视区内：防止个别异常点把曲线甩到画布外。 */
export function clampToBox(
  point: { x: number; y: number },
  box: PlotBox,
): { x: number; y: number } {
  return {
    x: Math.min(Math.max(point.x, box.left), box.left + box.width),
    y: Math.min(Math.max(point.y, box.top), box.top + box.height),
  };
}

/** 折线路径：points 已按 x 升序。 */
export function toPolyline(
  points: [number, number][],
  axes: GraphAxes,
  box: PlotBox,
): string {
  return points
    .map((point, index) => {
      const p = clampToBox(projectPoint(point, axes, box), box);
      return `${index === 0 ? "M" : "L"}${p.x.toFixed(2)},${p.y.toFixed(2)}`;
    })
    .join(" ");
}

/** 取一组"好看"的刻度值（1/2/5 × 10^n）。 */
export function niceTicks(range: AxisRange, count = 5): number[] {
  const { min, max } = range;
  if (!Number.isFinite(min) || !Number.isFinite(max) || max <= min) return [min];
  const raw = (max - min) / Math.max(1, count);
  const magnitude = Math.pow(10, Math.floor(Math.log10(raw)));
  const normalized = raw / magnitude;
  const step = (normalized >= 5 ? 10 : normalized >= 2 ? 5 : normalized >= 1 ? 2 : 1) * magnitude;
  const start = Math.ceil(min / step) * step;
  const ticks: number[] = [];
  for (let value = start; value <= max + step * 1e-9; value += step) {
    ticks.push(Number(value.toFixed(10)));
  }
  return ticks;
}

/** 刻度文字：整数不带小数点，小数最多两位。 */
export function formatTick(value: number): string {
  if (Number.isInteger(value)) return String(value);
  return String(Number(value.toFixed(2)));
}

/** 请求体：契约 §5 的 POST /tools/function-graph 入参。 */
export type GraphRequest = {
  expr: string;
  xmin: number;
  xmax: number;
  label?: string;
  samples?: number;
  params?: { name: string; value: number; min: number; max: number; step: number; unit: string }[];
};

/**
 * 改一个参数的值（滑块拖动）。
 *
 * 只动被拖动的那个参数，其余保持服务端给的值，避免前端把区间/步长改乱。
 */
export function withParamValue(params: ParamOut[], name: string, value: number): ParamOut[] {
  return params.map((param) =>
    param.name === name
      ? { ...param, value: Math.min(Math.max(value, param.min), param.max) }
      : param,
  );
}

/** 参数表 → 请求体里的 params 字段。 */
export function paramsToRequest(params: ParamOut[]): GraphRequest["params"] {
  return params.map((param) => ({
    name: param.name,
    value: param.value,
    min: param.min,
    max: param.max,
    step: param.step,
    unit: param.unit,
  }));
}

/** 拼装请求体。 */
export function buildGraphRequest(input: {
  expr: string;
  params: ParamOut[];
  xmin: number;
  xmax: number;
  label?: string;
  samples?: number;
}): GraphRequest {
  const request: GraphRequest = {
    expr: input.expr,
    xmin: input.xmin,
    xmax: input.xmax,
  };
  if (input.label) request.label = input.label;
  if (input.samples) request.samples = input.samples;
  if (input.params.length) request.params = paramsToRequest(input.params);
  return request;
}
