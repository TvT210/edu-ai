"use client";

import { AlertTriangle, Sprout } from "lucide-react";

import { Badge, EmptyState, Progress } from "@/components/ui";
import type { MasteryItemOut } from "@/lib/types";

import {
  masteryLevelText,
  masteryTone,
  remainingSamples,
  toPercent,
  trendMark,
  trendText,
  trendTone,
} from "./masteryMeta";

/**
 * 知识点掌握度列表。
 *
 * 掌握度为 null（样本不足）时**不编数字**，直接说"样本不足，暂不计算"，
 * 并告诉学生还差几条作答；样本量也一并显示，因为样本量决定这个数字可不可信。
 */
export function MasteryList({ items }: { items: MasteryItemOut[] }) {
  if (!items.length) {
    return (
      <EmptyState
        icon={<Sprout className="h-5 w-5" />}
        title="这个学科还没有学习记录"
        description="做完几道题、提交一次作业，这里就会长出你的掌握度。"
      />
    );
  }

  return (
    <ul className="space-y-3">
      {items.map((item) => {
        const percent = toPercent(item.mastery);
        return (
          <li
            key={item.knowledge_point}
            className="rounded-md border border-line bg-surface-2 p-4"
          >
            <div className="flex flex-wrap items-start justify-between gap-2">
              <p className="text-base font-semibold text-fg">{item.knowledge_point}</p>
              <Badge tone={trendTone(item.trend)} size="sm">
                {trendMark(item.trend)} {trendText(item.trend)}
              </Badge>
            </div>

            {percent === null ? (
              <div className="mt-3 flex items-start gap-2 rounded-md border border-warning/25 bg-warning-soft px-3 py-2">
                <AlertTriangle aria-hidden className="mt-0.5 h-4 w-4 shrink-0 text-warning" />
                <p className="text-base text-fg">
                  样本不足，暂不计算掌握度：已有 {item.sample_size} 条作答，再练{" "}
                  {remainingSamples(item.sample_size)} 条就能算啦
                </p>
              </div>
            ) : (
              <Progress
                className="mt-3"
                value={percent}
                tone={masteryTone(percent)}
                label={masteryLevelText(percent)}
                active={false}
                size="sm"
              />
            )}

            <p className="mt-2 text-sm text-muted">
              样本量 {item.sample_size} 条（样本越多越可信） · 近期正确率{" "}
              {Math.round(item.recent_accuracy * 100)}%
            </p>
          </li>
        );
      })}
    </ul>
  );
}
