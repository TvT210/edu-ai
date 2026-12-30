import type { ReactNode } from "react";

/**
 * 共享卡片（由 A 冻结，既有导出只增不改）。
 * interactive：可点击态（按下缩小 + 悬浮抬升）；
 * delay：入场错峰延迟（毫秒）。
 */
export function Card({
  title,
  extra,
  children,
  className = "",
  interactive = false,
  delay = 0,
}: {
  title?: ReactNode;
  extra?: ReactNode;
  children: ReactNode;
  className?: string;
  interactive?: boolean;
  delay?: number;
}) {
  return (
    <section
      style={delay ? { animationDelay: `${delay}ms` } : undefined}
      className={`enter rounded-card border border-surface-line bg-surface-card shadow-tile ${
        interactive ? "tap lift cursor-pointer" : ""
      } ${className}`}
    >
      {title ? (
        <header className="flex items-center justify-between border-b border-surface-line px-5 py-3">
          <h2 className="text-lg font-semibold">{title}</h2>
          {extra}
        </header>
      ) : null}
      <div className="px-5 py-4">{children}</div>
    </section>
  );
}
