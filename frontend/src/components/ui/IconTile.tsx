"use client";

import type { ReactNode } from "react";

import { useCountUp } from "@/lib/hooks";

type Tone = "blue" | "orange" | "green" | "purple" | "pink" | "yellow";

const TILE_TONE: Record<Tone, string> = {
  blue: "bg-tone-blue/10 text-tone-blue",
  orange: "bg-tone-orange/10 text-tone-orange",
  green: "bg-tone-green/10 text-tone-green",
  purple: "bg-tone-purple/10 text-tone-purple",
  pink: "bg-tone-pink/10 text-tone-pink",
  yellow: "bg-tone-yellow/15 text-amber-600",
};

/**
 * 功能入口大图标卡：学习机风格，按下缩小 + 悬浮抬升 + 错峰入场。
 */
export function IconTile({
  icon,
  title,
  subtitle,
  tone = "blue",
  delay = 0,
  onClick,
  href,
  badge,
}: {
  icon: ReactNode;
  title: string;
  subtitle?: string;
  tone?: Tone;
  delay?: number;
  onClick?: () => void;
  href?: string;
  badge?: ReactNode;
}) {
  const inner = (
    <>
      <div className="flex items-start justify-between">
        <span className={`flex h-14 w-14 items-center justify-center rounded-2xl text-3xl ${TILE_TONE[tone]}`}>
          {icon}
        </span>
        {badge}
      </div>
      <p className="mt-4 text-lg font-semibold text-ink">{title}</p>
      {subtitle ? <p className="mt-1 text-sm text-slate-500">{subtitle}</p> : null}
    </>
  );

  const className =
    "enter tap lift block rounded-tile border border-surface-line bg-surface-card p-5 text-left shadow-tile";
  const style = delay ? { animationDelay: `${delay}ms` } : undefined;

  if (href) {
    return (
      <a href={href} className={className} style={style}>
        {inner}
      </a>
    );
  }
  return (
    <button type="button" onClick={onClick} className={className} style={style}>
      {inner}
    </button>
  );
}

/** 统计卡：数字滚动 + 涨跌提示。 */
export function StatCard({
  label,
  value,
  unit = "",
  delta,
  tone = "blue",
  delay = 0,
}: {
  label: string;
  value: number;
  unit?: string;
  delta?: number;
  tone?: Tone;
  delay?: number;
}) {
  const shown = useCountUp(value, 900);
  const up = (delta ?? 0) >= 0;

  return (
    <div
      style={delay ? { animationDelay: `${delay}ms` } : undefined}
      className="enter rounded-card border border-surface-line bg-surface-card p-4 shadow-tile"
    >
      <p className="text-sm text-slate-500">{label}</p>
      <p className="mt-1 flex items-baseline gap-1">
        <span className={`text-2xl font-bold ${TILE_TONE[tone].split(" ").pop()}`}>{shown}</span>
        {unit ? <span className="text-sm text-slate-500">{unit}</span> : null}
      </p>
      {delta !== undefined ? (
        <p className={`mt-1 text-xs ${up ? "text-tone-green" : "text-tone-pink"}`}>
          {up ? "▲" : "▼"} {Math.abs(delta)}% 较上周
        </p>
      ) : null}
    </div>
  );
}
