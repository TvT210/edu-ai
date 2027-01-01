import type { ReactNode } from "react";

type Variant = "solid" | "glass" | "outline" | "ghost" | "highlight";
type Padding = "none" | "sm" | "md" | "lg";

const VARIANT_CLASS: Record<Variant, string> = {
  solid: "bg-surface border border-line shadow-soft",
  glass: "glass shadow-soft",
  outline: "bg-transparent border border-line",
  ghost: "bg-transparent border border-transparent",
  highlight: "bg-surface border border-line shadow-soft hairline",
};

const PADDING_CLASS: Record<Padding, string> = {
  none: "p-0",
  sm: "p-3.5",
  md: "p-5",
  lg: "p-7",
};

/**
 * 卡片：默认实心卡；玻璃卡用于浮层；highlight 用于"重点卡"（顶部渐变描边）。
 * 悬浮抬升用 `interactive`，入场错峰用 `delay`（毫秒）。
 */
export function Card({
  title,
  description,
  extra,
  footer,
  children,
  className = "",
  variant = "solid",
  padding = "md",
  interactive = false,
  delay = 0,
}: {
  title?: ReactNode;
  description?: ReactNode;
  extra?: ReactNode;
  footer?: ReactNode;
  children: ReactNode;
  className?: string;
  variant?: Variant;
  padding?: Padding;
  interactive?: boolean;
  delay?: number;
}) {
  const hasHeader = Boolean(title || extra || description);

  return (
    <section
      style={delay ? { animationDelay: `${delay}ms` } : undefined}
      className={`enter rounded-lg ${VARIANT_CLASS[variant]} ${interactive ? "lift cursor-pointer" : ""} ${className}`}
    >
      {hasHeader ? (
        <header className="flex items-start justify-between gap-3 border-b border-line/70 px-5 py-3.5">
          <div className="min-w-0">
            {title ? <h2 className="truncate text-title font-semibold text-fg">{title}</h2> : null}
            {description ? <p className="mt-0.5 text-sm text-muted">{description}</p> : null}
          </div>
          {extra ? <div className="shrink-0">{extra}</div> : null}
        </header>
      ) : null}
      <div className={PADDING_CLASS[padding]}>{children}</div>
      {footer ? (
        <footer className="border-t border-line/70 px-5 py-3 text-sm text-muted">{footer}</footer>
      ) : null}
    </section>
  );
}
