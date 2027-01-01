"use client";

import { Palette } from "lucide-react";

import { THEMES, useTheme } from "@/lib/theme";

/**
 * 主题切换：4 套配色，选中项存 localStorage。
 * 用 <details> 做下拉，不引库也能键盘可达。
 */
export function ThemeSwitcher() {
  const { theme, setTheme } = useTheme();

  return (
    <details className="group relative">
      <summary
        aria-label="切换配色"
        className="tap flex h-10 w-10 cursor-pointer list-none items-center justify-center rounded-pill border border-line bg-surface text-muted transition-colors hover:text-fg"
      >
        <Palette className="h-4 w-4" />
      </summary>
      <div className="absolute right-0 z-40 mt-2 w-64 rounded-lg border border-line bg-surface p-2 shadow-float">
        <p className="px-2 py-1 text-xs text-subtle">配色方案（2 深 2 浅）</p>
        {THEMES.map((item) => {
          const active = item.id === theme;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => setTheme(item.id)}
              aria-pressed={active}
              className={`tap flex w-full items-center gap-3 rounded-md px-2.5 py-2 text-left transition-colors ${
                active ? "bg-primary-soft" : "hover:bg-fg/5"
              }`}
            >
              <span className="flex shrink-0 items-center -space-x-1">
                {item.swatch.map((color) => (
                  <span
                    key={color}
                    style={{ backgroundColor: color }}
                    className="h-5 w-5 rounded-full border border-line"
                  />
                ))}
              </span>
              <span className="min-w-0">
                <span className="block text-sm font-medium text-fg">
                  {item.name}
                  {item.dark ? " · 深色" : " · 浅色"}
                </span>
                <span className="block truncate text-xs text-muted">{item.desc}</span>
              </span>
            </button>
          );
        })}
      </div>
    </details>
  );
}
