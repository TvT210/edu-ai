"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState, type ReactNode } from "react";

import {
  BarChart3,
  BookOpen,
  BrainCircuit,
  Camera,
  ClipboardCheck,
  Compass,
  FileSpreadsheet,
  GraduationCap,
  LayoutDashboard,
  Menu,
  MessageCircle,
  NotebookPen,
  School,
  UserCheck,
} from "lucide-react";

import { Avatar, Badge, BottomNav, Button, Drawer, IconButton } from "@/components/ui";
import { useSession } from "@/lib/session";

import { ThemeSwitcher } from "./ThemeSwitcher";

/**
 * 应用外壳：左侧导航 + 顶栏 + 内容区（移动端用抽屉 + 底部导航）。
 *
 * 导航分组按"今天要干什么"组织，不是按后端模块名。
 */

type NavItem = { href: string; label: string; icon: ReactNode; teacherOnly?: boolean };

const NAV_GROUPS: { title: string; items: NavItem[] }[] = [
  {
    title: "学习",
    items: [
      { href: "/", label: "学习台", icon: <LayoutDashboard className="h-4 w-4" /> },
      { href: "/materials", label: "资料", icon: <BookOpen className="h-4 w-4" /> },
      { href: "/assignments", label: "作业与批改", icon: <ClipboardCheck className="h-4 w-4" /> },
      { href: "/assignments/photo", label: "拍照批改", icon: <Camera className="h-4 w-4" /> },
      { href: "/error-book", label: "错题本", icon: <NotebookPen className="h-4 w-4" /> },
      { href: "/analytics", label: "我的学情", icon: <BarChart3 className="h-4 w-4" /> },
      { href: "/knowledge", label: "知识矩阵", icon: <BrainCircuit className="h-4 w-4" /> },
    ],
  },
  {
    title: "工具",
    items: [
      { href: "/tutor", label: "虚拟外教", icon: <MessageCircle className="h-4 w-4" /> },
      { href: "/tools/function-graph", label: "函数图", icon: <Compass className="h-4 w-4" /> },
      { href: "/papers", label: "智能组卷", icon: <FileSpreadsheet className="h-4 w-4" /> },
    ],
  },
  {
    title: "教师",
    items: [
      {
        href: "/classes",
        label: "班级看板",
        icon: <School className="h-4 w-4" />,
        teacherOnly: true,
      },
    ],
  },
];

const MOBILE_NAV = [
  { key: "/", label: "学习台", icon: <LayoutDashboard className="h-5 w-5" />, href: "/" },
  { key: "/assignments", label: "作业", icon: <ClipboardCheck className="h-5 w-5" />, href: "/assignments" },
  { key: "/error-book", label: "错题", icon: <NotebookPen className="h-5 w-5" />, href: "/error-book" },
  { key: "/analytics", label: "学情", icon: <BarChart3 className="h-5 w-5" />, href: "/analytics" },
  { key: "/tutor", label: "外教", icon: <MessageCircle className="h-5 w-5" />, href: "/tutor" },
];

function isActive(pathname: string, href: string): boolean {
  if (href === "/") return pathname === "/";
  return pathname === href || pathname.startsWith(`${href}/`);
}

function NavList({
  pathname,
  role,
  onNavigate,
}: {
  pathname: string;
  role: string;
  onNavigate?: () => void;
}) {
  return (
    <nav className="flex flex-col gap-5">
      {NAV_GROUPS.map((group) => {
        const items = group.items.filter((item) => !item.teacherOnly || role === "teacher");
        if (!items.length) return null;
        return (
          <div key={group.title}>
            <p className="px-3 pb-2 text-xs font-medium tracking-wide text-subtle">{group.title}</p>
            <ul className="flex flex-col gap-0.5">
              {items.map((item) => {
                const active = isActive(pathname, item.href);
                return (
                  <li key={item.href}>
                    <Link
                      href={item.href}
                      onClick={onNavigate}
                      aria-current={active ? "page" : undefined}
                      className={`tap flex items-center gap-2.5 rounded-md px-3 py-2 text-base transition-colors ${
                        active
                          ? "bg-primary-soft font-medium text-primary"
                          : "text-muted hover:bg-fg/5 hover:text-fg"
                      }`}
                    >
                      {item.icon}
                      {item.label}
                    </Link>
                  </li>
                );
              })}
            </ul>
          </div>
        );
      })}
    </nav>
  );
}

export function AppShell({
  title,
  subtitle,
  icon,
  actions,
  breadcrumbs,
  children,
}: {
  title: string;
  subtitle?: string;
  icon?: ReactNode;
  actions?: ReactNode;
  breadcrumbs?: ReactNode;
  children: ReactNode;
}) {
  const pathname = usePathname();
  const { session, switchRole } = useSession();
  const [menuOpen, setMenuOpen] = useState(false);

  return (
    <div className="min-h-screen">
      {/* 桌面侧栏 */}
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-64 flex-col border-r border-line bg-surface/80 backdrop-blur lg:flex">
        <div className="flex items-center gap-2.5 px-5 py-5">
          <span className="flex h-9 w-9 items-center justify-center rounded-md bg-primary text-primary-fg">
            <GraduationCap className="h-5 w-5" />
          </span>
          <div className="min-w-0">
            <p className="truncate text-base font-semibold text-fg">中学 AI 学习平台</p>
            <p className="truncate text-xs text-subtle">资料 · 批改 · 组卷 · 工具 · 学情</p>
          </div>
        </div>

        <div className="flex-1 overflow-y-auto px-3 pb-4">
          <NavList pathname={pathname} role={session.role} />
        </div>

        <div className="border-t border-line p-3">
          <div className="flex items-center gap-2.5 rounded-md px-2 py-2">
            <Avatar name={session.name} size="sm" tone={session.role === "teacher" ? "accent" : "primary"} />
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-medium text-fg">{session.name}</p>
              <p className="truncate text-xs text-subtle">
                {session.role === "teacher" ? "教师视角" : "学生视角"}
              </p>
            </div>
            <IconButton size="sm" onClick={switchRole} aria-label="切换身份">
              <UserCheck className="h-4 w-4" />
            </IconButton>
          </div>
        </div>
      </aside>

      {/* 移动端抽屉 */}
      <Drawer open={menuOpen} onClose={() => setMenuOpen(false)} title="导航" side="left">
        <NavList pathname={pathname} role={session.role} onNavigate={() => setMenuOpen(false)} />
      </Drawer>

      {/* 主区 */}
      <div className="lg:pl-64">
        <header className="sticky top-0 z-20 border-b border-line bg-surface/80 backdrop-blur">
          <div className="mx-auto flex max-w-6xl items-center justify-between gap-3 px-5 py-3.5">
            <div className="flex min-w-0 items-center gap-3">
              <IconButton
                size="sm"
                className="lg:hidden"
                onClick={() => setMenuOpen(true)}
                aria-label="打开导航"
              >
                <Menu className="h-4 w-4" />
              </IconButton>
              <div className="min-w-0">
                <div className="flex items-center gap-2">
                  {icon ? <span className="text-primary">{icon}</span> : null}
                  <h1 className="truncate text-title font-semibold text-fg">{title}</h1>
                </div>
                {subtitle ? <p className="truncate text-sm text-muted">{subtitle}</p> : null}
              </div>
            </div>

            <div className="flex shrink-0 items-center gap-2">
              <Badge tone={session.role === "teacher" ? "accent" : "primary"}>
                {session.role === "teacher" ? "教师" : "学生"}
              </Badge>
              <Button
                size="sm"
                variant="ghost"
                onClick={switchRole}
                className="hidden sm:inline-flex"
                icon={<UserCheck className="h-4 w-4" />}
              >
                切换身份
              </Button>
              <ThemeSwitcher />
            </div>
          </div>
        </header>

        <main className="mx-auto max-w-6xl px-5 pt-5 pb-24 lg:pb-12">
          {breadcrumbs ? <div className="mb-3">{breadcrumbs}</div> : null}
          {actions ? <div className="mb-4">{actions}</div> : null}
          {children}
        </main>
      </div>

      <BottomNav items={MOBILE_NAV} activeKey={pathname} />
    </div>
  );
}

/** 兼容旧名：页面里还在用 PageShell 的，改成 AppShell 即可。 */
export const PageShell = AppShell;
