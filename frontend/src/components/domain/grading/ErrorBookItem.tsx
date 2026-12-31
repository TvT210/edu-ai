"use client";

import { useState } from "react";

import { Badge, Button, TextInput } from "@/components/ui";
import type { ErrorBookItemOut } from "@/lib/types";

import { errorStatusMeta, redoFeedback, redoStatus } from "./gradingMeta";

/**
 * 错题条目 + 重做。
 *
 * 重做结果按接口返回的 `redo.correct` 更新订正状态：
 * 答对 → 已订正；答错 → 订正中（留在错题本里继续练）。
 */
export function ErrorBookItem({
  item,
  onRedo,
}: {
  item: ErrorBookItemOut;
  onRedo: (itemId: string, answer: string) => Promise<{ correct: boolean }>;
}) {
  const [open, setOpen] = useState(false);
  const [answer, setAnswer] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [feedback, setFeedback] = useState<{ text: string; tone: "ok" | "warn" } | null>(null);  const [status, setStatus] = useState(item.status);

  const statusMeta = errorStatusMeta(status);

  const submit = async () => {
    if (!answer.trim()) return;
    setSubmitting(true);
    setFeedback(null);
    try {
      const result = await onRedo(item.id, answer.trim());
      setStatus(redoStatus(result.correct));
      setFeedback(redoFeedback(result.correct));
    } catch {
      setFeedback({ text: "这次没提交上，稍后再试一次。", tone: "warn" });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <li className="rounded-card border border-surface-line bg-white px-4 py-4">
      <div className="flex flex-wrap items-center gap-2">
        <Badge tone={statusMeta.tone}>{statusMeta.label}</Badge>
        {item.subject ? <Badge tone="muted">{item.subject}</Badge> : null}
        {item.knowledge_point ? (
          <Badge tone="muted">知识点 {item.knowledge_point}</Badge>
        ) : null}
        {item.difficulty ? <Badge tone="muted">{item.difficulty}</Badge> : null}
        <span className="ml-auto text-sm text-slate-500">已重做 {item.redo_count} 次</span>
      </div>

      <p className="mt-2 text-base leading-relaxed text-ink">{item.question}</p>

      {item.source ? (
        <p className="mt-1 text-sm text-slate-500">来源：{item.source}</p>
      ) : null}
      {item.wrong_reason ? (
        <p className="mt-1 text-sm text-slate-500">上次错在：{item.wrong_reason}</p>
      ) : null}

      {open ? (
        <div className="mt-3 rounded-tile border border-surface-line bg-surface px-3 py-3">
          <p className="text-sm text-slate-500">正确答案：{item.answer || "（暂无）"}</p>
          <div className="mt-2 flex flex-wrap items-center gap-3">
            <TextInput
              className="max-w-md"
              value={answer}
              placeholder="再做一遍，写下你的答案"
              aria-label="重做答案"
              onChange={(event) => setAnswer(event.target.value)}
            />
            <Button size="sm" onClick={() => void submit()} loading={submitting}>
              提交重做
            </Button>
            <Button size="sm" variant="ghost" onClick={() => setOpen(false)}>
              收起
            </Button>
          </div>
          {feedback ? (
            <p
              className={`mt-2 text-base ${
                feedback.tone === "ok" ? "text-emerald-700" : "text-amber-700"
              }`}
            >
              {feedback.text}
            </p>
          ) : null}
        </div>
      ) : (
        <div className="mt-3">
          <Button size="sm" variant="soft" onClick={() => setOpen(true)}>
            我要重做
          </Button>
        </div>
      )}
    </li>
  );
}
