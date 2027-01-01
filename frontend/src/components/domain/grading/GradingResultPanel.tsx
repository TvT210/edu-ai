"use client";

import { AlertTriangle, ClipboardList } from "lucide-react";

import { MathText } from "@/components/domain/math/MathText";
import {
  AiBadge,
  Badge,
  Card,
  DataTable,
  EmptyState,
  Meter,
  ProgressRing,
  type Column,
} from "@/components/ui";
import type {
  GradingResultOut,
  ObjectiveDetailOut,
  SubjectiveDetailOut,
} from "@/lib/types";

import {
  degradedNotice,
  objectiveVerdict,
  scoreRangeLabel,
  subjectiveVerdict,
  type Tone,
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
          icon={<ClipboardList className="h-5 w-5" />}
          title="还没有批改明细"
          description="等判分任务跑完，这里会列出每道题的得分和依据。"
        />
      </Card>
    );
  }

  const percent = result.full_score > 0 ? Math.round((result.total_score / result.full_score) * 100) : 0;
  const objectiveScore = result.objective.reduce((sum, item) => sum + item.score, 0);
  const subjectiveScore = result.subjective.reduce((sum, item) => sum + item.reference_score, 0);
  const lostScore = Math.max(0, result.full_score - result.total_score);

  const objectiveColumns: Column<ObjectiveDetailOut>[] = [
    {
      key: "item_no",
      title: "题号",
      render: (item) => `第 ${item.item_no} 题`,
    },
    {
      key: "stem",
      title: "题目",
      render: (item) => (
        <div className="min-w-48">
          <p className="text-base text-fg">
            <MathText text={item.stem} />
          </p>
          <p className="mt-1 text-sm text-muted">
            你的答案：{item.student_answer || "（未作答）"}　标准答案：{item.answer || "（无）"}
          </p>
        </div>
      ),
    },
    {
      key: "verdict",
      title: "对错",
      render: (item) => {
        const verdict = objectiveVerdict(item);
        return <Badge tone={verdict.tone}>{verdict.label}</Badge>;
      },
    },
    {
      key: "score",
      title: "得分",
      align: "right",
      render: (item) => `${item.score} / ${item.full_score} 分`,
    },
    {
      key: "rule",
      title: "规则编号",
      render: (item) => (item.rule_id ? `规则 ${item.rule_id}` : "—"),
    },
  ];

  return (
    <Card
      title={title}
      description="总分按客观题得分与主观题参考分合计，正式成绩以老师复核为准"
      extra={
        <div className="flex flex-wrap items-center gap-2">
          <Badge tone="primary">
            {result.total_score} / {result.full_score} 分
          </Badge>
          {result.review ? <Badge tone="success">已复核</Badge> : null}
          {degraded ? <Badge tone="warning">已降级</Badge> : null}
          {result.ai_model ? (
            <Badge tone="neutral">AI 判分 · {result.ai_model}</Badge>
          ) : null}
        </div>
      }
    >
      {degraded ? (
        <div
          role="alert"
          className="mb-4 rounded-lg border border-warning/25 bg-warning-soft px-4 py-3"
        >
          <div className="flex items-start gap-3">
            <AlertTriangle aria-hidden className="mt-0.5 h-5 w-5 shrink-0 text-warning" />
            <div className="min-w-0">
              <p className="text-base font-semibold text-fg">{degraded.title}</p>
              <p className="mt-1 text-base text-fg/80">{degraded.description}</p>
            </div>
          </div>
        </div>
      ) : null}

      <div className="flex flex-wrap items-center gap-6 rounded-lg border border-line bg-surface-2 p-4">
        <ProgressRing
          value={percent}
          label="得分率"
          tone={degraded ? "warning" : percent >= 60 ? "success" : "danger"}
        />
        <div className="min-w-0 flex-1">
          <p className="text-sm text-muted">本次总分</p>
          <p className="mt-1 flex flex-wrap items-baseline gap-2">
            <span className="text-display font-bold tabular-nums text-fg">
              {result.total_score}
            </span>
            <span className="text-base text-muted">/ {result.full_score} 分</span>
          </p>
          <p className="mt-1 text-sm text-muted">
            满分 {result.full_score} 分，客观题 {objectiveScore} 分，主观题参考分 {subjectiveScore} 分
          </p>
        </div>
        <div className="w-full sm:w-56">
          <Meter
            segments={[
              { label: "客观题", value: objectiveScore, tone: "success" },
              { label: "主观题参考分", value: subjectiveScore, tone: "warning" },
              { label: "失分", value: lostScore, tone: "danger" },
            ]}
          />
        </div>
      </div>

      {result.review ? (
        <div className="mt-4 rounded-lg border border-success/25 bg-success-soft px-4 py-3">
          <p className="text-sm text-muted">
            老师复核结果：{result.review.final_score ?? result.total_score} 分
            {result.review.reviewer ? `（复核人：${result.review.reviewer}）` : ""}
          </p>
          {result.review.comment ? (
            <p className="mt-1 text-base text-fg">评语：{result.review.comment}</p>
          ) : null}
        </div>
      ) : null}

      {hasObjective ? (
        <section className="mt-5">
          <h3 className="mb-2 text-title font-semibold text-fg">客观题</h3>
          <DataTable
            columns={objectiveColumns}
            rows={result.objective}
            caption="每道客观题的判分对错、得分与规则编号"
          />
        </section>
      ) : null}

      {hasSubjective ? (
        <section className="mt-5">
          <h3 className="mb-2 text-title font-semibold text-fg">主观题</h3>
          <ul className="grid gap-3">
            {result.subjective.map((item) => {
              const verdict = subjectiveVerdict(item);
              return (
                <SubjectiveCard key={item.item_no} item={item} verdict={verdict} />
              );
            })}
          </ul>
        </section>
      ) : null}
    </Card>
  );
}

function SubjectiveCard({
  item,
  verdict,
}: {
  item: SubjectiveDetailOut;
  verdict: { label: string; tone: Tone; pending: boolean };
}) {
  return (
    <li className="rounded-lg border border-line bg-surface-2 p-4">
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-base font-semibold text-fg">第 {item.item_no} 题</span>
        {verdict.pending ? (
          <AiBadge />
        ) : (
          <Badge tone={verdict.tone}>{verdict.label}</Badge>
        )}
        <Badge tone="primary">参考分 {item.reference_score} 分</Badge>
        <Badge>{scoreRangeLabel(item.score_range)}</Badge>
      </div>
      <p className="mt-2 text-base text-fg">
        <MathText text={item.stem} />
      </p>
      <p className="mt-1 text-sm text-muted">
        {verdict.pending
          ? "这个分数是模型给的参考分，要等老师复核才是正式成绩。"
          : "老师已经复核过，按复核后的分数算。"}
      </p>
      {item.review?.comment ? (
        <p className="mt-1 text-sm text-muted">评语：{item.review.comment}</p>
      ) : null}
    </li>
  );
}
