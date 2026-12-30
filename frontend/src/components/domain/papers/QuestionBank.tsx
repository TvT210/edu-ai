"use client";

import { useEffect, useState } from "react";

import { ApiError, api } from "@/lib/api";
import type { QuestionOut } from "@/lib/types";
import { Badge, EmptyState, Skeleton } from "@/components/ui";
import { DIFFICULTY_TONE, TYPE_LABEL } from "./labels";

const STATUS_TEXT: Record<string, { text: string; tone: "ok" | "warn" | "err" | "muted" }> = {
  reviewed: { text: "已审", tone: "ok" },
  draft: { text: "待审", tone: "warn" },
  rejected: { text: "退回", tone: "err" },
};

/** 题库侧栏：组卷只能抽走已审题，所以状态必须一眼可见。 */
export function QuestionBank() {
  const [rows, setRows] = useState<QuestionOut[] | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let alive = true;
    api
      .get<QuestionOut[]>("/api/v1/questions?limit=50")
      .then((data) => {
        if (alive) setRows(data);
      })
      .catch((err: unknown) => {
        if (!alive) return;
        setError(err instanceof ApiError ? err.message : "题库加载失败");
        setRows([]);
      });
    return () => {
      alive = false;
    };
  }, []);

  if (error) {
    return (
      <p className="rounded-card bg-rose-50 px-4 py-3 text-base text-rose-700">{error}</p>
    );
  }
  if (rows === null) {
    return (
      <div className="space-y-2">
        <Skeleton className="h-16 w-full" />
        <Skeleton className="h-16 w-full" />
      </div>
    );
  }
  if (rows.length === 0) {
    return (
      <EmptyState
        title="题库还是空的"
        description="先录入或让 AI 出几道题，审题通过后就能组卷。"
      />
    );
  }

  return (
    <ul className="space-y-2">
      {rows.map((q, i) => {
        const status = STATUS_TEXT[q.status] ?? { text: q.status, tone: "muted" as const };
        return (
          <li
            key={q.id}
            className="enter rounded-card border border-surface-line bg-white px-4 py-3"
            style={{ animationDelay: `${i * 50}ms` }}
          >
            <div className="flex items-center gap-2">
              <Badge tone="brand">{TYPE_LABEL[q.question_type]}</Badge>
              <Badge tone={status.tone}>{status.text}</Badge>
              <Badge tone={DIFFICULTY_TONE[q.difficulty] ?? "muted"}>{q.difficulty}</Badge>
              <span className="ml-auto text-sm text-slate-500">{q.knowledge_point || "未标注知识点"}</span>
            </div>
            <p className="mt-2 text-base leading-relaxed">{q.stem}</p>
          </li>
        );
      })}
    </ul>
  );
}
