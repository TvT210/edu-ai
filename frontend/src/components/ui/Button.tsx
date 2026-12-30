"use client";

import { useRef, useState, type ButtonHTMLAttributes, type ReactNode } from "react";

type Variant = "primary" | "soft" | "ghost";
type Size = "sm" | "md" | "lg";

const VARIANT_CLASS: Record<Variant, string> = {
  primary: "bg-brand text-white shadow-press hover:bg-brand-dark",
  soft: "bg-brand-soft text-brand hover:bg-brand/15",
  ghost: "bg-transparent text-ink hover:bg-slate-100",
};

const SIZE_CLASS: Record<Size, string> = {
  sm: "h-9 px-3 text-sm rounded-pill",
  md: "h-11 px-5 text-base rounded-pill",
  lg: "h-13 px-7 text-lg rounded-pill",
};

type Ripple = { id: number; x: number; y: number };

/**
 * 共享按钮：按下缩小 + 点击涟漪 + 加载态。
 * 归属 A 冻结的共享层，既有导出只增不改。
 */
export function Button({
  children,
  variant = "primary",
  size = "md",
  loading = false,
  className = "",
  onPointerDown,
  disabled,
  ...rest
}: ButtonHTMLAttributes<HTMLButtonElement> & {
  children: ReactNode;
  variant?: Variant;
  size?: Size;
  loading?: boolean;
}) {
  const [ripples, setRipples] = useState<Ripple[]>([]);
  const seq = useRef(0);

  const handlePointerDown = (e: React.PointerEvent<HTMLButtonElement>) => {
    onPointerDown?.(e);
    if (disabled || loading) return;
    const rect = e.currentTarget.getBoundingClientRect();
    const id = ++seq.current;
    setRipples((prev) => [...prev, { id, x: e.clientX - rect.left, y: e.clientY - rect.top }]);
    setTimeout(() => setRipples((prev) => prev.filter((r) => r.id !== id)), 620);
  };

  return (
    <button
      {...rest}
      disabled={disabled || loading}
      onPointerDown={handlePointerDown}
      className={`tap relative inline-flex items-center justify-center gap-2 overflow-hidden font-medium select-none disabled:cursor-not-allowed disabled:opacity-60 ${VARIANT_CLASS[variant]} ${SIZE_CLASS[size]} ${className}`}
    >
      {loading ? (
        <span
          aria-hidden
          className="h-4 w-4 animate-spin rounded-full border-2 border-current border-t-transparent"
        />
      ) : null}
      {children}
      {ripples.map((r) => (
        <span
          key={r.id}
          aria-hidden
          style={{ left: r.x - 20, top: r.y - 20 }}
          className="pointer-events-none absolute h-10 w-10 rounded-full bg-white/50 animate-ripple"
        />
      ))}
    </button>
  );
}
