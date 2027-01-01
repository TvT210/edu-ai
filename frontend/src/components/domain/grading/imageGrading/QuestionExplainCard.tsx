"use client";

import { MathText } from "@/components/domain/math/MathText";
import { Badge, Card } from "@/components/ui";
import type { ImageGradingQuestionOut } from "@/lib/types";

import { errorTypeLabel, parseAnalysis } from "./imageGradingMeta";

/**
 * 逐题讲解卡。
 *
 * 排版意图：像老师讲题那样，一题一张卡，
 * 依次摆出「题目 → 标准答案 / 你的作答 → 错因 → 讲解」，
 * 讲解再按小标题拆段，不要塞成一行灰字。
 */
export function QuestionExplainCard({ question }: { question: ImageGradingQuestionOut }) {
  const blocks = parseAnalysis(question.analysis);
  const errorLabel = errorTypeLabel(question.error_type);

  return (
    <Card
      title={`第 ${question.item_no} 题`}
      description={question.knowledge_point || undefined}
      extra={
        <div className="flex flex-wrap items-center justify-end gap-2">
          <Badge tone={question.correct ? "success" : "warning"}>
            {question.correct ? "答对" : "答错"}
          </Badge>
          <Badge tone="neutral">
            {question.score} / {question.full_score} 分
          </Badge>
        </div>
      }
    >
      <div className="grid gap-4">
        <div>
          <p className="text-sm font-medium text-muted">题目</p>
          <p className="mt-1 text-base text-fg">
            <MathText text={question.stem || "（没有识别出题目）"} />
          </p>
        </div>

        <div className="grid gap-3 sm:grid-cols-2">
          <div className="rounded-md border border-success/25 bg-success-soft px-4 py-3">
            <p className="text-sm font-medium text-success">标准答案</p>
            <p className="mt-1 text-base text-fg">
              <MathText text={question.answer || "（无）"} />
            </p>
          </div>
          <div className="rounded-md border border-line bg-surface-2 px-4 py-3">
            <p className="text-sm font-medium text-muted">你的作答</p>
            <p className="mt-1 text-base text-fg">
              <MathText text={question.student_answer || "（未作答）"} />
            </p>
          </div>
        </div>

        {errorLabel ? (
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-sm text-muted">错因</span>
            <Badge tone="danger">{errorLabel}</Badge>
          </div>
        ) : null}

        <div>
          <p className="text-sm font-medium text-muted">讲解</p>
          {blocks.length ? (
            <div className="mt-2 grid gap-3">
              {blocks.map((block, index) =>
                block.label ? (
                  <div
                    key={index}
                    className="rounded-md border border-accent/20 bg-accent/10 px-4 py-3"
                  >
                    <p className="text-sm font-semibold text-accent">{block.label}</p>
                    <p className="mt-1 text-base text-fg">
                      <MathText text={block.text} />
                    </p>
                  </div>
                ) : (
                  <p key={index} className="text-base text-fg">
                    <MathText text={block.text} />
                  </p>
                ),
              )}
            </div>
          ) : (
            <p className="mt-1 text-base text-muted">这次没有生成讲解。</p>
          )}
        </div>
      </div>
    </Card>
  );
}
