import path from "node:path";

import { defineConfig } from "vitest/config";

/**
 * 前端测试配置：jsdom 环境 + `@/` 路径别名（与 tsconfig 一致）。
 * 组件测试用 @testing-library/react + jest-dom 断言。
 */
export default defineConfig({
  // Next.js 用 automatic JSX runtime；vitest 走 esbuild，这里要单独声明
  esbuild: { jsx: "automatic", jsxImportSource: "react" },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./src/test/setup.ts"],
    include: ["src/**/*.test.{ts,tsx}"],
  },
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "./src"),
    },
  },
});
