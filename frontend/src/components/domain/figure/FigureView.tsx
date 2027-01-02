"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { Eye, EyeOff, Maximize2, RotateCcw } from "lucide-react";

import { Slider } from "@/components/ui";

import {
  FIGURE_HEIGHT,
  FIGURE_WIDTH,
  contentBBox,
  figureBox,
  fitToContent,
  formatTick,
  mathFromPixel,
  niceTicks,
  panView,
  projectPoint,
  projectX,
  projectY,
  resampleWithParams,
  tokenClass,
  toPolyline,
  viewFromAxes,
  zoomView,
  type FigureComputed,
  type FigureParam,
  type FigureSpec,
  type FigureToken,
  type FigureView,
} from "./figureMath";

/**
 * 复合图渲染组件（纯 SVG，不引图表库）。
 *
 * 用法：
 * ```tsx
 * <FigureView
 *   spec={question.figure}                     // 图形规格（figure-spec.json）
 *   computed={figureData}                     // 后端算好的图（/tools/figure 的 data）
 *   onPointClick={(point) => setSelected(point)}
 *   onParamsChange={(params) => refetch(params)}   // 需要走后端重算时用
 * />
 * ```
 *
 * - `spec`：图形规格（坐标系、多条函数、点/线段/多边形/圆、标注、直角标记）；
 * - `computed`：后端算好的图（采样点、零点、关键点、交点、刻度）；不给时只渲染几何对象；
 * - 交互：滚轮以光标为中心缩放、按住拖拽平移、悬停读出坐标、图例开关函数、
 *   适应窗口 / 复位、可动参数的滑块（拖动后本地重采样并重绘）。
 *
 * 颜色一律走语义令牌类（`stroke-primary` / `fill-accent-soft` …），跟着主题走。
 */

export type FigureViewProps = {
  spec: FigureSpec;
  computed?: FigureComputed;
  interactive?: boolean;
  onPointClick?: (point: { id?: string; x: number; y: number; label?: string }) => void;
  onParamsChange?: (params: FigureParam[]) => void;
  className?: string;
};

type RenderFunction = {
  id: string;
  expr: string;
  label: string;
  style?: string;
  token: FigureToken;
  visible: boolean;
  domain: [number, number];
  params: FigureParam[];
  points: [number, number][];
};

function collectParams(
  spec: FigureSpec,
  computed?: FigureComputed,
): FigureParam[] {
  const fromComputed = (computed?.functions ?? []).flatMap((fn) => fn.params ?? []);
  if (fromComputed.length) return fromComputed;
  return (spec.functions ?? []).flatMap((fn) => fn.params ?? []);
}

function annotationOffset(anchor: string | undefined): {
  dx: number;
  dy: number;
  textAnchor: "start" | "middle" | "end";
} {
  switch (anchor) {
    case "nw":
      return { dx: -8, dy: -6, textAnchor: "end" };
    case "se":
      return { dx: 8, dy: 14, textAnchor: "start" };
    case "sw":
      return { dx: -8, dy: 14, textAnchor: "end" };
    case "n":
      return { dx: 0, dy: -8, textAnchor: "middle" };
    case "s":
      return { dx: 0, dy: 16, textAnchor: "middle" };
    case "e":
      return { dx: 10, dy: 4, textAnchor: "start" };
    case "w":
      return { dx: -10, dy: 4, textAnchor: "end" };
    default:
      return { dx: 8, dy: -6, textAnchor: "start" };
  }
}

export function FigureView({
  spec,
  computed,
  interactive = true,
  onPointClick,
  onParamsChange,
  className = "",
}: FigureViewProps) {
  const box = useMemo(() => figureBox(), []);
  const svgRef = useRef<SVGSVGElement | null>(null);
  const dragRef = useRef<{ x: number; y: number } | null>(null);

  const axes = computed?.axes ?? spec.axes;
  const axesKey = `${axes?.x?.min ?? ""},${axes?.x?.max ?? ""},${
    axes?.y?.min ?? ""
  },${axes?.y?.max ?? ""}`;
  const initialViewRef = useRef<FigureView>(viewFromAxes(axes));

  const [view, setView] = useState<FigureView>(initialViewRef.current);
  const [hidden, setHidden] = useState<string[]>([]);
  const [cursor, setCursor] = useState<{ x: number; y: number; label?: string } | null>(
    null,
  );
  const [paramValues, setParamValues] = useState<Record<string, number>>({});

  // 后端换了图（坐标轴变了）→ 视窗回到初始状态
  useEffect(() => {
    const next = viewFromAxes(axes);
    initialViewRef.current = next;
    setView(next);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [axesKey]);

  const functions = useMemo<RenderFunction[]>(() => {
    const computedFunctions = computed?.functions ?? [];
    if (computedFunctions.length) {
      return computedFunctions.map((fn) => ({
        id: fn.id,
        expr: fn.expr,
        label: fn.label || fn.id,
        style: fn.style,
        token: (fn.token ?? "primary") as FigureToken,
        visible: fn.visible !== false,
        domain: (fn.domain ?? [-10, 10]) as [number, number],
        params: fn.params ?? [],
        points: fn.points ?? [],
      }));
    }
    return (spec.functions ?? []).map((fn, index) => ({
      id: fn.id || `f${index + 1}`,
      expr: fn.expr,
      label: fn.label || fn.expr,
      style: fn.style,
      token: (fn.token ?? "primary") as FigureToken,
      visible: fn.visible !== false,
      domain: (fn.domain ?? [-10, 10]) as [number, number],
      params: fn.params ?? [],
      points: [],
    }));
  }, [computed, spec]);

  const paramList = useMemo(
    () => collectParams(spec, computed),
    [spec, computed],
  );

  // 几何对象：后端算好的图里也带一份（透传），优先用后端那份
  const points = computed?.points ?? spec.points ?? [];
  const segments = computed?.segments ?? spec.segments ?? [];
  const polygons = computed?.polygons ?? spec.polygons ?? [];
  const circles = computed?.circles ?? spec.circles ?? [];
  const arrows = computed?.arrows ?? spec.arrows ?? [];
  const ellipses = computed?.ellipses ?? spec.ellipses ?? [];
  const polylines = computed?.polylines ?? spec.polylines ?? [];
  const fulcrums = computed?.fulcrums ?? spec.fulcrums ?? [];
  const annotations = computed?.annotations ?? spec.annotations ?? [];
  const marks = computed?.marks ?? spec.marks ?? [];
  const showAxes = axes?.show !== false;

  // 可动参数：本地重采样（后端给的采样点只对应初始参数值）
  const sampled = useMemo(() => {
    const result = new Map<string, [number, number][]>();
    for (const fn of functions) {
      if (!fn.params.length) continue;
      const values = fn.params.map((param) => ({
        ...param,
        value: paramValues[param.name] ?? param.value,
      }));
      result.set(
        fn.id,
        resampleWithParams(fn.expr, values, fn.domain[0], fn.domain[1]),
      );
    }
    return result;
  }, [functions, paramValues]);

  const pointsOf = (fn: RenderFunction): [number, number][] => {
    const local = sampled.get(fn.id);
    if (local && local.length) return local;
    return fn.points;
  };

  const xTicks = useMemo(() => niceTicks(view.x, 6), [view.x]);
  const yTicks = useMemo(() => niceTicks(view.y, 5), [view.y]);

  // 坐标轴：0 落在视窗外时贴到画布边缘
  const axisY = Math.min(
    Math.max(projectY(0, view.y, box), box.top),
    box.top + box.height,
  );
  const axisX = Math.min(
    Math.max(projectX(0, view.x, box), box.left),
    box.left + box.width,
  );

  // 滚轮缩放：用原生监听（React 的 onWheel 是 passive 的，preventDefault 会失效）
  useEffect(() => {
    const svg = svgRef.current;
    if (!svg || !interactive) return;
    const onWheel = (event: WheelEvent) => {
      event.preventDefault();
      const rect = svg.getBoundingClientRect();
      const scaleX = rect.width > 0 ? FIGURE_WIDTH / rect.width : 1;
      const scaleY = rect.height > 0 ? FIGURE_HEIGHT / rect.height : 1;
      const px = (event.clientX - rect.left) * scaleX;
      const py = (event.clientY - rect.top) * scaleY;
      const anchor = mathFromPixel(px, py, view, box);
      const factor = event.deltaY > 0 ? 1.15 : 1 / 1.15;
      setView((prev) => zoomView(prev, factor, anchor));
    };
    svg.addEventListener("wheel", onWheel, { passive: false });
    return () => svg.removeEventListener("wheel", onWheel);
  }, [interactive, view, box]);

  const pixelToMath = (clientX: number, clientY: number) => {
    const svg = svgRef.current;
    const rect = svg?.getBoundingClientRect();
    const scaleX = rect && rect.width > 0 ? FIGURE_WIDTH / rect.width : 1;
    const scaleY = rect && rect.height > 0 ? FIGURE_HEIGHT / rect.height : 1;
    return mathFromPixel(
      (clientX - (rect?.left ?? 0)) * scaleX,
      (clientY - (rect?.top ?? 0)) * scaleY,
      view,
      box,
    );
  };

  const handleMouseMove = (event: React.MouseEvent<SVGSVGElement>) => {
    const anchor = pixelToMath(event.clientX, event.clientY);
    const next = { x: Number(anchor.x.toFixed(2)), y: Number(anchor.y.toFixed(2)) };
    setCursor((prev) =>
      prev && Math.abs(prev.x - next.x) < 0.01 && Math.abs(prev.y - next.y) < 0.01
        ? prev
        : next,
    );
    if (dragRef.current) {
      const dxPixel = event.clientX - dragRef.current.x;
      const dyPixel = event.clientY - dragRef.current.y;
      dragRef.current = { x: event.clientX, y: event.clientY };
      const xSpan = view.x.max - view.x.min;
      const ySpan = view.y.max - view.y.min;
      setView((prev) =>
        panView(prev, (-dxPixel / box.width) * xSpan, (dyPixel / box.height) * ySpan),
      );
    }
  };

  const stopDragging = () => {
    dragRef.current = null;
  };

  const toggleFunction = (id: string) => {
    setHidden((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id],
    );
  };

  const handleParamChange = (param: FigureParam, value: number) => {
    const clamped = Math.min(Math.max(value, param.min), param.max);
    setParamValues((prev) => ({ ...prev, [param.name]: clamped }));
    onParamsChange?.(
      paramList.map((item) =>
        item.name === param.name ? { ...item, value: clamped } : item,
      ),
    );
  };

  const fitToWindow = () => {
    setView(fitToContent(contentBBox(spec, computed), initialViewRef.current));
  };

  const resetView = () => {
    setView(initialViewRef.current);
  };

  const shown = functions.filter(
    (fn) => fn.visible && !hidden.includes(fn.id),
  );
  const title = spec.title || computed?.title || "";

  return (
    <div className={`flex flex-col gap-3 ${className}`.trim()}>
      {title ? <p className="text-sm text-muted">{title}</p> : null}

      <svg
        ref={svgRef}
        viewBox={`0 0 ${FIGURE_WIDTH} ${FIGURE_HEIGHT}`}
        className="w-full touch-none select-none"
        role="img"
        aria-label={title || "复合图"}
        data-view-x-min={view.x.min}
        data-view-x-max={view.x.max}
        data-view-y-min={view.y.min}
        data-view-y-max={view.y.max}
        onMouseDown={(event) => {
          if (!interactive) return;
          dragRef.current = { x: event.clientX, y: event.clientY };
        }}
        onMouseMove={handleMouseMove}
        onMouseUp={stopDragging}
        onMouseLeave={() => {
          stopDragging();
          setCursor(null);
        }}
      >
        <rect
          x={box.left}
          y={box.top}
          width={box.width}
          height={box.height}
          rx="12"
          className="fill-surface-2 stroke-line"
        />

        {showAxes ? (
          <>
        {/* 网格线 */}
        {axes?.grid !== false
          ? xTicks.map((tick) => (
              <line
                key={`grid-x-${tick}`}
                x1={projectX(tick, view.x, box)}
                y1={box.top}
                x2={projectX(tick, view.x, box)}
                y2={box.top + box.height}
                className="stroke-line"
                strokeOpacity={0.7}
              />
            ))
          : null}
        {axes?.grid !== false
          ? yTicks.map((tick) => (
              <line
                key={`grid-y-${tick}`}
                x1={box.left}
                y1={projectY(tick, view.y, box)}
                x2={box.left + box.width}
                y2={projectY(tick, view.y, box)}
                className="stroke-line"
                strokeOpacity={0.7}
              />
            ))
          : null}

        {/* 坐标轴 */}
        <line
          x1={box.left}
          y1={axisY}
          x2={box.left + box.width}
          y2={axisY}
          className="stroke-line-strong"
          strokeWidth="1.5"
        />
        <line
          x1={axisX}
          y1={box.top}
          x2={axisX}
          y2={box.top + box.height}
          className="stroke-line-strong"
          strokeWidth="1.5"
        />

        {/* 刻度数字 */}
        {xTicks.map((tick) => (
          <text
            key={`tick-x-${tick}`}
            x={projectX(tick, view.x, box)}
            y={box.top + box.height + 20}
            textAnchor="middle"
            fontSize="12"
            className="fill-muted"
          >
            {formatTick(tick)}
          </text>
        ))}
        {yTicks.map((tick) => (
          <text
            key={`tick-y-${tick}`}
            x={box.left - 8}
            y={projectY(tick, view.y, box) + 4}
            textAnchor="end"
            fontSize="12"
            className="fill-muted"
          >
            {formatTick(tick)}
          </text>
        ))}

        {/* 坐标轴名 */}
        <text
          x={box.left + box.width}
          y={axisY - 6}
          textAnchor="end"
          fontSize="13"
          className="fill-fg stroke-surface"
          strokeWidth="3"
          paintOrder="stroke"
        >
          {axes?.x?.label || "x"}
        </text>
        <text
          x={axisX + 8}
          y={box.top + 14}
          fontSize="13"
          className="fill-fg stroke-surface"
          strokeWidth="3"
          paintOrder="stroke"
        >
          {axes?.y?.label || "y"}
        </text>
          </>
        ) : null}

        {/* 椭圆（轨道 / 截面） */}
        {ellipses.map((ellipse, index) => {
          const center = projectPoint(
            [ellipse.center[0], ellipse.center[1]],
            view,
            box,
          );
          const rx = Math.abs(
            projectX(ellipse.center[0] + ellipse.rx, view.x, box) - center.x,
          );
          const ry = Math.abs(
            projectY(ellipse.center[1] + ellipse.ry, view.y, box) - center.y,
          );
          const rotation = ellipse.rotation ?? 0;
          return (
            <g key={`ellipse-${ellipse.id ?? index}`}>
              <ellipse
                cx={center.x}
                cy={center.y}
                rx={rx}
                ry={ry}
                transform={
                  rotation
                    ? `rotate(${-rotation} ${center.x} ${center.y})`
                    : undefined
                }
                className={`${tokenClass(ellipse.token, "fill-soft")} ${tokenClass(
                  ellipse.token,
                  "stroke",
                )}`}
                fillOpacity="0.28"
                strokeWidth="2"
                strokeDasharray={ellipse.style === "dashed" ? "9 6" : undefined}
              />
              {ellipse.label ? (
                <text
                  x={center.x}
                  y={Math.min(center.y + ry + 16, box.top + box.height - 4)}
                  textAnchor="middle"
                  fontSize="13"
                  className={`${tokenClass(ellipse.token, "fill")} stroke-surface`}
                  strokeWidth="3"
                  paintOrder="stroke"
                >
                  {ellipse.label}
                </text>
              ) : null}
            </g>
          );
        })}

        {/* 多边形 */}
        {polygons.map((polygon, index) => (
          <polygon
            key={`polygon-${polygon.id ?? index}`}
            points={polygon.points
              .map((vertex) => {
                const p = projectPoint(
                  [vertex[0], vertex[1]],
                  view,
                  box,
                );
                return `${p.x.toFixed(2)},${p.y.toFixed(2)}`;
              })
              .join(" ")}
            className={`${tokenClass(polygon.token, "fill-soft")} ${tokenClass(
              polygon.token,
              "stroke",
            )}`}
            strokeWidth="2"
          />
        ))}

        {/* 圆 */}
        {circles.map((circle, index) => {
          const center = projectPoint(
            [circle.center[0], circle.center[1]],
            view,
            box,
          );
          const radiusX = Math.abs(
            projectX(circle.center[0] + circle.radius, view.x, box) - center.x,
          );
          const radiusY = Math.abs(
            projectY(circle.center[1] + circle.radius, view.y, box) - center.y,
          );
          return (
            <g key={`circle-${circle.id ?? index}`}>
              <ellipse
                cx={center.x}
                cy={center.y}
                rx={radiusX}
                ry={radiusY}
                fillOpacity="0.55"
                className={`${tokenClass(circle.token, "fill-soft")} ${tokenClass(
                  circle.token,
                  "stroke",
                )}`}
                strokeWidth="2"
              />
              {circle.label ? (
                <text
                  x={Math.min(center.x + radiusX + 6, box.left + box.width - 6)}
                  y={center.y + 4}
                  textAnchor={
                    center.x + radiusX + 6 > box.left + box.width - 90 ? "end" : "start"
                  }
                  fontSize="13"
                  className={`${tokenClass(circle.token, "fill")} stroke-surface`}
                  strokeWidth="3"
                  paintOrder="stroke"
                >
                  {circle.label}
                </text>
              ) : null}
            </g>
          );
        })}

        {/* 线段 */}
        {segments.map((segment, index) => {
          const from = projectPoint([segment.from[0], segment.from[1]], view, box);
          const to = projectPoint([segment.to[0], segment.to[1]], view, box);
          return (
            <g key={`segment-${segment.id ?? index}`}>
              <line
                x1={from.x}
                y1={from.y}
                x2={to.x}
                y2={to.y}
                className={tokenClass(segment.token, "stroke")}
                strokeWidth="2.5"
                strokeDasharray={segment.style === "dashed" ? "8 6" : undefined}
              />
              {segment.label ? (
                <text
                  x={(from.x + to.x) / 2}
                  y={(from.y + to.y) / 2 - 6}
                  textAnchor="middle"
                  fontSize="13"
                  className="fill-fg stroke-surface"
                  strokeWidth="3"
                  paintOrder="stroke"
                >
                  {segment.label}
                </text>
              ) : null}
            </g>
          );
        })}

        {/* 折线（弹簧 / 容器轮廓 / 导线） */}
        {polylines.map((polyline, index) => {
          const pts = (polyline.points ?? [])
            .map((vertex) => {
              const p = projectPoint([vertex[0], vertex[1]], view, box);
              return `${p.x.toFixed(2)},${p.y.toFixed(2)}`;
            })
            .join(" ");
          const Tag = polyline.closed ? "polygon" : "polyline";
          return (
            <Tag
              key={`polyline-${polyline.id ?? index}`}
              points={pts}
              fill={polyline.closed ? tokenClass(polyline.token, "fill-soft") : "none"}
              className={tokenClass(polyline.token, "stroke")}
              strokeWidth="2.4"
              strokeLinejoin="round"
              strokeLinecap="round"
              strokeDasharray={polyline.style === "dashed" ? "8 6" : undefined}
            />
          );
        })}

        {/* 支点（三角形底座） */}
        {fulcrums.map((fulcrum, index) => {
          const size = fulcrum.size ?? 0.8;
          const apex = projectPoint([fulcrum.at[0], fulcrum.at[1]], view, box);
          const left = projectPoint(
            [fulcrum.at[0] - size * 0.6, fulcrum.at[1] - size],
            view,
            box,
          );
          const right = projectPoint(
            [fulcrum.at[0] + size * 0.6, fulcrum.at[1] - size],
            view,
            box,
          );
          return (
            <polygon
              key={`fulcrum-${fulcrum.id ?? index}`}
              points={`${apex.x.toFixed(2)},${apex.y.toFixed(2)} ${left.x.toFixed(
                2,
              )},${left.y.toFixed(2)} ${right.x.toFixed(2)},${right.y.toFixed(2)}`}
              className={`fill-surface ${tokenClass(fulcrum.token, "stroke")}`}
              strokeWidth="2.2"
              strokeLinejoin="round"
            />
          );
        })}

        {/* 箭头（力 / 速度 / 场方向） */}
        {arrows.map((arrow, index) => {
          const from = projectPoint([arrow.from[0], arrow.from[1]], view, box);
          const to = projectPoint([arrow.to[0], arrow.to[1]], view, box);
          const dx = to.x - from.x;
          const dy = to.y - from.y;
          const length = Math.hypot(dx, dy) || 1;
          const ux = dx / length;
          const uy = dy / length;
          const head = Math.min(11, Math.max(7, length * 0.32));
          const half = head * 0.42;
          const bx = to.x - ux * head;
          const by = to.y - uy * head;
          const px = -uy;
          const py = ux;
          const p1 = `${to.x.toFixed(2)},${to.y.toFixed(2)}`;
          const p2 = `${(bx + px * half).toFixed(2)},${(by + py * half).toFixed(2)}`;
          const p3 = `${(bx - px * half).toFixed(2)},${(by - py * half).toFixed(2)}`;
          return (
            <g key={`arrow-${arrow.id ?? index}`}>
              <line
                x1={from.x}
                y1={from.y}
                x2={bx}
                y2={by}
                className={tokenClass(arrow.token, "stroke")}
                strokeWidth="2.4"
                strokeLinecap="round"
                strokeDasharray={arrow.style === "dashed" ? "8 6" : undefined}
              />
              <polygon
                points={`${p1} ${p2} ${p3}`}
                className={tokenClass(arrow.token, "fill")}
              />
              {arrow.label ? (
                <text
                  x={(from.x + to.x) / 2}
                  y={(from.y + to.y) / 2 - 8}
                  textAnchor="middle"
                  fontSize="13"
                  className={`${tokenClass(arrow.token, "fill")} stroke-surface`}
                  strokeWidth="3"
                  paintOrder="stroke"
                >
                  {arrow.label}
                </text>
              ) : null}
            </g>
          );
        })}

        {/* 函数曲线 */}
        {shown.map((fn) => {
          const points = pointsOf(fn);
          if (!points.length) return null;
          return (
            <path
              key={`function-${fn.id}`}
              d={toPolyline(points, view, box)}
              fill="none"
              className={tokenClass(fn.token, "stroke")}
              strokeWidth="2.5"
              strokeLinejoin="round"
              strokeLinecap="round"
              strokeDasharray={fn.style === "dashed" ? "8 6" : undefined}
            />
          );
        })}

        {/* 函数零点 */}
        {shown.map((fn) =>
          (computed?.functions ?? [])
            .filter((item) => item.id === fn.id)
            .flatMap((item) => item.zeros ?? [])
            .map((zero, index) => {
              const p = projectPoint(zero, view, box);
              return (
                <circle
                  key={`zero-${fn.id}-${index}`}
                  cx={p.x}
                  cy={p.y}
                  r="4"
                  className="fill-warning"
                />
              );
            }),
        )}

        {/* 函数交点 */}
        {(computed?.intersections ?? []).map((hit, index) => {
          const p = projectPoint([hit.x, hit.y], view, box);
          return (
            <rect
              key={`intersection-${index}`}
              x={p.x - 3}
              y={p.y - 3}
              width={6}
              height={6}
              className="fill-accent"
            />
          );
        })}

        {/* 点 */}
        {points.map((point, index) => {
          const p = projectPoint([point.x, point.y], view, box);
          const label = point.label || point.id || "";
          return (
            <g key={`point-${point.id ?? index}`}>
              <circle
                cx={p.x}
                cy={p.y}
                r="4.5"
                className={tokenClass(point.token, "fill")}
                onClick={() =>
                  onPointClick?.({
                    id: point.id,
                    x: point.x,
                    y: point.y,
                    label: point.label,
                  })
                }
                onMouseEnter={() =>
                  setCursor({ x: point.x, y: point.y, label: label || undefined })
                }
                onMouseLeave={() => setCursor(null)}
              />
              {label ? (
                <text
                  x={p.x + 8}
                  y={p.y - 6}
                  fontSize="13"
                  className="fill-fg stroke-surface"
                  strokeWidth="3"
                  paintOrder="stroke"
                >
                  {label}
                </text>
              ) : null}
            </g>
          );
        })}

        {/* 直角标记 */}
        {marks.map((mark, index) => {
          const size = mark.size ?? 0.4;
          const corner = projectPoint([mark.x, mark.y], view, box);
          const right = projectPoint([mark.x + size, mark.y], view, box);
          const down = projectPoint([mark.x, mark.y - size], view, box);
          return (
            <path
              key={`mark-${mark.id ?? index}`}
              d={`M${right.x.toFixed(2)},${right.y.toFixed(2)} L${right.x.toFixed(
                2,
              )},${down.y.toFixed(2)} L${down.x.toFixed(2)},${down.y.toFixed(2)}`}
              fill="none"
              className="stroke-fg"
              strokeWidth="1.5"
            />
          );
        })}

        {/* 文字标注 */}
        {annotations.map((annotation, index) => {
          const p = projectPoint([annotation.x, annotation.y], view, box);
          const offset = annotationOffset(annotation.anchor);
          return (
            <text
              key={`annotation-${annotation.id ?? index}`}
              x={p.x + offset.dx}
              y={p.y + offset.dy}
              textAnchor={offset.textAnchor}
              fontSize="13"
              className={`${tokenClass(annotation.token, "fill")} stroke-surface`}
              strokeWidth="3"
              paintOrder="stroke"
            >
              {annotation.text}
            </text>
          );
        })}
      </svg>

      {/* 读数：光标所在的数学坐标 */}
      <p className="text-sm text-muted tabular-nums" data-testid="figure-cursor">
        {cursor
          ? `x = ${cursor.x}, y = ${cursor.y}${cursor.label ? `（${cursor.label}）` : ""}`
          : "把鼠标移到图上可读出坐标"}
      </p>

      {interactive ? (
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={fitToWindow}
            className="inline-flex items-center gap-1.5 rounded-md border border-line bg-surface px-3 py-1.5 text-sm text-fg transition-colors hover:border-line-strong"
          >
            <Maximize2 className="h-4 w-4" aria-hidden />
            适应窗口
          </button>
          <button
            type="button"
            onClick={resetView}
            className="inline-flex items-center gap-1.5 rounded-md border border-line bg-surface px-3 py-1.5 text-sm text-fg transition-colors hover:border-line-strong"
          >
            <RotateCcw className="h-4 w-4" aria-hidden />
            复位
          </button>
        </div>
      ) : null}

      {/* 图例：点击可显示 / 隐藏某条函数 */}
      {interactive && functions.length ? (
        <ul className="flex flex-wrap gap-2" data-testid="figure-legend">
          {functions.map((fn) => {
            const isHidden = hidden.includes(fn.id);
            return (
              <li key={`legend-${fn.id}`}>
                <button
                  type="button"
                  aria-pressed={!isHidden}
                  onClick={() => toggleFunction(fn.id)}
                  className={`inline-flex items-center gap-2 rounded-pill border px-3 py-1.5 text-sm transition-colors ${
                    isHidden
                      ? "border-line bg-surface text-subtle"
                      : "border-line bg-surface text-fg"
                  }`}
                >
                  <svg width="12" height="12" aria-hidden>
                    <rect
                      width="12"
                      height="12"
                      rx="3"
                      className={tokenClass(fn.token, "fill")}
                    />
                  </svg>
                  {fn.label || fn.expr}
                  {isHidden ? (
                    <EyeOff className="h-4 w-4" aria-hidden />
                  ) : (
                    <Eye className="h-4 w-4" aria-hidden />
                  )}
                </button>
              </li>
            );
          })}
        </ul>
      ) : null}

      {/* 可动参数：拖动后本地重采样并重绘 */}
      {interactive && paramList.length ? (
        <div className="flex flex-col gap-3" data-testid="figure-params">
          {paramList.map((param) => (
            <Slider
              key={param.name}
              label={param.label || param.name}
              value={paramValues[param.name] ?? param.value}
              min={param.min}
              max={param.max}
              step={param.step}
              unit={param.unit}
              onChange={(value) => handleParamChange(param, value)}
            />
          ))}
        </div>
      ) : null}
    </div>
  );
}
