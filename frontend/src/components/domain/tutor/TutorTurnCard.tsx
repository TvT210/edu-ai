"use client";

import { ShieldAlert, Smile, Sparkles, TriangleAlert } from "lucide-react";

import { AiBadge, Badge } from "@/components/ui";
import type { TutorTurnOut } from "@/lib/types";

import { CorrectionList } from "./CorrectionList";
import { degradedMeta, guardMeta } from "./turnMeta";

/**
 * 一轮对话卡片。
 *
 * 三件事必须如实展示，不能当成正常回复糊弄过去：
 * - `guard` 非空：这一轮没走正常外教回复（如学科问题被转交批改链路）；
 * - `degraded`：这一轮是降级版本（模型或语音服务不可用）；
 * - `corrections`：纠错项，可展开。
 */
export function TutorTurnCard({ turn, input }: { turn: TutorTurnOut; input: string }) {
  const guard = guardMeta(turn.guard);
  const degraded = turn.degraded ? degradedMeta(turn.degrade_reason) : null;

  return (
    <div className="space-y-3">
      <div className="ml-auto max-w-[92%] rounded-lg border border-primary/20 bg-primary-soft px-4 py-3">
        <p className="text-sm text-muted">我说</p>
        <p className="mt-1 text-base text-fg">{input}</p>
      </div>

      <div className="rounded-lg border border-line bg-surface-2 px-4 py-3">
        <div className="flex items-center justify-between gap-2">
          <p className="inline-flex items-center gap-1.5 text-sm text-muted">
            <Sparkles aria-hidden className="h-4 w-4 text-primary" />
            外教回复
          </p>
          <AiBadge />
        </div>

        {guard ? (
          <div className="mt-3 flex items-start gap-2 rounded-md border border-warning/25 bg-warning-soft px-3 py-2.5">
            <ShieldAlert aria-hidden className="mt-0.5 h-5 w-5 shrink-0 text-warning" />
            <div className="min-w-0">
              <p className="text-base font-semibold text-fg">{guard.title}</p>
              <p className="mt-1 text-base text-fg">{guard.description}</p>
            </div>
          </div>
        ) : null}

        {turn.reply ? <p className="mt-3 text-base text-fg">{turn.reply}</p> : null}

        {turn.follow_up ? (
          <p className="mt-2 text-base font-medium text-primary">追问：{turn.follow_up}</p>
        ) : null}

        {turn.encourage ? (
          <p className="mt-2 flex items-start gap-1.5 text-base text-muted">
            <Smile aria-hidden className="mt-1 h-4 w-4 shrink-0 text-success" />
            <span>{turn.encourage}</span>
          </p>
        ) : null}
      </div>

      {degraded ? (
        <div className="rounded-lg border border-warning/25 bg-warning-soft px-4 py-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="inline-flex items-center gap-1.5 text-base font-semibold text-fg">
              <TriangleAlert aria-hidden className="h-5 w-5 text-warning" />
              {degraded.title}
            </p>
            <Badge tone="warning" size="sm">
              降级
            </Badge>
          </div>
          <p className="mt-1 text-base text-fg">{degraded.description}</p>
        </div>
      ) : null}

      <div className="rounded-lg border border-line bg-surface px-4 py-3">
        <div className="flex items-center justify-between gap-2">
          <p className="text-sm text-muted">纠错</p>
          {turn.corrections.length ? (
            <Badge tone="info" size="sm">
              {turn.corrections.length} 条
            </Badge>
          ) : null}
        </div>
        <div className="mt-2">
          <CorrectionList corrections={turn.corrections} />
        </div>
      </div>
    </div>
  );
}
