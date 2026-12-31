"use client";

import { AiBadge, Badge, Card, EmptyState } from "@/components/ui";
import type { GradingResultOut } from "@/lib/types";

import {
  degradedNotice,
  objectiveVerdict,
  scoreRangeLabel,
  subjectiveVerdict,
} from "./gradingMeta";

/**
 * 批改反馈面板。
 *
 * 三条必须守住的口径：
 * - 主观题参考分一律标"待复核"，正式成绩以老师复核为准；
 * - 每条客观题都要显示规则编号（rule_id），让人看得懂分数是怎么来的；
 * - 降级结果要单独讲清楚，不能当成正常 AI 判分。
 */
export function GradingResultPanel({
  result,
  title = "批改结果",
}: {
  result: GradingResultOut;
  title?: string;
}) {
  const degraded = degradedNotice(result.degraded, result.degrade_reason);
  const hasObjective = result.objective.length > 0;
  const hasSubjective = result.subjective.length > 0;

  if (!hasObjective && !hasSubjective) {
    return (
      <Card title={title}>
        <EmptyState
          icon="📋"
          title="还没有批改明细"
          description="等判分任务跑完，这里会列出每道题的得分和依据。"
        />
      </Card>
    );
  }

  return (
    <Card
      title={title}
      extra={
        <div className="flex items-center gap-2">
          <Badge tone="brand">
            {result.total_score} / {result.full_score} 分
          </Badge>
          {result.review ? <Badge tone="ok">已复核</Badge> : null}
        </div>
      }
    >
      {degraded ? (
        <div
          role="alert"
          className="mb-4 rounded-card border border-amber-200 bg-amber-50 px-4 py-3"
        >
          <p className="text-base font-semibold text-amber-700">{degraded.title}</p>
          <p className="mt-1 text-base text-amber-700">{degraded.description}</p>
        </div>
      ) : null}

      {result.review ? (
        <div className="mb-4 rounded-card border border-surface-line bg-white px-4 py-3">
          <p className="text-sm text-slate-500">
            老师复核结果：{result.review.final_score ?? result.total_score} 分
            {result.review.reviewer ? `（复核人：${result.review.reviewer}）` : ""}
          </p>
          {result.review.comment ? (
            <p className="mt-1 text-base text-ink">评语：{result.review.comment}</p>
          ) : null}
        </div>
      ) : null}

      {hasObjective ? (
        <section className="mb-5">
          <h3 className="mb-2 text-base font-semibold text-ink">客观题</h3>
          <ul className="space-y-3">
            {result.objective.map((item) => {
              const verdict = objectiveVerdict(item);
              return (
                <li
                  key={item.item_no}
                  className="rounded-card border border-surface-line bg-white px-4 py-3"
                >
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-base font-semibold text-ink">第 {item.item_no} 题</span>
                    <Badge tone={verdict.tone}>{verdict.label}</Badge>
                    <Badge tone="muted">
                      {item.score} / {item.full_score} 分
                    </Badge>
                    {item.rule_id ? <Badge tone="muted">规则 {item.rule_id}</Badge> : null}
                  </div>
                  <p className="mt-2 text-base text-ink">{item.stem}</p>
                  <p className="mt-1 text-sm text-slate-500">
                    你的答案：{item.student_answer || "（未作答）"}　标准答案：{item.answer || "（无）"}
                  </p>
                </li>
              );
            })}
          </ul>
        </section>
      ) : null}

      {hasSubjective ? (
        <section>
          <h3 className="mb-2 text-base font-semibold text-ink">主观题</h3>
          <ul className="space-y-3">
            {result.subjective.map((item) => {
              const verdict = subjectiveVerdict(item);
              return (
                <li
                  key={item.item_no}
                  className="rounded-card border border-surface-line bg-white px-4 py-3"
                >
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-base font-semibold text-ink">第 {item.item_no} 题</span>
                    {verdict.pending ? (
                      <AiBadge />
                    ) : (
                      <Badge tone={verdict.tone}>{verdict.label}</Badge>
                    )}
                    <Badge tone="muted">参考分 {item.reference_score} 分</Badge>
                    <Badge tone="muted">{scoreRangeLabel(item.score_range)}</Badge>
                  </div>
                  <p className="mt-2 text-base text-ink">{item.stem}</p>
                  <p className="mt-1 text-sm text-slate-500">
                    {verdict.pending
                      ? "这个分数是模型给的参考分，要等老师复核才是正式成绩。"
                      : "老师已经复核过，按复核后的分数算。"}
                  </p>
                  {item.review?.comment ? (
                    <p className="mt-1 text-sm text-slate-500">评语：{item.review.comment}</p>
                  ) : null}
                </li>
              );
            })}
          </ul>
        </section>
      ) : null}
    </Card>
  );
}
