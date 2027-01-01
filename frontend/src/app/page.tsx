"use client";

import { useState } from "react";

import {
  CalendarCheck,
  Clock,
  Flame,
  Info,
  LayoutDashboard,
  NotebookPen,
  TrendingUp,
} from "lucide-react";

import { HealthBadge } from "@/components/domain/HealthBadge";
import { EntryGrid } from "@/components/domain/home/EntryGrid";
import { FocusCard } from "@/components/domain/home/FocusCard";
import { AppShell } from "@/components/domain/shell/AppShell";
import {
  Badge,
  Card,
  Progress,
  ProgressRing,
  StatCard,
  TaskItem,
} from "@/components/ui";
import { homeStats, todayTasks } from "@/lib/mock/home";
import { useSession } from "@/lib/session";

/**
 * 学习台（首页）：顶部今日大卡 + 四项统计 + 今日任务/重点卡 + 功能入口。
 * 数据来自本地演示数据（mock/home.ts），页面明确标注"演示数据"，不冒充真实记录。
 */
export default function HomePage() {
  const { session } = useSession();
  const [tasks, setTasks] = useState(todayTasks);

  const doneCount = tasks.filter((t) => t.done).length;
  const goal = tasks.length ? Math.round((doneCount / tasks.length) * 100) : 0;

  const toggleTask = (id: string, done: boolean) =>
    setTasks((prev) =>
      prev.map((t) => (t.id === id ? { ...t, done, progress: done ? 100 : t.progress } : t)),
    );

  return (
    <AppShell
      title="学习台"
      subtitle="今天的任务、入口和重点都在这里"
      icon={<LayoutDashboard className="h-5 w-5" />}
      actions={<HealthBadge />}
    >
      <div className="grid gap-5">
        {/* 今日学习大卡 */}
        <Card variant="highlight" padding="lg">
          <div className="flex flex-col items-start gap-6 md:flex-row md:items-center">
            <ProgressRing value={goal} size={128} stroke={11} label="今日目标" />
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-2">
                <Badge
                  tone="primary"
                  icon={<CalendarCheck aria-hidden className="h-3.5 w-3.5" />}
                >
                  今日学习
                </Badge>
                <Badge tone="neutral" icon={<Info aria-hidden className="h-3.5 w-3.5" />}>
                  演示数据
                </Badge>
              </div>
              <h2 className="mt-3 text-title font-semibold text-fg sm:text-display">
                你好，{session.name}
              </h2>
              <p className="mt-2 text-base text-muted">
                今天已完成 {doneCount}/{tasks.length} 项任务，先把 {homeStats.pendingRedo}{" "}
                道错题订正完，再推进剩下的练习。
              </p>
              <div className="mt-4 max-w-xl">
                <Progress value={goal} label="今日任务完成度" />
              </div>
            </div>
          </div>
        </Card>

        {/* 四项统计 */}
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <StatCard
            label="学习时长"
            value={homeStats.studyMinutes}
            unit="分钟"
            delta={12}
            tone="primary"
            icon={<Clock aria-hidden className="h-4 w-4" />}
            delay={40}
          />
          <StatCard
            label="连续打卡"
            value={homeStats.streakDays}
            unit="天"
            delta={5}
            tone="warning"
            icon={<Flame aria-hidden className="h-4 w-4" />}
            delay={80}
          />
          <StatCard
            label="待订正"
            value={homeStats.pendingRedo}
            unit="题"
            delta={-20}
            tone="accent"
            icon={<NotebookPen aria-hidden className="h-4 w-4" />}
            delay={120}
          />
          <StatCard
            label="综合掌握"
            value={homeStats.masteryPercent}
            unit="%"
            delta={3}
            tone="success"
            icon={<TrendingUp aria-hidden className="h-4 w-4" />}
            delay={160}
          />
        </div>

        {/* 今日任务 + 重点卡 */}
        <div className="grid gap-5 lg:grid-cols-3">
          <Card
            className="lg:col-span-2"
            delay={120}
            title="今日任务"
            description="勾选完成，今日目标环会跟着走"
            extra={<Badge tone="primary">{doneCount}/{tasks.length} 已完成</Badge>}
          >
            <div className="space-y-3">
              {tasks.map((task) => (
                <TaskItem
                  key={task.id}
                  title={task.title}
                  subtitle={task.subtitle}
                  progress={task.progress}
                  defaultDone={task.done}
                  onToggle={(done) => toggleTask(task.id, done)}
                />
              ))}
            </div>
            <p className="mt-4 text-sm text-subtle">
              任务为演示数据，接入真实学习记录后自动更新。
            </p>
          </Card>

          <FocusCard pendingRedo={homeStats.pendingRedo} />
        </div>

        {/* 功能入口 */}
        <section className="enter" style={{ animationDelay: "200ms" }}>
          <div className="mb-3 flex flex-wrap items-end justify-between gap-2 px-1">
            <div>
              <h2 className="text-title font-semibold text-fg">功能入口</h2>
              <p className="text-base text-muted">
                资料、批改、错题、组卷、工具与学情，一步直达
              </p>
            </div>
            <Badge tone="neutral">演示数据</Badge>
          </div>
          <EntryGrid role={session.role} pendingRedo={homeStats.pendingRedo} />
        </section>
      </div>
    </AppShell>
  );
}
