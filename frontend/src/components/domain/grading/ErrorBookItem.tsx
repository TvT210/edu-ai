"use client";

import { useState } from "react";

import { AlertTriangle, BookOpen, CheckCircle2, RotateCcw, Target } from "lucide-react";

import { Badge, Button, TextInput, useToast } from "@/components/ui";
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
  const [feedback, setFeedback] = useState<{ text: string; tone: "success" | "warning" } | null>(
    null,
  );
  const [status, setStatus] = useState(item.status);
  const { push } = useToast();

  const statusMeta = errorStatusMeta(status);

  const submit = async () => {
    if (!answer.trim()) return;
    setSubmitting(true);
    setFeedback(null);
    try {
      const result = await onRedo(item.id, answer.trim());
      const nextFeedback = redoFeedback(result.correct);
      setStatus(redoStatus(result.correct));
      setFeedback(nextFeedback);
      // 轻提示负责反馈结果，条目内仍保留文字，避免只有颜色变化
      push({
        title: "重做结果",
        description: nextFeedback.text,
        tone: result.correct ? "success" : "warning",
      });
    } catch {
      setFeedback({ text: "这次没提交上，稍后再试一次。", tone: "warning" });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <li className="enter rounded-lg border border-line bg-surface p-4 shadow-soft">
      <div className="flex flex-wrap items-center gap-2">
        <Badge tone={statusMeta.tone}>{statusMeta.label}</Badge>
        {item.subject ? <Badge>{item.subject}</Badge> : null}
        {item.knowledge_point ? (
          <Badge tone="info">
            <Target aria-hidden className="h-3.5 w-3.5" />
            知识点 {item.knowledge_point}
          </Badge>
        ) : null}
        {item.difficulty ? <Badge tone="primary">{item.difficulty}</Badge> : null}
        <span className="ml-auto text-sm text-muted">已重做 {item.redo_count} 次</span>
      </div>

      <p className="mt-3 text-base leading-relaxed text-fg">{item.question}</p>

      <div className="mt-2 grid gap-1.5">
        {item.source ? (
          <p className="flex items-start gap-2 text-sm text-muted">
            <BookOpen aria-hidden className="mt-0.5 h-4 w-4 shrink-0 text-subtle" />
            来源：{item.source}
          </p>
        ) : null}
        {item.wrong_reason ? (
          <p className="flex items-start gap-2 text-sm text-fg">
            <AlertTriangle aria-hidden className="mt-0.5 h-4 w-4 shrink-0 text-warning" />
            上次错在：{item.wrong_reason}
          </p>
        ) : null}
      </div>

      {open ? (
        <div className="mt-3 rounded-md border border-line bg-surface-2 p-3">
          <p className="text-sm text-muted">正确答案：{item.answer || "（暂无）"}</p>
          <div className="mt-2 flex flex-wrap items-center gap-3">
            <TextInput
              className="max-w-md"
              value={answer}
              placeholder="再做一遍，写下你的答案"
              aria-label="重做答案"
              onChange={(event) => setAnswer(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter") void submit();
              }}
            />
            <Button size="sm" onClick={() => void submit()} loading={submitting}>
              提交重做
            </Button>
            <Button size="sm" variant="ghost" onClick={() => setOpen(false)}>
              收起
            </Button>
          </div>
          {feedback ? (
            <p role="status" className="mt-2 flex items-center gap-2 text-base text-fg">
              {feedback.tone === "success" ? (
                <CheckCircle2 aria-hidden className="h-4 w-4 shrink-0 text-success" />
              ) : (
                <AlertTriangle aria-hidden className="h-4 w-4 shrink-0 text-warning" />
              )}
              {feedback.text}
            </p>
          ) : null}
        </div>
      ) : (
        <div className="mt-3">
          <Button
            size="sm"
            variant="soft"
            icon={<RotateCcw className="h-4 w-4" />}
            onClick={() => setOpen(true)}
          >
            我要重做
          </Button>
        </div>
      )}
    </li>
  );
}
