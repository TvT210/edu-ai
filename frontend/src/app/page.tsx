"use client";

import { useState } from "react";

import { HealthBadge } from "@/components/domain/HealthBadge";
import {
  Badge,
  BottomNav,
  Button,
  Card,
  IconTile,
  Progress,
  ProgressRing,
  StatCard,
  TaskItem,
} from "@/components/ui";
import { homeStats, homeTiles, navItems, todayTasks } from "@/lib/mock/home";

export default function HomePage() {
  const [nav, setNav] = useState("home");
  const [tasks, setTasks] = useState(todayTasks);

  const doneCount = tasks.filter((t) => t.done).length;
  const goal = Math.round((doneCount / tasks.length) * 100);

  const toggleTask = (id: string, done: boolean) =>
    setTasks((prev) => prev.map((t) => (t.id === id ? { ...t, done, progress: done ? 100 : t.progress } : t)));

  return (
    <main className="mx-auto max-w-3xl px-5 pt-6 pb-28">
      {/* 顶部问候 */}
      <header className="enter flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">下午好，同学 👋</h1>
          <p className="mt-1 text-sm text-slate-500">今天也要元气满满，先把 3 道错题拿下</p>
        </div>
        <span className="flex h-12 w-12 items-center justify-center rounded-full bg-brand-soft text-2xl">
          🧑‍🎓
        </span>
      </header>

      <div className="mt-3">
        <HealthBadge />
      </div>

      {/* 今日学习 */}
      <Card className="mt-5" delay={60}>
        <div className="flex items-center gap-5">
          <ProgressRing value={goal || homeStats.todayGoalPercent} label="今日目标" tone="blue" />
          <div className="grid flex-1 grid-cols-2 gap-3">
            <StatCard label="学习时长" value={homeStats.studyMinutes} unit="分钟" delta={12} tone="blue" />
            <StatCard label="连续打卡" value={homeStats.streakDays} unit="天" delta={5} tone="orange" delay={80} />
            <StatCard label="待订正" value={homeStats.pendingRedo} unit="题" delta={-20} tone="pink" delay={140} />
            <StatCard label="综合掌握" value={homeStats.masteryPercent} unit="%" delta={3} tone="green" delay={200} />
          </div>
        </div>
      </Card>

      {/* 今日任务 */}
      <Card
        className="mt-5"
        delay={120}
        title="今日任务"
        extra={
          <Badge tone="brand">
            {doneCount}/{tasks.length} 已完成
          </Badge>
        }
      >
        <Progress value={goal} tone="blue" label="完成进度" className="mb-4" />
        <div className="space-y-3">
          {tasks.map((t) => (
            <TaskItem
              key={t.id}
              title={t.title}
              subtitle={t.subtitle}
              progress={t.progress}
              defaultDone={t.done}
              onToggle={(done) => toggleTask(t.id, done)}
            />
          ))}
        </div>
      </Card>

      {/* 功能入口 */}
      <section className="mt-6">
        <h2 className="mb-3 px-1 text-lg font-semibold">学习功能</h2>
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3">
          {homeTiles.map((tile, i) => (
            <IconTile
              key={tile.tileId}
              icon={tile.icon}
              title={tile.title}
              subtitle={tile.subtitle}
              tone={tile.tone}
              href={tile.href}
              delay={80 + i * 60}
            />
          ))}
        </div>
      </section>

      {/* AI 助手 */}
      <section className="enter mt-6 rounded-tile bg-gradient-to-r from-brand to-tone-purple p-5 text-white shadow-tile" style={{ animationDelay: "360ms" }}>
        <p className="text-lg font-semibold">AI 学习助手随时在线</p>
        <p className="mt-1 text-sm text-white/85">资料整理、题目解析、口语陪练，一次说清</p>
        <Button variant="ghost" size="sm" className="mt-3 bg-white text-brand hover:bg-white/90">
          开始对话 →
        </Button>
      </section>

      <BottomNav items={navItems} activeKey={nav} onChange={setNav} />
    </main>
  );
}
