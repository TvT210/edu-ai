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
    // 整页冒烟用例在全套并发下会到 6s 左右，默认 5s 会偶发超时（单跑 2.5s 能过）
    testTimeout: 20000,
    hookTimeout: 20000,
  },
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "./src"),
    },
  },
});
