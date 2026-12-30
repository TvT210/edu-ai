import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "中学 AI 学习平台",
  description: "资料 · 批改解析 · 智能组卷 · 教学工具 · 学情分析",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="zh-CN">
      <body className="min-h-screen">{children}</body>
    </html>
  );
}
