import type { ReactNode } from "react";

/** 共享卡片组件（由 A 冻结，既有导出只增不改）。 */
export function Card({
  title,
  extra,
  children,
  className = "",
}: {
  title?: ReactNode;
  extra?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={`rounded-xl border border-slate-200 bg-white shadow-sm ${className}`}>
      {title ? (
        <header className="flex items-center justify-between border-b border-slate-100 px-5 py-3">
          <h2 className="text-lg font-semibold">{title}</h2>
          {extra}
        </header>
      ) : null}
      <div className="px-5 py-4">{children}</div>
    </section>
  );
}
