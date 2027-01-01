"use client";

import { Lightbulb, TriangleAlert } from "lucide-react";

import { Badge, EmptyState } from "@/components/ui";

import { confidenceLabel, CONFIDENCE_TONE, flattenDiagnoses } from "./knowledgeMeta";
import type { DiagnosisItem } from "./types";

/**
 * 归因卡：「为什么做不动」的人话解释。
 *
 * 三条红线：
 * - 每条结论都带**置信度**（有把握 / 大概率 / 先补样本），不靠颜色暗示；
 * - 置信度低的要明确提示"先补样本"，不硬下结论；
 * - 只讲知识点层面的原因，不出现学生个人分数。
 */
export function DiagnosisPanel({ items }: { items: DiagnosisItem[] }) {
  const rows = flattenDiagnoses(items);

  if (!rows.length) {
    return (
      <EmptyState
        icon={<Lightbulb className="h-5 w-5" />}
        title="暂时没有发现明显的知识缺口"
        description="多做几道题、提交一次作业，这里就会告诉你卡在哪一步。"
      />
    );
  }

  return (
    <ul className="space-y-3">
      {rows.map(({ point, cause }) => {
        const low = cause.confidence === "low";
        return (
          <li
            key={`${point.point_id}-${cause.cause_point_id}`}
            className={`rounded-md border p-4 ${
              low ? "border-info/25 bg-info-soft" : "border-line bg-surface-2"
            }`}
          >
            <div className="flex flex-wrap items-center gap-2">
              <p className="text-base font-semibold text-fg">
                {point.name} ← {cause.cause_name || cause.cause_point_id}
              </p>
              <Badge tone={CONFIDENCE_TONE[cause.confidence]} size="sm">
                {confidenceLabel(cause.confidence)}
              </Badge>
              {cause.rule_id ? (
                <Badge tone="neutral" size="sm">
                  规则 {cause.rule_id}
                </Badge>
              ) : null}
            </div>

            <p className="mt-2 text-base text-fg/85">{cause.reason}</p>

            {low ? (
              <p className="mt-2 flex items-start gap-1.5 text-sm text-muted">
                <TriangleAlert aria-hidden className="mt-0.5 h-4 w-4 shrink-0 text-info" />
                这条还没法下结论，先把这个知识点多练几道题、补够样本再判断
              </p>
            ) : null}
          </li>
        );
      })}
    </ul>
  );
}
