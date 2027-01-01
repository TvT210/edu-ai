import type { Metadata } from "next";

import { AppBackground } from "@/components/domain/shell/AppBackground";
import { ToastProvider } from "@/components/ui";
import { ThemeProvider, themeInitScript } from "@/lib/theme";

import "./globals.css";

export const metadata: Metadata = {
  title: "中学 AI 学习平台",
  description: "资料 · 批改解析 · 智能组卷 · 教学工具 · 学情分析",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="zh-CN" suppressHydrationWarning>
      <head>
        {/* 首屏防闪烁：React 接管前先把主题写到 <html data-theme> */}
        <script dangerouslySetInnerHTML={{ __html: themeInitScript }} />
      </head>
      <body className="min-h-screen">
        <ThemeProvider>
          <ToastProvider>
            <AppBackground />
            {children}
          </ToastProvider>
        </ThemeProvider>
      </body>
    </html>
  );
}
