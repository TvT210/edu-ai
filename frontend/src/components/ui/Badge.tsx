import type { ReactNode } from "react";

import { Sparkles } from "lucide-react";

type Tone = "neutral" | "primary" | "accent" | "success" | "warning" | "danger" | "info";

const TONE_CLASS: Record<Tone, string> = {
  neutral: "bg-fg/5 text-muted border-line",
  primary: "bg-primary-soft text-primary border-primary/20",
  accent: "bg-accent-soft text-accent border-accent/20",
  success: "bg-success-soft text-success border-success/20",
  warning: "bg-warning-soft text-warning border-warning/25",
  danger: "bg-danger-soft text-danger border-danger/20",
  info: "bg-info-soft text-info border-info/20",
};

/** 标签：小圆角胶囊，颜色用语义色调，不用纯色块。 */
export function Badge({
  children,
  tone = "neutral",
  icon,
  size = "md",
}: {
  children: ReactNode;
  tone?: Tone;
  icon?: ReactNode;
  size?: "sm" | "md";
}) {
  const box = size === "sm" ? "px-2 py-0.5 text-xs" : "px-2.5 py-1 text-sm";
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-pill border font-medium ${TONE_CLASS[tone]} ${box}`}
    >
      {icon}
      {children}
    </span>
  );
}

/** AI 生成内容角标：所有模型产出的文本都要带（配合"待复核"状态）。 */
export function AiBadge({ pendingReview = true }: { pendingReview?: boolean }) {
  return (
    <Badge tone="warning" icon={<Sparkles aria-hidden className="h-3.5 w-3.5" />}>
      AI 生成{pendingReview ? " · 待复核" : ""}
    </Badge>
  );
}

/** 可选中的胶囊（筛选、标签选择用）。 */
export function Chip({
  children,
  active = false,
  onClick,
  icon,
}: {
  children: ReactNode;
  active?: boolean;
  onClick?: () => void;
  icon?: ReactNode;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={active}
      className={`tap inline-flex items-center gap-1.5 rounded-pill border px-3.5 py-1.5 text-sm transition-colors ${
        active
          ? "border-primary/40 bg-primary-soft text-primary"
          : "border-line bg-surface text-muted hover:border-line-strong hover:text-fg"
      }`}
    >
      {icon}
      {children}
    </button>
  );
}
