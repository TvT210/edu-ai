import type { Config } from "tailwindcss";

/**
 * 设计系统 v2 的 Tailwind 映射。
 * 颜色全部走语义令牌（见 src/app/globals.css），业务代码里**不允许**写死颜色。
 */
const token = (name: string) => `rgb(var(--${name}) / <alpha-value>)`;

const config: Config = {
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        bg: token("bg"),
        surface: {
          DEFAULT: token("surface"),
          2: token("surface-2"),
        },
        line: {
          DEFAULT: token("line"),
          strong: token("line-strong"),
        },
        fg: token("fg"),
        muted: token("muted"),
        subtle: token("subtle"),
        primary: {
          DEFAULT: token("primary"),
          fg: token("primary-fg"),
          soft: token("primary-soft"),
        },
        accent: {
          DEFAULT: token("accent"),
          fg: token("accent-fg"),
          soft: token("accent-soft"),
        },
        success: {
          DEFAULT: token("success"),
          soft: token("success-soft"),
        },
        warning: {
          DEFAULT: token("warning"),
          soft: token("warning-soft"),
        },
        danger: {
          DEFAULT: token("danger"),
          soft: token("danger-soft"),
        },
        info: {
          DEFAULT: token("info"),
          soft: token("info-soft"),
        },
        ring: token("ring"),
      },
      borderRadius: {
        sm: "0.625rem",
        md: "0.875rem",
        lg: "1.25rem",
        xl: "1.75rem",
        pill: "9999px",
      },
      boxShadow: {
        soft: "0 8px 24px -12px rgb(var(--shadow-color) / var(--shadow-strength))",
        float: "0 18px 40px -16px rgb(var(--shadow-color) / calc(var(--shadow-strength) * 1.6))",
        press: "0 2px 10px -2px rgb(var(--primary) / 0.35)",
      },
      fontSize: {
        // 面向中学生的可读性下限：正文不小于 16px
        base: ["1rem", { lineHeight: "1.7" }],
        display: ["2rem", { lineHeight: "1.25", letterSpacing: "-0.02em" }],
        title: ["1.375rem", { lineHeight: "1.35", letterSpacing: "-0.01em" }],
      },
      keyframes: {
        "fade-up": {
          "0%": { opacity: "0", transform: "translateY(10px)" },
          "100%": { opacity: "1", transform: "translateY(0)" },
        },
        "scale-in": {
          "0%": { opacity: "0", transform: "scale(0.96)" },
          "100%": { opacity: "1", transform: "scale(1)" },
        },
        "float-slow": {
          "0%,100%": { transform: "translateY(0)" },
          "50%": { transform: "translateY(-6px)" },
        },
        shimmer: {
          "0%": { backgroundPosition: "-200% 0" },
          "100%": { backgroundPosition: "200% 0" },
        },
        "pulse-soft": {
          "0%,100%": { opacity: "1" },
          "50%": { opacity: "0.55" },
        },
        "stripe-slide": {
          "0%": { backgroundPosition: "0 0" },
          "100%": { backgroundPosition: "32px 0" },
        },
      },
      animation: {
        "fade-up": "fade-up 0.45s cubic-bezier(0.22, 1, 0.36, 1) both",
        "scale-in": "scale-in 0.3s cubic-bezier(0.22, 1, 0.36, 1) both",
        "float-slow": "float-slow 6s ease-in-out infinite",
        shimmer: "shimmer 1.6s linear infinite",
        "pulse-soft": "pulse-soft 2.4s ease-in-out infinite",
        "stripe-slide": "stripe-slide 1s linear infinite",
      },
    },
  },
  plugins: [],
};

export default config;
