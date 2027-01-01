"use client";

import Link from "next/link";
import { useState, type ReactNode } from "react";

import { Check } from "lucide-react";

/**
 * 底部导航（移动端）：当前项高亮 + 指示点 + 点击缩放。
 * 桌面端用 AppShell 的侧栏，这里只在窄屏出现。
 */
export function BottomNav({
  items,
  activeKey,
  onChange,
}: {
  items: { key: string; label: string; icon: ReactNode; href?: string }[];
  activeKey: string;
  onChange?: (key: string) => void;
}) {
  return (
    <nav
      aria-label="主导航"
      className="fixed inset-x-0 bottom-0 z-20 mx-auto max-w-3xl px-4 pb-3 lg:hidden"
    >
      <ul className="flex items-center justify-around rounded-pill border border-line bg-surface/95 px-2 py-2 shadow-float backdrop-blur">
        {items.map((item) => {
          const active = item.key === activeKey;
          const inner = (
            <>
              <span className="text-xl leading-none">{item.icon}</span>
              <span className="text-xs font-medium">{item.label}</span>
              <span
                className={`h-1 rounded-full transition-all ${
                  active ? "w-4 bg-primary" : "w-1 bg-transparent"
                }`}
              />
            </>
          );
          const className = `tap flex flex-col items-center gap-0.5 rounded-pill px-5 py-1.5 transition-colors ${
            active ? "bg-primary-soft text-primary" : "text-muted hover:text-fg"
          }`;
          return (
            <li key={item.key}>
              {item.href ? (
                <Link href={item.href} className={className}>
                  {inner}
                </Link>
              ) : (
                <button type="button" onClick={() => onChange?.(item.key)} className={className}>
                  {inner}
                </button>
              )}
            </li>
          );
        })}
      </ul>
    </nav>
  );
}

/** 任务条目：勾选有打勾动画；未完成时带进度条。 */
export function TaskItem({
  title,
  subtitle,
  progress,
  defaultDone = false,
  onToggle,
}: {
  title: string;
  subtitle?: string;
  progress?: number;
  defaultDone?: boolean;
  onToggle?: (done: boolean) => void;
}) {
  const [done, setDone] = useState(defaultDone);

  const toggle = () => {
    const next = !done;
    setDone(next);
    onToggle?.(next);
  };

  return (
    <div className="flex items-center gap-3 rounded-md border border-line bg-surface p-3.5 transition-colors hover:border-line-strong">
      <button
        type="button"
        onClick={toggle}
        aria-pressed={done}
        aria-label={done ? "标记为未完成" : "标记为已完成"}
        className={`tap relative flex h-9 w-9 shrink-0 items-center justify-center rounded-full border-2 transition-colors ${
          done ? "border-success bg-success text-white" : "border-line-strong bg-surface"
        }`}
      >
        <Check aria-hidden className={`h-4 w-4 ${done ? "opacity-100" : "opacity-0"}`} />
      </button>

      <div className="min-w-0 flex-1">
        <p className={`truncate font-medium ${done ? "text-subtle line-through" : "text-fg"}`}>
          {title}
        </p>
        {subtitle ? <p className="truncate text-sm text-muted">{subtitle}</p> : null}
        {!done && progress !== undefined ? (
          <div className="mt-2 h-1.5 w-full overflow-hidden rounded-pill bg-fg/10">
            <div
              style={{ width: `${progress}%` }}
              className="h-full rounded-pill bg-primary transition-[width] duration-700 ease-out"
            />
          </div>
        ) : null}
      </div>

      {done ? <span className="shrink-0 text-sm font-semibold text-success">已完成</span> : null}
    </div>
  );
}
