import type { ReactNode } from "react";

/** 骨架屏：加载中占位，带流动光。 */
export function Skeleton({ className = "" }: { className?: string }) {
  return <div className={`skeleton ${className}`} aria-hidden />;
}

/** 卡片骨架：标题行 + 若干正文行。 */
export function CardSkeleton({ lines = 3 }: { lines?: number }) {
  return (
    <div className="rounded-card border border-surface-line bg-white p-5 shadow-tile">
      <Skeleton className="h-5 w-1/3" />
      <div className="mt-4 space-y-2.5">
        {Array.from({ length: lines }).map((_, i) => (
          <Skeleton key={i} className={`h-3 ${i === lines - 1 ? "w-2/3" : "w-full"}`} />
        ))}
      </div>
    </div>
  );
}

/** 空态：图标 + 文案 + 可选操作。 */
export function EmptyState({
  icon = "🗂️",
  title,
  description,
  action,
}: {
  icon?: ReactNode;
  title: string;
  description?: string;
  action?: ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-card border border-dashed border-surface-line bg-white/60 px-6 py-10 text-center">
      <div className="mb-3 text-4xl">{icon}</div>
      <p className="text-lg font-semibold text-ink">{title}</p>
      {description ? <p className="mt-1 max-w-sm text-sm text-slate-500">{description}</p> : null}
      {action ? <div className="mt-4">{action}</div> : null}
    </div>
  );
}
