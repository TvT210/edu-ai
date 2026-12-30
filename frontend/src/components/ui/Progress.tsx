"use client";

import { useCountUp } from "@/lib/hooks";

type Tone = "blue" | "orange" | "green" | "purple" | "pink" | "yellow";

const TONE_CLASS: Record<Tone, string> = {
  blue: "bg-tone-blue",
  orange: "bg-tone-orange",
  green: "bg-tone-green",
  purple: "bg-tone-purple",
  pink: "bg-tone-pink",
  yellow: "bg-tone-yellow",
};

/** 描边类必须写成字面量，Tailwind 才扫描得到（不能用字符串拼接）。 */
const STROKE_CLASS: Record<Tone, string> = {
  blue: "stroke-tone-blue",
  orange: "stroke-tone-orange",
  green: "stroke-tone-green",
  purple: "stroke-tone-purple",
  pink: "stroke-tone-pink",
  yellow: "stroke-tone-yellow",
};

/**
 * 线性进度条：宽度缓动 + 流动条纹 + 数字滚动。
 * active=true 时显示流动条纹（表示"进行中"），false 时是静止的完成态。
 */
export function Progress({
  value,
  tone = "blue",
  active = true,
  label,
  showPercent = true,
  className = "",
}: {
  value: number;
  tone?: Tone;
  active?: boolean;
  label?: string;
  showPercent?: boolean;
  className?: string;
}) {
  const clamped = Math.max(0, Math.min(100, value));
  const shown = useCountUp(clamped, 800);

  return (
    <div className={className}>
      {label || showPercent ? (
        <div className="mb-1.5 flex items-center justify-between text-sm text-slate-500">
          <span>{label}</span>
          {showPercent ? <span className="font-semibold text-ink">{shown}%</span> : null}
        </div>
      ) : null}
      <div
        role="progressbar"
        aria-valuenow={clamped}
        aria-valuemin={0}
        aria-valuemax={100}
        className="h-3 w-full overflow-hidden rounded-pill bg-slate-100"
      >
        <div
          style={{ width: `${clamped}%` }}
          className={`h-full rounded-pill transition-[width] duration-700 ease-out ${TONE_CLASS[tone]} ${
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
  tone = "blue",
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
    <div className="relative inline-flex items-center justify-center" style={{ width: size, height: size }}>
      <svg width={size} height={size} className="-rotate-90">
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          strokeWidth={stroke}
          className="stroke-slate-100"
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
        <span className="text-2xl font-bold text-ink">{shown}%</span>
        {label ? <span className="text-xs text-slate-500">{label}</span> : null}
      </div>
    </div>
  );
}
