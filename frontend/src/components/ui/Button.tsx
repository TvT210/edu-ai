"use client";

import type { ButtonHTMLAttributes, ReactNode } from "react";

import { Loader2 } from "lucide-react";

type Variant = "primary" | "secondary" | "soft" | "ghost" | "outline" | "danger";
type Size = "sm" | "md" | "lg";

const VARIANT_CLASS: Record<Variant, string> = {
  primary:
    "bg-primary text-primary-fg shadow-press hover:brightness-105 active:brightness-95 border border-transparent",
  secondary:
    "bg-surface-2 text-fg border border-line hover:border-line-strong hover:bg-surface",
  soft: "bg-primary-soft text-primary border border-transparent hover:brightness-95",
  ghost: "bg-transparent text-fg hover:bg-fg/5 border border-transparent",
  outline: "bg-transparent text-fg border border-line-strong hover:bg-fg/5",
  danger: "bg-danger text-white border border-transparent hover:brightness-105",
};

const SIZE_CLASS: Record<Size, string> = {
  sm: "h-9 px-3.5 text-sm gap-1.5",
  md: "h-11 px-5 text-base gap-2",
  lg: "h-12 px-7 text-lg gap-2.5",
};

/**
 * 按钮：按下缩小 + 加载态 + 图标位。
 * 颜色一律走语义令牌（primary / surface / danger…），业务代码不写死颜色。
 */
export function Button({
  children,
  variant = "primary",
  size = "md",
  loading = false,
  icon,
  iconRight,
  className = "",
  disabled,
  ...rest
}: ButtonHTMLAttributes<HTMLButtonElement> & {
  children: ReactNode;
  variant?: Variant;
  size?: Size;
  loading?: boolean;
  icon?: ReactNode;
  iconRight?: ReactNode;
}) {
  return (
    <button
      {...rest}
      disabled={disabled || loading}
      className={`tap inline-flex items-center justify-center rounded-pill font-medium select-none transition-[background-color,border-color,filter,transform] disabled:cursor-not-allowed disabled:opacity-55 ${VARIANT_CLASS[variant]} ${SIZE_CLASS[size]} ${className}`}
    >
      {loading ? <Loader2 aria-hidden className="h-4 w-4 animate-spin" /> : icon}
      {children}
      {iconRight}
    </button>
  );
}

/** 纯图标按钮：图标本身要给 aria-label。 */
export function IconButton({
  children,
  variant = "ghost",
  size = "md",
  className = "",
  ...rest
}: ButtonHTMLAttributes<HTMLButtonElement> & {
  children: ReactNode;
  variant?: Variant;
  size?: Size;
}) {
  const box = size === "sm" ? "h-9 w-9" : size === "lg" ? "h-12 w-12" : "h-10 w-10";
  return (
    <button
      {...rest}
      className={`tap inline-flex items-center justify-center rounded-pill transition-colors disabled:opacity-55 ${VARIANT_CLASS[variant]} ${box} ${className}`}
    >
      {children}
    </button>
  );
}
