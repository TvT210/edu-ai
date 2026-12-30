"use client";

import { useState } from "react";

/**
 * 底部导航（学习机风格）：当前项高亮 + 指示点 + 点击缩放。
 */
export function BottomNav({
  items,
  activeKey,
  onChange,
}: {
  items: { key: string; label: string; icon: string }[];
  activeKey: string;
  onChange?: (key: string) => void;
}) {
  return (
    <nav
      aria-label="主导航"
      className="fixed inset-x-0 bottom-0 z-20 mx-auto max-w-3xl px-4 pb-3"
    >
      <ul className="flex items-center justify-around rounded-pill border border-surface-line bg-white/95 px-2 py-2 shadow-float backdrop-blur">
        {items.map((item) => {
          const active = item.key === activeKey;
          return (
            <li key={item.key}>
              <button
                type="button"
                onClick={() => onChange?.(item.key)}
                className={`tap flex flex-col items-center gap-0.5 rounded-pill px-5 py-1.5 transition-colors ${
                  active ? "bg-brand-soft text-brand" : "text-slate-500 hover:text-ink"
                }`}
              >
                <span className="text-xl leading-none">{item.icon}</span>
                <span className="text-xs font-medium">{item.label}</span>
                <span
                  className={`h-1 w-1 rounded-full transition-all ${
                    active ? "w-4 bg-brand" : "bg-transparent"
                  }`}
                />
              </button>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}

/**
 * 任务条目：勾选有打勾动画 + 星星弹出；未完成时带进度条。
 */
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
    <div className="flex items-center gap-3 rounded-card border border-surface-line bg-white p-3.5 shadow-sm transition-colors hover:border-brand/30">
      <button
        type="button"
        onClick={toggle}
        aria-pressed={done}
        aria-label={done ? "标记为未完成" : "标记为已完成"}
        className="tap relative flex h-9 w-9 shrink-0 items-center justify-center rounded-full border-2 border-slate-200 bg-white transition-colors data-[done=true]:border-tone-green data-[done=true]:bg-tone-green"
        data-done={done}
      >
        <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none">
          <path
            d="M5 12.5l4.5 4.5L19 7.5"
            stroke="white"
            strokeWidth="3"
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeDasharray="32"
            className={done ? "animate-check-draw" : "opacity-0"}
          />
        </svg>
        {done ? (
          <span aria-hidden className="absolute -top-2 -right-1 text-base animate-pop-star">
            ⭐
          </span>
        ) : null}
      </button>

      <div className="min-w-0 flex-1">
        <p className={`truncate font-medium ${done ? "text-slate-400 line-through" : "text-ink"}`}>
          {title}
        </p>
        {subtitle ? <p className="truncate text-sm text-slate-500">{subtitle}</p> : null}
        {!done && progress !== undefined ? (
          <div className="mt-2 h-1.5 w-full overflow-hidden rounded-pill bg-slate-100">
            <div
              style={{ width: `${progress}%` }}
              className="h-full rounded-pill bg-tone-blue transition-[width] duration-700 ease-out"
            />
          </div>
        ) : null}
      </div>

      {done ? <span className="shrink-0 text-sm font-semibold text-tone-green">已完成</span> : null}
    </div>
  );
}
