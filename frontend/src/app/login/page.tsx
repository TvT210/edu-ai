"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import {
  ArrowRight,
  BarChart3,
  BookOpen,
  ClipboardCheck,
  Compass,
  FileSpreadsheet,
  GraduationCap,
  ShieldCheck,
} from "lucide-react";

import { Button, Card } from "@/components/ui";
import { DEFAULT_STUDENT, TEACHER, useSession } from "@/lib/session";

/**
 * 登录页（当前是本地会话，认证域落地后换成真实登录）。
 *
 * 两种身份：学生（看自己的资料、作业、错题本、学情）与教师（看班级看板、复核成绩）。
 */

const CAPABILITIES = [
  { icon: BookOpen, label: "资料" },
  { icon: ClipboardCheck, label: "批改" },
  { icon: FileSpreadsheet, label: "组卷" },
  { icon: Compass, label: "工具" },
  { icon: BarChart3, label: "学情" },
];

export default function LoginPage() {
  const router = useRouter();
  const { signIn } = useSession();
  const [busy, setBusy] = useState<"student" | "teacher" | null>(null);

  const enter = (role: "student" | "teacher") => {
    setBusy(role);
    signIn(role === "teacher" ? { ...TEACHER } : { ...DEFAULT_STUDENT, userId: "student-01" });
    router.push(role === "teacher" ? "/classes" : "/");
  };

  return (
    <main className="mx-auto flex min-h-screen max-w-5xl flex-col justify-center px-5 py-12">
      <div className="grid items-center gap-8 lg:grid-cols-2">
        {/* 左侧主张与能力标签 */}
        <section className="enter">
          <div className="flex items-center gap-2.5">
            <span className="flex h-11 w-11 items-center justify-center rounded-md bg-primary text-primary-fg shadow-press">
              <GraduationCap aria-hidden className="h-6 w-6" />
            </span>
            <div>
              <p className="text-base font-semibold text-fg">中学 AI 学习平台</p>
              <p className="text-sm text-muted">资料 · 批改解析 · 智能组卷 · 教学工具 · 学情分析</p>
            </div>
          </div>

          <h1 className="mt-8 text-display font-semibold text-fg">
            把每一次练习，都变成看得见的进步。
          </h1>
          <p className="mt-3 max-w-lg text-base text-muted">
            上传资料就能问，作业批改给依据，错题自动归集重做，学情只对自己可见。
          </p>

          <ul className="mt-6 flex flex-wrap gap-2.5">
            {CAPABILITIES.map(({ icon: Icon, label }) => (
              <li
                key={label}
                className="inline-flex items-center gap-1.5 rounded-pill border border-line bg-surface/70 px-3.5 py-1.5 text-base text-fg shadow-soft"
              >
                <Icon aria-hidden className="h-4 w-4 text-primary" />
                {label}
              </li>
            ))}
          </ul>

          <p className="mt-8 inline-flex items-center gap-2 text-sm text-muted">
            <ShieldCheck aria-hidden className="h-4 w-4 text-primary" />
            学生只看自己的数据，不做排名
          </p>
        </section>

        {/* 右侧身份选择卡 */}
        <Card variant="glass" padding="lg" delay={120}>
          <h2 className="text-title font-semibold text-fg">选择身份进入</h2>
          <p className="mt-1.5 text-base text-muted">
            老师和学生看到的内容不同，进错了也可以在右上角切换身份。
          </p>

          <div className="mt-6 flex flex-col gap-3">
            <Button
              onClick={() => enter("student")}
              loading={busy === "student"}
              disabled={busy !== null && busy !== "student"}
              size="lg"
              iconRight={<ArrowRight aria-hidden className="h-5 w-5" />}
            >
              我是学生
            </Button>
            <Button
              variant="secondary"
              onClick={() => enter("teacher")}
              loading={busy === "teacher"}
              disabled={busy !== null && busy !== "teacher"}
              size="lg"
              iconRight={<ArrowRight aria-hidden className="h-5 w-5" />}
            >
              我是老师
            </Button>
          </div>

          <p className="mt-5 rounded-md border border-line bg-surface-2 px-4 py-3 text-sm text-muted">
            演示版本用本地会话记录身份；正式环境接入账号与监护人知情同意留痕。
          </p>
        </Card>
      </div>
    </main>
  );
}
