"use client";

import { AlertTriangle, ClipboardList, Sparkles } from "lucide-react";

import { Badge, Card, EmptyState, ProgressRing } from "@/components/ui";
import type { ImageGradingResultOut } from "@/lib/types";

import { scoreTone } from "./imageGradingMeta";
import { PracticeSection } from "./PracticeSection";
import { QuestionExplainCard } from "./QuestionExplainCard";
import { SuggestionsSection } from "./SuggestionsSection";
import { SummarySection } from "./SummarySection";

/**
 * 图片批改结果区。
 *
 * 顺序按「先给结论，再给理由，最后给下一步」排：
 * 识别提醒 → 降级提示 → 总分 → 逐题讲解 → 整体评语 → 下一步怎么练 → 举一反三。
 */
export function ImageGradingResultCard({ result }: { result: ImageGradingResultOut }) {
  const rate = result.score_rate;

  return (
    <div className="grid gap-5">
      {result.recognition_warning ? (
        <div role="alert" className="rounded-lg border border-warning/25 bg-warning-soft px-4 py-3">
          <div className="flex items-start gap-3">
            <AlertTriangle aria-hidden className="mt-0.5 h-5 w-5 shrink-0 text-warning" />
            <div className="min-w-0">
              <p className="text-base font-semibold text-fg">识别提醒</p>
              <p className="mt-1 text-base text-fg/80">{result.recognition_warning}</p>
            </div>
          </div>
        </div>
      ) : null}

      {result.degraded ? (
        <div role="status" className="rounded-lg border border-warning/25 bg-warning-soft px-4 py-3">
          <div className="flex items-start gap-3">
            <AlertTriangle aria-hidden className="mt-0.5 h-5 w-5 shrink-0 text-warning" />
            <div className="min-w-0">
              <p className="text-base font-semibold text-fg">这次没走 AI 判分，用的是规则兜底</p>
              {result.degrade_reason ? (
                <p className="mt-1 text-base text-fg/80">{result.degrade_reason}</p>
              ) : null}
            </div>
          </div>
        </div>
      ) : null}

      <Card title="本次成绩" description="总分按图片里识别出的题目累加">
        <div className="flex flex-wrap items-center gap-6 rounded-lg border border-line bg-surface-2 p-4">
          <ProgressRing value={rate} label="得分率" tone={scoreTone(rate)} />
          <div className="min-w-0 flex-1">
            <p className="text-sm text-muted">本次总分</p>
            <p className="mt-1 flex flex-wrap items-baseline gap-2">
              <span className="text-display font-bold tabular-nums text-fg">
                {result.total_score}
              </span>
              <span className="text-base text-muted">/ {result.full_score} 分</span>
            </p>
            <p className="mt-1 text-sm text-muted">
              共 {result.questions.length} 道题，得分率 {rate}%
            </p>
            {/* 角标放卡内而不是卡头：窄屏下卡头会被挤成竖排 */}
            <div className="mt-3 flex flex-wrap items-center gap-2">
              {result.ai_model ? (
                <Badge tone="neutral" icon={<Sparkles aria-hidden className="h-3.5 w-3.5" />}>
                  AI 判分 · {result.ai_model}
                </Badge>
              ) : null}
              {result.ai_provider ? <Badge tone="neutral">来源 {result.ai_provider}</Badge> : null}
            </div>
          </div>
        </div>
        <p className="mt-3 text-sm text-muted">
          这次分数由 AI 判分给出，正式成绩以老师复核为准。
        </p>
      </Card>

      <section className="grid gap-4">
        <h2 className="text-title font-semibold text-fg">逐题讲解</h2>
        {result.questions.length ? (
          <ul className="grid gap-4">
            {result.questions.map((question) => (
              <li key={question.item_no}>
                <QuestionExplainCard question={question} />
              </li>
            ))}
          </ul>
        ) : (
          <EmptyState
            icon={<ClipboardList className="h-5 w-5" />}
            title="没有识别出题目"
            description="图片里没找到完整的题目，重新拍一张更清晰、光线更足的试试。"
          />
        )}
      </section>

      <SummarySection summary={result.summary} />
      <SuggestionsSection suggestions={result.suggestions} />
      <PracticeSection practice={result.practice} />
    </div>
  );
}
