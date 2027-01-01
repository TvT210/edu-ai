"use client";

import {
  BarChart3,
  BookOpen,
  ClipboardCheck,
  Compass,
  FileSpreadsheet,
  MessageCircle,
  NotebookPen,
  School,
  type LucideIcon,
} from "lucide-react";

import { Badge, IconTile } from "@/components/ui";

type EntryTone = "primary" | "accent" | "success" | "warning" | "info";

type Entry = {
  key: string;
  href: string;
  title: string;
  subtitle: string;
  icon: LucideIcon;
  tone: EntryTone;
  teacherOnly?: boolean;
};

/** 学习台入口清单：按"今天要干什么"组织，不按后端模块名。 */
const ENTRIES: Entry[] = [
  {
    key: "materials",
    href: "/materials",
    title: "资料",
    subtitle: "上传 · 整理 · 问答",
    icon: BookOpen,
    tone: "primary",
  },
  {
    key: "assignments",
    href: "/assignments",
    title: "作业与批改",
    subtitle: "提交 · 解析 · 依据",
    icon: ClipboardCheck,
    tone: "info",
  },
  {
    key: "error-book",
    href: "/error-book",
    title: "错题本",
    subtitle: "归集 · 重做",
    icon: NotebookPen,
    tone: "warning",
  },
  {
    key: "papers",
    href: "/papers",
    title: "智能组卷",
    subtitle: "抽题 · 审题 · 导出",
    icon: FileSpreadsheet,
    tone: "accent",
  },
  {
    key: "tools",
    href: "/tools/function-graph",
    title: "函数图",
    subtitle: "标准图 · 可动图",
    icon: Compass,
    tone: "success",
  },
  {
    key: "tutor",
    href: "/tutor",
    title: "虚拟外教",
    subtitle: "口语陪练 · 纠错",
    icon: MessageCircle,
    tone: "info",
  },
  {
    key: "analytics",
    href: "/analytics",
    title: "我的学情",
    subtitle: "掌握度 · 画像",
    icon: BarChart3,
    tone: "primary",
  },
  {
    key: "classes",
    href: "/classes",
    title: "班级看板",
    subtitle: "班级掌握 · 干预",
    icon: School,
    tone: "accent",
    teacherOnly: true,
  },
];

export function EntryGrid({
  role,
  pendingRedo,
}: {
  role: "student" | "teacher";
  pendingRedo: number;
}) {
  // 班级看板只给教师看，学生视角下不占入口位
  const entries = ENTRIES.filter((entry) => !entry.teacherOnly || role === "teacher");

  return (
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
      {entries.map((entry, index) => {
        const Icon = entry.icon;
        return (
          <IconTile
            key={entry.key}
            icon={<Icon className="h-5 w-5" />}
            title={entry.title}
            subtitle={entry.subtitle}
            tone={entry.tone}
            href={entry.href}
            delay={index * 60}
            badge={
              entry.key === "error-book" && pendingRedo > 0 ? (
                <Badge size="sm" tone="warning">
                  {pendingRedo} 待订正
                </Badge>
              ) : undefined
            }
          />
        );
      })}
    </div>
  );
}
