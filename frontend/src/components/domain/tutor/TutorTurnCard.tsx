"use client";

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
    <div className="space-y-2">
      <div className="rounded-card bg-brand-soft px-4 py-3">
        <p className="text-sm text-slate-500">我说</p>
        <p className="mt-1 text-base text-ink">{input}</p>
      </div>

      <div className="rounded-card border border-surface-line bg-white px-4 py-3">
        <div className="flex items-center justify-between gap-2">
          <p className="text-sm text-slate-500">外教回复</p>
          <AiBadge />
        </div>

        {guard ? (
          <div className="mt-2 rounded-tile border border-amber-200 bg-amber-50 px-3 py-2">
            <p className="text-base font-semibold text-amber-700">{guard.title}</p>
            <p className="mt-1 text-sm text-amber-700">{guard.description}</p>
          </div>
        ) : null}

        {turn.reply ? <p className="mt-2 text-base text-ink">{turn.reply}</p> : null}

        {turn.follow_up ? (
          <p className="mt-2 text-base text-brand">追问：{turn.follow_up}</p>
        ) : null}

        {turn.encourage ? (
          <p className="mt-1 text-sm text-slate-500">{turn.encourage}</p>
        ) : null}
      </div>

      {degraded ? (
        <div className="rounded-card border border-amber-200 bg-amber-50 px-4 py-3">
          <div className="flex items-center justify-between gap-2">
            <p className="text-base font-semibold text-amber-700">{degraded.title}</p>
            <Badge tone="warn">降级</Badge>
          </div>
          <p className="mt-1 text-sm text-amber-700">{degraded.description}</p>
        </div>
      ) : null}

      <div className="rounded-card border border-surface-line bg-white px-4 py-3">
        <p className="text-sm text-slate-500">纠错</p>
        <div className="mt-2">
          <CorrectionList corrections={turn.corrections} />
        </div>
      </div>
    </div>
  );
}
