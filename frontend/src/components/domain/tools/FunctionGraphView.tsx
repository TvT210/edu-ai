"use client";

import type { GraphSpecOut } from "@/lib/types";

import {
  CANVAS_HEIGHT,
  CANVAS_WIDTH,
  clampToBox,
  formatTick,
  niceTicks,
  plotBox,
  projectPoint,
  projectX,
  projectY,
  toPolyline,
  xRangeOf,
  yRangeOf,
  type GraphAxes,
} from "./graphMath";

/**
 * 函数图渲染（纯 SVG，不引图表库）。
 *
 * 坐标映射规则：x 取 domain（采样区间），y 取服务端给的 axes.y，
 * 两者都线性映射到固定 viewBox 的可视区里，所以缩放窗口不会把图拉歪。
 * 所有颜色走语义令牌 class（fill-* / stroke-*），深浅两套配色都跟着主题变。
 */
export function FunctionGraphView({ spec }: { spec: GraphSpecOut }) {
  const box = plotBox();
  const xRange = xRangeOf(spec);
  const yRange = yRangeOf(spec);
  const axes: GraphAxes = { x: xRange, y: yRange };

  const xTicks = niceTicks(xRange, 6);
  const yTicks = niceTicks(yRange, 5);

  // 坐标轴位置：0 落在区间外时贴到画布边缘
  const axisY = clampToBox({ x: 0, y: projectY(0, yRange, box) }, box).y;
  const axisX = clampToBox({ x: projectX(0, xRange, box), y: 0 }, box).x;

  return (
    <svg
      viewBox={`0 0 ${CANVAS_WIDTH} ${CANVAS_HEIGHT}`}
      className="w-full"
      role="img"
      aria-label={`函数 ${spec.expr} 的图像`}
    >
      <rect
        x={box.left}
        y={box.top}
        width={box.width}
        height={box.height}
        rx="12"
        className="fill-surface-2 stroke-line"
      />

      {/* 网格线 */}
      {xTicks.map((tick) => (
        <line
          key={`grid-x-${tick}`}
          x1={projectX(tick, xRange, box)}
          y1={box.top}
          x2={projectX(tick, xRange, box)}
          y2={box.top + box.height}
          className="stroke-line"
          strokeOpacity={0.7}
        />
      ))}
      {yTicks.map((tick) => (
        <line
          key={`grid-y-${tick}`}
          x1={box.left}
          y1={projectY(tick, yRange, box)}
          x2={box.left + box.width}
          y2={projectY(tick, yRange, box)}
          className="stroke-line"
          strokeOpacity={0.7}
        />
      ))}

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
          x={projectX(tick, xRange, box)}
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
          y={projectY(tick, yRange, box) + 4}
          textAnchor="end"
          fontSize="12"
          className="fill-muted"
        >
          {formatTick(tick)}
        </text>
      ))}

      {/* 曲线 */}
      {spec.points.length ? (
        <path
          d={toPolyline(spec.points, axes, box)}
          fill="none"
          className="stroke-primary"
          strokeWidth="2.5"
          strokeLinejoin="round"
          strokeLinecap="round"
        />
      ) : (
        <text
          x={box.left + box.width / 2}
          y={box.top + box.height / 2}
          textAnchor="middle"
          fontSize="14"
          className="fill-muted"
        >
          本次没有返回曲线采样点
        </text>
      )}

      {/* 零点 */}
      {spec.zeros.map((zero, index) => {
        const point = projectPoint(zero, axes, box);
        return <circle key={`zero-${index}`} cx={point.x} cy={point.y} r="4.5" className="fill-accent" />;
      })}

      {/* 关键点：顶点 / 极值点用圆点标出，对称轴用虚线标出 */}
      {spec.key_points.map((keyPoint, index) => {
        const hasX = typeof keyPoint.x === "number";
        const hasY = typeof keyPoint.y === "number";

        if (hasX && hasY) {
          const point = projectPoint([keyPoint.x as number, keyPoint.y as number], axes, box);
          return (
            <g key={`key-${index}`}>
              <circle
                cx={point.x}
                cy={point.y}
                r="5"
                className="fill-warning stroke-fg"
                strokeWidth="1.2"
              />
              <text
                x={point.x + 8}
                y={point.y - 8}
                fontSize="13"
                className="fill-fg stroke-surface"
                strokeWidth="3"
                paintOrder="stroke"
              >
                {keyPoint.label}
              </text>
            </g>
          );
        }

        if (hasX) {
          const px = projectX(keyPoint.x as number, xRange, box);
          return (
            <g key={`key-${index}`}>
              <line
                x1={px}
                y1={box.top}
                x2={px}
                y2={box.top + box.height}
                className="stroke-warning"
                strokeWidth="1.5"
                strokeDasharray="6 5"
              />
              <text
                x={px + 6}
                y={box.top + 14}
                fontSize="13"
                className="fill-warning stroke-surface"
                strokeWidth="3"
                paintOrder="stroke"
              >
                {keyPoint.label}
              </text>
            </g>
          );
        }

        if (hasY) {
          const py = projectY(keyPoint.y as number, yRange, box);
          return (
            <g key={`key-${index}`}>
              <line
                x1={box.left}
                y1={py}
                x2={box.left + box.width}
                y2={py}
                className="stroke-warning"
                strokeWidth="1.5"
                strokeDasharray="6 5"
              />
              <text
                x={box.left + 6}
                y={py - 6}
                fontSize="13"
                className="fill-warning stroke-surface"
                strokeWidth="3"
                paintOrder="stroke"
              >
                {keyPoint.label}
              </text>
            </g>
          );
        }

        return null;
      })}

      {/* 服务端给的额外标签 */}
      {spec.labels.map((label, index) => {
        const point = projectPoint([label.x, label.y], axes, box);
        return (
          <text
            key={`label-${index}`}
            x={point.x}
            y={point.y - 6}
            fontSize="13"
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
