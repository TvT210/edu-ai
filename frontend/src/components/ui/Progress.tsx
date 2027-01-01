"use client";

import { useCountUp } from "@/lib/hooks";

type Tone = "primary" | "accent" | "success" | "warning" | "danger" | "info";

const FILL_CLASS: Record<Tone, string> = {
  primary: "bg-primary",
  accent: "bg-accent",
  success: "bg-success",
  warning: "bg-warning",
  danger: "bg-danger",
  info: "bg-info",
};

const STROKE_CLASS: Record<Tone, string> = {
  primary: "stroke-primary",
  accent: "stroke-accent",
  success: "stroke-success",
  warning: "stroke-warning",
  danger: "stroke-danger",
  info: "stroke-info",
};

/**
 * 线性进度条：宽度缓动 + 流动条纹（进行中）+ 数字滚动。
 * active=true 表示"进行中"（带条纹），false 是静止的完成态。
 */
export function Progress({
  value,
  tone = "primary",
  active = true,
  label,
  showPercent = true,
  className = "",
  size = "md",
}: {
  value: number;
  tone?: Tone;
  active?: boolean;
  label?: string;
  showPercent?: boolean;
  className?: string;
  size?: "sm" | "md";
}) {
  const clamped = Math.max(0, Math.min(100, value));
  const shown = useCountUp(clamped, 800);
  const height = size === "sm" ? "h-1.5" : "h-2.5";

  return (
    <div className={className}>
      {label || showPercent ? (
        <div className="mb-1.5 flex items-center justify-between text-sm text-muted">
          <span>{label}</span>
          {showPercent ? (
            <span className="font-semibold tabular-nums text-fg">{shown}%</span>
          ) : null}
        </div>
      ) : null}
      <div
        role="progressbar"
        aria-valuenow={clamped}
        aria-valuemin={0}
        aria-valuemax={100}
        className={`w-full overflow-hidden rounded-pill bg-fg/10 ${height}`}
      >
        <div
          style={{ width: `${clamped}%` }}
          className={`h-full rounded-pill transition-[width] duration-700 ease-out ${FILL_CLASS[tone]} ${
            active ? "progress-stripe" : ""
          }`}
        />
      </div>
    </div>
  );
}

/** 环形进度：SVG 描边动画 + 中心数字滚动。 */
export function ProgressRing({
  value,
  size = 108,
  stroke = 10,
  tone = "primary",
  label,
}: {
  value: number;
  size?: number;
  stroke?: number;
  tone?: Tone;
  label?: string;
}) {
  const clamped = Math.max(0, Math.min(100, value));
  const shown = useCountUp(clamped, 900);
  const radius = (size - stroke) / 2;
  const circumference = 2 * Math.PI * radius;
  const offset = circumference - (clamped / 100) * circumference;

  return (
    <div
      className="relative inline-flex items-center justify-center"
      style={{ width: size, height: size }}
    >
      <svg width={size} height={size} className="-rotate-90" aria-hidden>
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          strokeWidth={stroke}
          className="stroke-fg/10"
        />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          strokeWidth={stroke}
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={offset}
          className={`transition-[stroke-dashoffset] duration-1000 ease-out ${STROKE_CLASS[tone]}`}
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span className="text-2xl font-bold tabular-nums text-fg">{shown}%</span>
        {label ? <span className="text-xs text-muted">{label}</span> : null}
      </div>
    </div>
  );
}

/** 分段条：一次看多个占比（错因分布、题型占比用）。 */
export function Meter({
  segments,
  className = "",
}: {
  segments: { label: string; value: number; tone?: Tone }[];
  className?: string;
}) {
  const total = segments.reduce((sum, s) => sum + s.value, 0) || 1;
  return (
    <div className={className}>
      <div className="flex h-2.5 w-full overflow-hidden rounded-pill bg-fg/10">
        {segments.map((seg) => (
          <div
            key={seg.label}
            style={{ width: `${(seg.value / total) * 100}%` }}
            title={`${seg.label} ${seg.value}`}
            className={`${FILL_CLASS[seg.tone ?? "primary"]} transition-[width] duration-500`}
          />
        ))}
      </div>
      <ul className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted">
        {segments.map((seg) => (
          <li key={seg.label} className="inline-flex items-center gap-1.5">
            <span className={`h-2 w-2 rounded-full ${FILL_CLASS[seg.tone ?? "primary"]}`} />
            {seg.label}
            <span className="tabular-nums text-fg">{seg.value}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
