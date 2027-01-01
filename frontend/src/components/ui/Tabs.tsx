"use client";

import type { ReactNode } from "react";

/**
 * 页签：受控组件，切换由外部管（方便和 URL / 请求联动）。
 */
export function Tabs({
  items,
  value,
  onChange,
  variant = "pill",
  className = "",
}: {
  items: { key: string; label: string; icon?: ReactNode; badge?: ReactNode }[];
  value: string;
  onChange: (key: string) => void;
  variant?: "pill" | "underline";
  className?: string;
}) {
  if (variant === "underline") {
    return (
      <div className={`flex items-center gap-1 border-b border-line ${className}`} role="tablist">
        {items.map((item) => {
          const active = item.key === value;
          return (
            <button
              key={item.key}
              type="button"
              role="tab"
              aria-selected={active}
              onClick={() => onChange(item.key)}
              className={`tap relative inline-flex items-center gap-2 px-4 py-2.5 text-base transition-colors ${
                active ? "text-fg" : "text-muted hover:text-fg"
              }`}
            >
              {item.icon}
              {item.label}
              {item.badge}
              {active ? (
                <span className="absolute inset-x-3 -bottom-px h-0.5 rounded-pill bg-primary" />
              ) : null}
            </button>
          );
        })}
      </div>
    );
  }

  return (
    <div
      role="tablist"
      className={`inline-flex flex-wrap items-center gap-1 rounded-pill border border-line bg-surface-2 p-1 ${className}`}
    >
      {items.map((item) => {
        const active = item.key === value;
        return (
          <button
            key={item.key}
            type="button"
            role="tab"
            aria-selected={active}
            onClick={() => onChange(item.key)}
            className={`tap inline-flex items-center gap-2 rounded-pill px-4 py-1.5 text-base transition-colors ${
              active
                ? "bg-surface text-fg shadow-soft"
                : "text-muted hover:text-fg"
            }`}
          >
            {item.icon}
            {item.label}
            {item.badge}
          </button>
        );
      })}
    </div>
  );
}

/** 分段控制器：少量互斥选项（学科、难度、视图切换）。 */
export function Segmented<T extends string>({
  options,
  value,
  onChange,
  size = "md",
}: {
  options: { value: T; label: string; icon?: ReactNode }[];
  value: T;
  onChange: (next: T) => void;
  size?: "sm" | "md";
}) {
  const pad = size === "sm" ? "px-3 py-1 text-sm" : "px-3.5 py-1.5 text-base";
  return (
    <div className="inline-flex flex-wrap items-center gap-1 rounded-pill border border-line bg-surface-2 p-1">
      {options.map((option) => {
        const active = option.value === value;
        return (
          <button
            key={option.value}
            type="button"
            aria-pressed={active}
            onClick={() => onChange(option.value)}
            className={`tap inline-flex items-center gap-1.5 rounded-pill ${pad} transition-colors ${
              active ? "bg-primary text-primary-fg" : "text-muted hover:text-fg"
            }`}
          >
            {option.icon}
            {option.label}
          </button>
        );
      })}
    </div>
  );
}
