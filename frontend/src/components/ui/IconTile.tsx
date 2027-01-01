"use client";

import Link from "next/link";
import type { ReactNode } from "react";

import { ArrowDownRight, ArrowUpRight } from "lucide-react";

import { useCountUp } from "@/lib/hooks";

type Tone = "primary" | "accent" | "success" | "warning" | "danger" | "info";

const TONE_CLASS: Record<Tone, string> = {
  primary: "bg-primary-soft text-primary",
  accent: "bg-accent-soft text-accent",
  success: "bg-success-soft text-success",
  warning: "bg-warning-soft text-warning",
  danger: "bg-danger-soft text-danger",
  info: "bg-info-soft text-info",
};

/**
 * 功能入口卡：图标 + 标题 + 副标题，可点击（Link 或按钮）。
 * 学习系统里用它做"我今天要干什么"的入口，不是纯装饰。
 */
export function IconTile({
  icon,
  title,
  subtitle,
  tone = "primary",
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
      <div className="flex items-start justify-between gap-2">
        <span
          className={`flex h-12 w-12 items-center justify-center rounded-md transition-transform duration-200 group-hover:scale-105 ${TONE_CLASS[tone]}`}
        >
          {icon}
        </span>
        {badge}
      </div>
      <p className="mt-4 text-lg font-semibold text-fg">{title}</p>
      {subtitle ? <p className="mt-1 text-sm text-muted">{subtitle}</p> : null}
    </>
  );

  const className =
    "enter tap lift group block rounded-lg border border-line bg-surface p-5 text-left shadow-soft";
  const style = delay ? { animationDelay: `${delay}ms` } : undefined;

  if (href) {
    return (
      <Link href={href} className={className} style={style}>
        {inner}
      </Link>
    );
  }
  return (
    <button type="button" onClick={onClick} className={className} style={style}>
      {inner}
    </button>
  );
}

/** 统计卡：数字滚动 + 涨跌提示（涨跌用箭头 + 文案，不只靠颜色）。 */
export function StatCard({
  label,
  value,
  unit = "",
  delta,
  deltaLabel = "较上周",
  tone = "primary",
  icon,
  delay = 0,
}: {
  label: string;
  value: number;
  unit?: string;
  delta?: number;
  deltaLabel?: string;
  tone?: Tone;
  icon?: ReactNode;
  delay?: number;
}) {
  const shown = useCountUp(value, 900);
  const up = (delta ?? 0) >= 0;

  return (
    <div
      style={delay ? { animationDelay: `${delay}ms` } : undefined}
      className="enter rounded-lg border border-line bg-surface p-4 shadow-soft"
    >
      <div className="flex items-center justify-between gap-2">
        <p className="text-sm text-muted">{label}</p>
        {icon ? <span className={`rounded-md p-1.5 ${TONE_CLASS[tone]}`}>{icon}</span> : null}
      </div>
      <p className="mt-1.5 flex items-baseline gap-1">
        <span className="text-2xl font-bold tabular-nums text-fg">{shown}</span>
        {unit ? <span className="text-sm text-muted">{unit}</span> : null}
      </p>
      {delta !== undefined ? (
        <p
          className={`mt-1 inline-flex items-center gap-0.5 text-xs ${
            up ? "text-success" : "text-danger"
          }`}
        >
          {up ? (
            <ArrowUpRight aria-hidden className="h-3.5 w-3.5" />
          ) : (
            <ArrowDownRight aria-hidden className="h-3.5 w-3.5" />
          )}
          {Math.abs(delta)}% {deltaLabel}
        </p>
      ) : null}
    </div>
  );
}
