"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { Button, Card } from "@/components/ui";
import { DEFAULT_STUDENT, TEACHER, useSession } from "@/lib/session";

/**
 * 登录页（当前是本地会话，认证域落地后换成真实登录）。
 *
 * 两种身份：学生（看自己的资料、作业、错题本、学情）与教师（看班级看板、复核成绩）。
 */
export default function LoginPage() {
  const router = useRouter();
  const { signIn } = useSession();
  const [busy, setBusy] = useState(false);

  const enter = (role: "student" | "teacher") => {
    setBusy(true);
    signIn(role === "teacher" ? { ...TEACHER } : { ...DEFAULT_STUDENT, userId: "student-01" });
    router.push(role === "teacher" ? "/classes" : "/");
  };

  return (
    <main className="mx-auto flex min-h-screen max-w-md flex-col justify-center px-6">
      <div className="text-center">
        <p className="text-5xl">🎒</p>
        <h1 className="mt-3 text-2xl font-bold text-ink">中学 AI 学习平台</h1>
        <p className="mt-1 text-base text-slate-500">资料 · 批改解析 · 智能组卷 · 教学工具 · 学情分析</p>
      </div>

      <Card className="mt-6" delay={80} title="选择身份进入">
        <div className="flex flex-col gap-3">
          <Button onClick={() => enter("student")} loading={busy} size="lg">
            我是学生
          </Button>
          <Button variant="soft" onClick={() => enter("teacher")} loading={busy} size="lg">
            我是老师
          </Button>
        </div>
        <p className="mt-4 text-sm text-slate-500">
          演示版本用本地会话记录身份；正式环境接入账号与监护人知情同意留痕。
        </p>
      </Card>
    </main>
  );
}
