import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#0f172a",
        brand: {
          DEFAULT: "#2563eb",
          soft: "#eff6ff",
        },
      },
      fontSize: {
        // 面向中学生的可读性下限：正文不小于 16px
        base: ["1rem", { lineHeight: "1.7" }],
      },
    },
  },
  plugins: [],
};

export default config;
