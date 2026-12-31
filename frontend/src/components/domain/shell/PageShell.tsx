"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";

import { Badge, Button } from "@/components/ui";
import { useSession } from "@/lib/session";

/**
 * 页面外壳：顶部身份条 + 横向导航。
 *
 * 说明：认证域（契约 §1）还没落地，当前"登录"是本地会话 + 请求头身份，
 * 接入正式登录后这里换成 token 即可，页面不用改。
 */

const NAV_ITEMS = [
  { href: "/", label: "首页", icon: "🏠" },
  { href: "/materials", label: "资料", icon: "📚" },
  { href: "/assignments", label: "作业", icon: "📝" },
  { href: "/error-book", label: "错题本", icon: "🔁" },
  { href: "/analytics", label: "我的学情", icon: "📈" },
  { href: "/tutor", label: "外教", icon: "🗣️" },
  { href: "/tools/function-graph", label: "函数图", icon: "📐" },
  { href: "/classes", label: "班级看板", icon: "🏫" },
  { href: "/papers", label: "组卷", icon: "🧾" },
];

export function PageShell({
  title,
  subtitle,
  icon,
  actions,
  children,
}: {
  title: string;
  subtitle?: string;
  icon?: string;
  actions?: ReactNode;
  children: ReactNode;
}) {
  const pathname = usePathname();
  const { session, switchRole } = useSession();

  return (
    <div className="min-h-screen bg-surface">
      <header className="sticky top-0 z-20 border-b border-surface-line bg-surface-card/95 backdrop-blur">
        <div className="mx-auto flex max-w-4xl items-center justify-between gap-3 px-5 py-3">
          <div className="flex min-w-0 items-center gap-2">
            {icon ? <span className="text-xl">{icon}</span> : null}
            <div className="min-w-0">
              <p className="truncate text-base font-semibold text-ink">{title}</p>
              {subtitle ? <p className="truncate text-xs text-slate-500">{subtitle}</p> : null}
            </div>
          </div>
          <div className="flex shrink-0 items-center gap-2">
            <Badge tone={session.role === "teacher" ? "brand" : "muted"}>
              {session.role === "teacher" ? "教师视角" : "学生视角"}
            </Badge>
            <Button size="sm" variant="ghost" onClick={switchRole}>
              切换身份
            </Button>
          </div>
        </div>
        <nav aria-label="主导航" className="overflow-x-auto">
          <ul className="mx-auto flex max-w-4xl items-center gap-1 px-5 pb-2">
            {NAV_ITEMS.map((item) => {
              const active = item.href === "/" ? pathname === "/" : pathname.startsWith(item.href);
              return (
                <li key={item.href}>
                  <Link
                    href={item.href}
                    className={`flex items-center gap-1.5 rounded-pill px-3 py-1.5 text-sm transition-colors ${
                      active
                        ? "bg-brand-soft font-medium text-brand"
                        : "text-slate-500 hover:bg-slate-100 hover:text-ink"
                    }`}
                  >
                    <span aria-hidden>{item.icon}</span>
                    {item.label}
                  </Link>
                </li>
              );
            })}
          </ul>
        </nav>
      </header>

      <main className="mx-auto max-w-4xl px-5 pt-5 pb-16">
        {actions ? <div className="mb-4">{actions}</div> : null}
        {children}
      </main>
    </div>
  );
}
