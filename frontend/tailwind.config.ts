import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#1B2440",
        brand: {
          DEFAULT: "#2F6BFF",
          soft: "#EAF1FF",
          dark: "#1E4FD8",
        },
        // 学习机风格的辅助色：每个学科/功能一个主色
        tone: {
          blue: "#2F6BFF",
          orange: "#FF8A3D",
          green: "#2BC67D",
          purple: "#7C5CFF",
          pink: "#FF5D8F",
          yellow: "#FFC53D",
        },
        surface: {
          DEFAULT: "#F2F5FB",
          card: "#FFFFFF",
          line: "#E6ECF7",
        },
      },
      borderRadius: {
        tile: "1.5rem",
        card: "1.25rem",
        pill: "9999px",
      },
      boxShadow: {
        tile: "0 8px 24px rgba(47, 107, 255, 0.08)",
        float: "0 14px 32px rgba(27, 36, 64, 0.12)",
        press: "0 2px 8px rgba(47, 107, 255, 0.18)",
      },
      fontSize: {
        // 面向中学生的可读性下限：正文不小于 16px
        base: ["1rem", { lineHeight: "1.7" }],
      },
      keyframes: {
        "fade-up": {
          "0%": { opacity: "0", transform: "translateY(12px)" },
          "100%": { opacity: "1", transform: "translateY(0)" },
        },
        "scale-in": {
          "0%": { opacity: "0", transform: "scale(0.92)" },
          "100%": { opacity: "1", transform: "scale(1)" },
        },
        shimmer: {
          "0%": { backgroundPosition: "-200% 0" },
          "100%": { backgroundPosition: "200% 0" },
        },
        "stripe-slide": {
          "0%": { backgroundPosition: "0 0" },
          "100%": { backgroundPosition: "32px 0" },
        },
        "pop-star": {
          "0%": { opacity: "0", transform: "scale(0.4) rotate(-20deg)" },
          "60%": { opacity: "1", transform: "scale(1.15) rotate(6deg)" },
          "100%": { opacity: "1", transform: "scale(1) rotate(0)" },
        },
        ripple: {
          "0%": { transform: "scale(0)", opacity: "0.45" },
          "100%": { transform: "scale(3.2)", opacity: "0" },
        },
        "check-draw": {
          "0%": { strokeDashoffset: "32" },
          "100%": { strokeDashoffset: "0" },
        },
      },
      animation: {
        "fade-up": "fade-up 0.45s cubic-bezier(0.22, 1, 0.36, 1) both",
        "scale-in": "scale-in 0.3s cubic-bezier(0.22, 1, 0.36, 1) both",
        shimmer: "shimmer 1.6s linear infinite",
        "stripe-slide": "stripe-slide 1s linear infinite",
        "pop-star": "pop-star 0.5s cubic-bezier(0.22, 1, 0.36, 1) both",
        ripple: "ripple 0.6s ease-out forwards",
        "check-draw": "check-draw 0.35s ease-out forwards",
      },
    },
  },
  plugins: [],
};

export default config;
