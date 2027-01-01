import type { ReactNode } from "react";

import { ChevronRight } from "lucide-react";

/** 头像：文字缩写，不依赖图片资源。 */
export function Avatar({
  name,
  size = "md",
  tone = "primary",
}: {
  name: string;
  size?: "sm" | "md" | "lg";
  tone?: "primary" | "accent" | "info";
}) {
  const box = size === "sm" ? "h-8 w-8 text-xs" : size === "lg" ? "h-12 w-12 text-base" : "h-10 w-10 text-sm";
  const toneClass =
    tone === "accent"
      ? "bg-accent-soft text-accent"
      : tone === "info"
        ? "bg-info-soft text-info"
        : "bg-primary-soft text-primary";
  const initial = name.trim().slice(0, 1) || "学";
  return (
    <span
      aria-hidden
      className={`inline-flex items-center justify-center rounded-full font-semibold ${box} ${toneClass}`}
    >
      {initial}
    </span>
  );
}

/** 键盘按键提示。 */
export function Kbd({ children }: { children: ReactNode }) {
  return (
    <kbd className="inline-flex h-6 min-w-6 items-center justify-center rounded border border-line bg-surface-2 px-1.5 font-mono text-xs text-muted">
      {children}
    </kbd>
  );
}

/** 分隔线：可带文字。 */
export function Divider({ label }: { label?: string }) {
  if (!label) return <hr className="border-line" />;
  return (
    <div className="flex items-center gap-3 text-xs text-subtle">
      <span className="h-px flex-1 bg-line" />
      {label}
      <span className="h-px flex-1 bg-line" />
    </div>
  );
}

/** 面包屑：层级超过两层时用，别让用户迷路。 */
export function Breadcrumb({
  items,
}: {
  items: { label: string; href?: string; onClick?: () => void }[];
}) {
  return (
    <nav aria-label="面包屑" className="flex flex-wrap items-center gap-1 text-sm text-muted">
      {items.map((item, index) => {
        const last = index === items.length - 1;
        return (
          <span key={`${item.label}-${index}`} className="inline-flex items-center gap-1">
            {item.href || item.onClick ? (
              <a
                href={item.href}
                onClick={(e) => {
                  if (item.onClick) {
                    e.preventDefault();
                    item.onClick();
                  }
                }}
                className="transition-colors hover:text-fg"
              >
                {item.label}
              </a>
            ) : (
              <span className={last ? "text-fg" : undefined}>{item.label}</span>
            )}
            {last ? null : <ChevronRight aria-hidden className="h-3.5 w-3.5 text-subtle" />}
          </span>
        );
      })}
    </nav>
  );
}

/** 分页：只有超过一页时才显示。 */
export function Pagination({
  page,
  pageCount,
  onChange,
}: {
  page: number;
  pageCount: number;
  onChange: (next: number) => void;
}) {
  if (pageCount <= 1) return null;
  const pages = Array.from({ length: pageCount }, (_, i) => i + 1);
  return (
    <nav aria-label="分页" className="flex items-center justify-center gap-1">
      {pages.map((item) => {
        const active = item === page;
        return (
          <button
            key={item}
            type="button"
            aria-current={active ? "page" : undefined}
            onClick={() => onChange(item)}
            className={`tap h-9 min-w-9 rounded-pill px-3 text-sm tabular-nums transition-colors ${
              active
                ? "bg-primary text-primary-fg"
                : "border border-line bg-surface text-muted hover:text-fg"
            }`}
          >
            {item}
          </button>
        );
      })}
    </nav>
  );
}

/** 手风琴：原声 <details>，不引库也能折叠。 */
export function Accordion({
  title,
  children,
  defaultOpen = false,
  extra,
}: {
  title: ReactNode;
  children: ReactNode;
  defaultOpen?: boolean;
  extra?: ReactNode;
}) {
  return (
    <details
      open={defaultOpen}
      className="group rounded-md border border-line bg-surface px-4 py-3 transition-colors open:bg-surface-2"
    >
      <summary className="flex cursor-pointer list-none items-center justify-between gap-3 text-base text-fg">
        <span className="min-w-0">{title}</span>
        <span className="flex shrink-0 items-center gap-2">
          {extra}
          <ChevronRight
            aria-hidden
            className="h-4 w-4 text-muted transition-transform group-open:rotate-90"
          />
        </span>
      </summary>
      <div className="mt-3 text-base text-muted">{children}</div>
    </details>
  );
}
