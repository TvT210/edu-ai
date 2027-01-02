/**
 * 复合图渲染用的纯函数：坐标映射、刻度、缩放平移、包围盒、参数重采样。
 *
 * 这些函数不碰 DOM，所以既能保证 SVG 映射正确（可单测），
 * 也能让"拖参数 → 重新采样 → 重绘"这条链路只有一份实现。
 *
 * 口径与后端 `app/modules/figure/engine.py` 一致：
 * - 坐标是数学坐标（x 向右、y 向上），屏幕方向由这里负责翻转；
 * - 颜色只给**语义令牌名**（primary/accent/...），具体色值由主题决定。
 */

export type FigureToken =
  | "primary"
  | "accent"
  | "success"
  | "warning"
  | "danger"
  | "info"
  | "muted";

export type FigureAxisRange = { min: number; max: number };

/** 当前可视窗口（数学坐标）。 */
export type FigureView = { x: FigureAxisRange; y: FigureAxisRange };

/** SVG 可视区（画布内扣掉刻度文字的位置）。 */
export type FigureBox = { left: number; top: number; width: number; height: number };

/** 数学坐标下的包围盒。 */
export type FigureBBox = {
  minX: number;
  maxX: number;
  minY: number;
  maxY: number;
};

export type FigureParam = {
  name: string;
  value: number;
  min: number;
  max: number;
  step: number;
  unit?: string;
  label?: string;
};

export type FigureFunctionSpec = {
  id: string;
  expr: string;
  label?: string;
  style?: string;
  token?: FigureToken;
  visible?: boolean;
  domain?: number[];
  params?: FigureParam[];
};

export type FigurePointSpec = {
  id?: string;
  x: number;
  y: number;
  label?: string;
  token?: FigureToken;
};

export type FigureSegmentSpec = {
  id?: string;
  from: number[];
  to: number[];
  label?: string;
  token?: FigureToken;
  style?: string;
};

export type FigureArrowSpec = {
  id?: string;
  from: number[];
  to: number[];
  label?: string;
  token?: FigureToken;
  style?: string;
};

export type FigureEllipseSpec = {
  id?: string;
  center: number[];
  rx: number;
  ry: number;
  rotation?: number;
  label?: string;
  token?: FigureToken;
  style?: string;
};

export type FigurePolylineSpec = {
  id?: string;
  points: number[][];
  closed?: boolean;
  label?: string;
  token?: FigureToken;
  style?: string;
};

export type FigureFulcrumSpec = {
  id?: string;
  at: number[];
  size?: number;
  label?: string;
  token?: FigureToken;
};

export type FigurePolygonSpec = {
  id?: string;
  points: number[][];
  label?: string;
  token?: FigureToken;
};

export type FigureCircleSpec = {
  id?: string;
  center: number[];
  radius: number;
  label?: string;
  token?: FigureToken;
};

export type FigureAnnotationSpec = {
  id?: string;
  text: string;
  x: number;
  y: number;
  anchor?: string;
  token?: FigureToken;
};

export type FigureMarkSpec = {
  id?: string;
  x: number;
  y: number;
  kind: string;
  size?: number;
};

export type FigureAxisSpec = {
  min: number;
  max: number;
  label?: string;
  ticks?: number;
};

export type FigureAxesSpec = {
  x?: FigureAxisSpec;
  y?: FigureAxisSpec;
  grid?: boolean;
  origin?: boolean;
  /** 是否绘制坐标轴（diagram 默认不画） */
  show?: boolean;
  unit_x?: number;
  unit_y?: number;
};

export type FigureSpec = {
  kind?: string;
  title?: string;
  axes?: FigureAxesSpec;
  functions?: FigureFunctionSpec[];
  points?: FigurePointSpec[];
  segments?: FigureSegmentSpec[];
  polygons?: FigurePolygonSpec[];
  circles?: FigureCircleSpec[];
  arrows?: FigureArrowSpec[];
  ellipses?: FigureEllipseSpec[];
  polylines?: FigurePolylineSpec[];
  fulcrums?: FigureFulcrumSpec[];
  annotations?: FigureAnnotationSpec[];
  marks?: FigureMarkSpec[];
};

export type FigureKeyPoint = {
  type: string;
  x?: number;
  y?: number;
  label?: string;
};

export type FigureComputedFunction = {
  id: string;
  expr: string;
  evaluated_expr?: string;
  label?: string;
  style?: string;
  token?: FigureToken;
  visible?: boolean;
  domain?: number[];
  params?: FigureParam[];
  points?: [number, number][];
  zeros?: [number, number][];
  key_points?: FigureKeyPoint[];
};

export type FigureComputed = {
  kind?: string;
  title?: string;
  axes?: {
    x?: FigureAxisSpec;
    y?: FigureAxisSpec;
    grid?: boolean;
    origin?: boolean;
    show?: boolean;
  };
  axes_suggested?: { x?: FigureAxisSpec; y?: FigureAxisSpec };
  functions?: FigureComputedFunction[];
  points?: FigurePointSpec[];
  segments?: FigureSegmentSpec[];
  polygons?: FigurePolygonSpec[];
  circles?: FigureCircleSpec[];
  arrows?: FigureArrowSpec[];
  ellipses?: FigureEllipseSpec[];
  polylines?: FigurePolylineSpec[];
  fulcrums?: FigureFulcrumSpec[];
  annotations?: FigureAnnotationSpec[];
  marks?: FigureMarkSpec[];
  intersections?: { x: number; y: number; functions?: string[] }[];
  ticks?: { x_step?: number; y_step?: number; x?: number[]; y?: number[] };
  tool_version?: string;
};

/** 画布尺寸固定：viewBox 固定后缩放不会把图拉歪，坐标映射也可复算。 */
export const FIGURE_WIDTH = 760;
export const FIGURE_HEIGHT = 460;

const PAD_LEFT = 58;
const PAD_RIGHT = 26;
const PAD_TOP = 26;
const PAD_BOTTOM = 46;

const TOKENS: FigureToken[] = [
  "primary",
  "accent",
  "success",
  "warning",
  "danger",
  "info",
  "muted",
];

/** 有 soft 变体的语义色（muted 只有单色）。 */
const SOFT_TOKENS: FigureToken[] = [
  "primary",
  "accent",
  "success",
  "warning",
  "danger",
  "info",
];

/** 可视区（去掉坐标轴刻度文字占位）。 */
export function figureBox(): FigureBox {
  return {
    left: PAD_LEFT,
    top: PAD_TOP,
    width: FIGURE_WIDTH - PAD_LEFT - PAD_RIGHT,
    height: FIGURE_HEIGHT - PAD_TOP - PAD_BOTTOM,
  };
}

/** 数据坐标 → SVG 横坐标（x 越大越靠右）。 */
export function projectX(x: number, range: FigureAxisRange, box: FigureBox): number {
  const span = range.max - range.min;
  if (!Number.isFinite(span) || span === 0) return box.left + box.width / 2;
  return box.left + ((x - range.min) / span) * box.width;
}

/** 数据坐标 → SVG 纵坐标（y 越大越靠上）。 */
export function projectY(y: number, range: FigureAxisRange, box: FigureBox): number {
  const span = range.max - range.min;
  if (!Number.isFinite(span) || span === 0) return box.top + box.height / 2;
  return box.top + ((range.max - y) / span) * box.height;
}

/** 把一个数学坐标投到画布上。 */
export function projectPoint(
  point: [number, number],
  view: FigureView,
  box: FigureBox,
): { x: number; y: number } {
  return {
    x: projectX(point[0], view.x, box),
    y: projectY(point[1], view.y, box),
  };
}

/** 画布像素 → 数学坐标（悬停读数、缩放锚点都要用）。 */
export function mathFromPixel(
  px: number,
  py: number,
  view: FigureView,
  box: FigureBox,
): { x: number; y: number } {
  const xSpan = view.x.max - view.x.min;
  const ySpan = view.y.max - view.y.min;
  return {
    x: xSpan === 0 ? 0 : view.x.min + ((px - box.left) / box.width) * xSpan,
    y: ySpan === 0 ? 0 : view.y.max - ((py - box.top) / box.height) * ySpan,
  };
}

/** 取一组"好看"的刻度值（1/2/5 × 10^n）。 */
export function niceStep(span: number, count = 6): number {
  if (!Number.isFinite(span) || span <= 0 || count <= 0) return 1;
  const raw = span / count;
  const magnitude = 10 ** Math.floor(Math.log10(raw));
  const normalized = raw / magnitude;
  const factor = normalized < 1.5 ? 1 : normalized < 3 ? 2 : normalized < 7 ? 5 : 10;
  return factor * magnitude;
}

/** 取一组"好看"的刻度值（1/2/5 × 10^n）。 */
export function niceTicks(range: FigureAxisRange, count = 6): number[] {
  const { min, max } = range;
  if (!Number.isFinite(min) || !Number.isFinite(max) || max <= min) return [min];
  const step = niceStep(max - min, count);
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

/** 以某个数学坐标为锚点缩放（factor < 1 放大，> 1 缩小）。 */
export function zoomView(
  view: FigureView,
  factor: number,
  anchor: { x: number; y: number },
): FigureView {
  const scale = Math.min(Math.max(factor, 0.2), 5);
  return {
    x: {
      min: anchor.x + (view.x.min - anchor.x) * scale,
      max: anchor.x + (view.x.max - anchor.x) * scale,
    },
    y: {
      min: anchor.y + (view.y.min - anchor.y) * scale,
      max: anchor.y + (view.y.max - anchor.y) * scale,
    },
  };
}

/** 平移视窗（dx/dy 是数学坐标单位）。 */
export function panView(view: FigureView, dx: number, dy: number): FigureView {
  return {
    x: { min: view.x.min + dx, max: view.x.max + dx },
    y: { min: view.y.min + dy, max: view.y.max + dy },
  };
}

/** 初始视窗：优先用后端给的坐标轴区间。 */
export function viewFromAxes(axes?: FigureAxesSpec): FigureView {
  const x = axes?.x;
  const y = axes?.y;
  return {
    x:
      x && Number.isFinite(x.min) && Number.isFinite(x.max) && x.max > x.min
        ? { min: x.min, max: x.max }
        : { min: -10, max: 10 },
    y:
      y && Number.isFinite(y.min) && Number.isFinite(y.max) && y.max > y.min
        ? { min: y.min, max: y.max }
        : { min: -10, max: 10 },
  };
}

/** 视窗是否与另一视窗相同（复位判断用）。 */
export function sameView(a: FigureView, b: FigureView): boolean {
  return (
    a.x.min === b.x.min &&
    a.x.max === b.x.max &&
    a.y.min === b.y.min &&
    a.y.max === b.y.max
  );
}

/** 图里所有对象的包围盒（函数采样点 + 几何对象）。 */
export function contentBBox(spec: FigureSpec, computed?: FigureComputed): FigureBBox | null {
  const xs: number[] = [];
  const ys: number[] = [];

  const push = (x: number, y: number) => {
    if (Number.isFinite(x) && Number.isFinite(y)) {
      xs.push(x);
      ys.push(y);
    }
  };

  for (const fn of computed?.functions ?? []) {
    for (const point of fn.points ?? []) push(point[0], point[1]);
  }
  for (const point of spec.points ?? []) push(point.x, point.y);
  for (const segment of spec.segments ?? []) {
    const from = segment.from;
    const to = segment.to;
    if (from?.length === 2) push(from[0], from[1]);
    if (to?.length === 2) push(to[0], to[1]);
  }
  for (const polygon of spec.polygons ?? []) {
    for (const vertex of polygon.points ?? []) {
      if (vertex?.length === 2) push(vertex[0], vertex[1]);
    }
  }
  for (const circle of spec.circles ?? []) {
    const center = circle.center;
    if (center?.length === 2 && Number.isFinite(circle.radius)) {
      push(center[0] - circle.radius, center[1] - circle.radius);
      push(center[0] + circle.radius, center[1] + circle.radius);
    }
  }

  if (!xs.length || !ys.length) return null;
  return {
    minX: Math.min(...xs),
    maxX: Math.max(...xs),
    minY: Math.min(...ys),
    maxY: Math.max(...ys),
  };
}

/** 适应窗口：视窗刚好装下内容（留一点边）。 */
export function fitToContent(bbox: FigureBBox | null, fallback: FigureView): FigureView {
  if (!bbox) return fallback;
  const padX = Math.max((bbox.maxX - bbox.minX) * 0.08, 0.5);
  const padY = Math.max((bbox.maxY - bbox.minY) * 0.08, 0.5);
  const minX = bbox.minX - padX;
  const maxX = bbox.maxX + padX;
  const minY = bbox.minY - padY;
  const maxY = bbox.maxY + padY;
  const stepX = niceStep(maxX - minX, 6);
  const stepY = niceStep(maxY - minY, 6);
  return {
    x: {
      min: Math.floor(minX / stepX) * stepX,
      max: Math.ceil(maxX / stepX) * stepX,
    },
    y: {
      min: Math.floor(minY / stepY) * stepY,
      max: Math.ceil(maxY / stepY) * stepY,
    },
  };
}

/** 语义色名 → 语义类名（不写死颜色，色值由主题令牌决定）。 */
export function tokenClass(
  token: string | undefined,
  variant: "stroke" | "fill" | "fill-soft" | "bg" | "bg-soft",
): string {
  const name = (TOKENS as string[]).includes(token ?? "")
    ? (token as FigureToken)
    : "primary";
  if (variant === "stroke") return `stroke-${name}`;
  if (variant === "fill") return `fill-${name}`;
  if (variant === "bg") return `bg-${name}`;
  if (variant === "bg-soft") {
    return SOFT_TOKENS.includes(name) ? `bg-${name}-soft` : `bg-${name}`;
  }
  return SOFT_TOKENS.includes(name) ? `fill-${name}-soft` : `fill-${name}`;
}

/** 折线路径：采样点已按 x 升序。 */
export function toPolyline(
  points: [number, number][],
  view: FigureView,
  box: FigureBox,
): string {
  return points
    .map((point, index) => {
      const p = projectPoint(point, view, box);
      return `${index === 0 ? "M" : "L"}${p.x.toFixed(2)},${p.y.toFixed(2)}`;
    })
    .join(" ");
}

/** 改一个参数的值（滑块拖动）：只动被拖动的那个，其余原样保留。 */
export function withParamValue(
  params: FigureParam[],
  name: string,
  value: number,
): FigureParam[] {
  return params.map((param) =>
    param.name === name
      ? { ...param, value: Math.min(Math.max(value, param.min), param.max) }
      : param,
  );
}

/** 数值格式：整数不带小数点。 */
export function formatNumber(value: number): string {
  if (Number.isInteger(value)) return String(value);
  return String(Number(value.toFixed(10)));
}

/** 把参数代入表达式（只替换独立标识符，不碰 x 与函数名）。 */
export function substituteParams(expr: string, params: FigureParam[]): string {
  if (!params.length) return expr;
  return expr.replace(/[A-Za-z_][A-Za-z0-9_]*/g, (name) => {
    const found = params.find((param) => param.name === name);
    return found ? formatNumber(found.value) : name;
  });
}

/**
 * 解析表达式（与后端 function_graph 同一套语法的一个精简实现）。
 *
 * 支持：x、pi、e、数字、+ - * / ^、括号、sin/cos/tan/sqrt/log/log10/exp/abs。
 * 解析不了返回 null（调用方据此不画曲线）。
 */
export function parseExpression(src: string): ((x: number) => number) | null {
  const text = src;
  let pos = 0;

  const FUNCS: Record<string, (value: number) => number> = {
    sin: Math.sin,
    cos: Math.cos,
    tan: Math.tan,
    sqrt: Math.sqrt,
    log: Math.log,
    log10: Math.log10,
    exp: Math.exp,
    abs: Math.abs,
  };

  type Node = (x: number) => number;

  const skipSpace = () => {
    while (pos < text.length && (text[pos] === " " || text[pos] === "\t")) pos += 1;
  };

  const parsePrimary = (): Node | null => {
    skipSpace();
    const char = text[pos];
    if (char === undefined) return null;
    if (char === "(") {
      pos += 1;
      const inner = parseExpr();
      if (!inner) return null;
      skipSpace();
      if (text[pos] !== ")") return null;
      pos += 1;
      return inner;
    }
    if (/[0-9.]/.test(char)) {
      const match = /^\d*\.?\d+(?:[eE][+-]?\d+)?/.exec(text.slice(pos));
      if (!match) return null;
      pos += match[0].length;
      const value = Number(match[0]);
      return () => value;
    }
    const identMatch = /^[A-Za-z_][A-Za-z0-9_]*/.exec(text.slice(pos));
    if (!identMatch) return null;
    const ident = identMatch[0];
    pos += ident.length;
    if (ident === "x") return (x: number) => x;
    if (ident === "pi") return () => Math.PI;
    if (ident === "e") return () => Math.E;
    skipSpace();
    if (text[pos] === "(") {
      pos += 1;
      const arg = parseExpr();
      if (!arg) return null;
      skipSpace();
      if (text[pos] !== ")") return null;
      pos += 1;
      const fn = FUNCS[ident];
      if (!fn) return null;
      return (x: number) => fn(arg(x));
    }
    return null;
  };

  const parsePower = (): Node | null => {
    const base = parsePrimary();
    if (!base) return null;
    skipSpace();
    const isDouble = text.startsWith("**", pos);
    if (isDouble || text[pos] === "^") {
      pos += isDouble ? 2 : 1;
      const exponent = parsePower();
      if (!exponent) return null;
      return (x: number) => Math.pow(base(x), exponent(x));
    }
    return base;
  };

  const parseFactor = (): Node | null => {
    skipSpace();
    if (text[pos] === "-") {
      pos += 1;
      const inner = parseFactor();
      if (!inner) return null;
      return (x: number) => -inner(x);
    }
    if (text[pos] === "+") {
      pos += 1;
      return parseFactor();
    }
    return parsePower();
  };

  const parseTerm = (): Node | null => {
    let left: Node = parseFactor() as Node;
    if (!left) return null;
    for (;;) {
      skipSpace();
      const isDouble = text.startsWith("**", pos);
      if (!isDouble && text[pos] === "*") {
        pos += 1;
        const right = parseFactor();
        if (!right) return null;
        const current: Node = left;
        left = (x: number) => current(x) * right(x);
        continue;
      }
      if (text[pos] === "/") {
        pos += 1;
        const right = parseFactor();
        if (!right) return null;
        const current: Node = left;
        left = (x: number) => current(x) / right(x);
        continue;
      }
      break;
    }
    return left;
  };

  function parseExpr(): Node | null {
    let left: Node = parseTerm() as Node;
    if (!left) return null;
    for (;;) {
      skipSpace();
      if (text[pos] === "+") {
        pos += 1;
        const right = parseTerm();
        if (!right) return null;
        const current: Node = left;
        left = (x: number) => current(x) + right(x);
        continue;
      }
      if (text[pos] === "-") {
        pos += 1;
        const right = parseTerm();
        if (!right) return null;
        const current: Node = left;
        left = (x: number) => current(x) - right(x);
        continue;
      }
      break;
    }
    return left;
  }

  const node = parseExpr();
  if (!node) return null;
  skipSpace();
  if (pos !== text.length) return null;
  return node;
}

/** 在给定区间采样一条表达式（可动函数图拖参数后本地重采样）。 */
export function sampleExpression(
  expr: string,
  xmin: number,
  xmax: number,
  count = 401,
): [number, number][] {
  const fn = parseExpression(expr);
  if (!fn || !Number.isFinite(xmin) || !Number.isFinite(xmax) || xmax <= xmin) return [];
  const points: [number, number][] = [];
  const step = (xmax - xmin) / Math.max(1, count - 1);
  for (let index = 0; index < count; index += 1) {
    const x = xmin + index * step;
    let y = Number.NaN;
    try {
      y = fn(x);
    } catch {
      continue;
    }
    if (!Number.isFinite(y) || Math.abs(y) > 1e6) continue;
    points.push([Number(x.toFixed(6)), Number(y.toFixed(6))]);
  }
  return points;
}

/** 参数代入后重采样：参数变了，曲线跟着变。 */
export function resampleWithParams(
  expr: string,
  params: FigureParam[],
  xmin: number,
  xmax: number,
  count = 401,
): [number, number][] {
  return sampleExpression(substituteParams(expr, params), xmin, xmax, count);
}
