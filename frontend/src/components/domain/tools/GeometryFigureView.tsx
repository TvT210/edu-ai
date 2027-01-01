"use client";

import type { GeometrySpecOut } from "@/lib/types";

import {
  CANVAS_HEIGHT,
  CANVAS_WIDTH,
  plotBox,
  projectPoint,
  type GraphAxes,
} from "./graphMath";

/**
 * 几何示意图渲染（纯 SVG）。
 *
 * 服务端已经把图形算成了 points / edges / labels，这里只做投影绘制，
 * 不在前端做任何几何计算。颜色走语义令牌 class，深浅主题都能看清。
 */
export function GeometryFigureView({ spec }: { spec: GeometrySpecOut }) {
  const box = plotBox();
  const axes: GraphAxes = {
    x: { min: spec.axes.x.min, max: spec.axes.x.max },
    y: { min: spec.axes.y.min, max: spec.axes.y.max },
  };

  const projected = spec.points.map((point) => projectPoint(point, axes, box));
  const isCircle = spec.kind === "circle";

  return (
    <svg
      viewBox={`0 0 ${CANVAS_WIDTH} ${CANVAS_HEIGHT}`}
      className="w-full"
      role="img"
      aria-label={`${spec.kind} 几何示意图`}
    >
      <rect
        x={box.left}
        y={box.top}
        width={box.width}
        height={box.height}
        rx="12"
        className="fill-surface-2 stroke-line"
      />

      {/* 圆：服务端给的点已经按圆周顺序，连成闭合折线即可 */}
      {isCircle && projected.length ? (
        <path
          d={`${projected
            .map((point, index) => `${index === 0 ? "M" : "L"}${point.x.toFixed(2)},${point.y.toFixed(2)}`)
            .join(" ")} Z`}
          className="fill-primary stroke-primary"
          fillOpacity={0.1}
          strokeWidth="2.5"
          strokeLinejoin="round"
        />
      ) : null}

      {/* 其它图形：按 edges 连线 */}
      {!isCircle
        ? spec.edges.map((edge) => {
            const from = projected[edge.from];
            const to = projected[edge.to];
            if (!from || !to) return null;
            return (
              <line
                key={`edge-${edge.from}-${edge.to}`}
                x1={from.x}
                y1={from.y}
                x2={to.x}
                y2={to.y}
                className="stroke-primary"
                strokeWidth="2.5"
                strokeLinecap="round"
              />
            );
          })
        : null}

      {/* 顶点 */}
      {!isCircle
        ? projected.map((point, index) => (
            <circle
              key={`point-${index}`}
              cx={point.x}
              cy={point.y}
              r="5"
              className="fill-warning stroke-fg"
              strokeWidth="1.2"
            />
          ))
        : null}

      {/* 标签 */}
      {spec.labels.map((label, index) => {
        const point = projectPoint([label.x, label.y], axes, box);
        return (
          <text
            key={`label-${index}`}
            x={point.x + 8}
            y={point.y - 8}
            fontSize="14"
            className="fill-fg stroke-surface"
            strokeWidth="3"
            paintOrder="stroke"
          >
            {label.text}
          </text>
        );
      })}
    </svg>
  );
}
