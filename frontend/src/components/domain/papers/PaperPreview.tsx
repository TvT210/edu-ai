"use client";

import { Download, FileText, ListChecks } from "lucide-react";

import { MathText } from "@/components/domain/math/MathText";
import { Badge, Button, Meter, Progress } from "@/components/ui";
import type { ExportOut, PaperOut, QuestionType } from "@/lib/types";
import { DIFFICULTY_TONE, TYPE_LABEL, TYPE_TONE } from "./labels";

const SCORE_TONES = ["primary", "accent", "info", "success", "warning", "danger"] as const;

/**
 * 试卷预览：题号、分值、题型与难度标签；导出按钮在页脚。
 * 题目逐条错峰入场，读起来像一份真的卷子。
 */
export function PaperPreview({
  paper,
  exporting,
  exportInfo,
  onExport,
}: {
  paper: PaperOut;
  exporting: boolean;
  exportInfo: ExportOut | null;
  onExport: (format: "docx" | "md", includeAnswers: boolean) => void;
}) {
  const maxScore = paper.items.reduce((sum, item) => sum + item.score, 0) || 1;
  const actual = paper.difficulty_actual ?? {};
  const target = paper.difficulty_target ?? {};
  const actualText = Object.entries(actual)
    .map(([key, value]) => `${key} ${value}`)
    .join(" · ");
  const targetText = Object.entries(target)
    .map(([key, value]) => `${key} ${value}%`)
    .join(" / ");

  // 按题型汇总分值，用分段条一眼看清整张卷子的分值分布
  const scoreByType = new Map<QuestionType, number>();
  for (const item of paper.items) {
    scoreByType.set(item.question_type, (scoreByType.get(item.question_type) ?? 0) + item.score);
  }
  const scoreSegments = Array.from(scoreByType, ([type, score], index) => ({
    label: TYPE_LABEL[type],
    value: score,
    tone: SCORE_TONES[index % SCORE_TONES.length],
  }));

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <Badge tone="primary" icon={<ListChecks aria-hidden className="h-3.5 w-3.5" />}>
          {paper.items.length} 题
        </Badge>
        <Badge tone="success">满分 {paper.total_score} 分</Badge>
        <Badge tone="neutral">{paper.subject}</Badge>
        {actualText ? (
          <Badge tone="warning">
            难度分布 {actualText}
            {targetText ? `（目标 ${targetText}）` : ""}
          </Badge>
        ) : null}
      </div>

      {scoreSegments.length ? (
        <div className="rounded-md border border-line bg-surface-2 p-4">
          <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-base font-semibold text-fg">分值占比</h3>
            <span className="text-sm text-muted">按题型统计 · 满分 {maxScore} 分</span>
          </div>
          <Meter segments={scoreSegments} />
        </div>
      ) : null}

      <ol className="space-y-3">
        {paper.items.map((item, index) => (
          <li
            key={item.question_id}
            className="enter lift rounded-md border border-line bg-surface px-4 py-3.5 shadow-soft"
            style={{ animationDelay: `${Math.min(index, 8) * 50}ms` }}
          >
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-base font-semibold tabular-nums text-fg">
                {item.item_no}.
              </span>
              <Badge size="sm" tone={TYPE_TONE[item.question_type]}>
                {TYPE_LABEL[item.question_type]}
              </Badge>
              <Badge size="sm" tone={DIFFICULTY_TONE[item.difficulty] ?? "neutral"}>
                {item.difficulty}
              </Badge>
              <span className="ml-auto text-base font-medium tabular-nums text-muted">
                {item.score} 分
              </span>
            </div>
            <p className="mt-2 text-base leading-relaxed text-fg">
              <MathText text={item.stem} />
            </p>
            {item.knowledge_point ? (
              <p className="mt-1.5 text-sm text-muted">知识点：{item.knowledge_point}</p>
            ) : null}
            <Progress
              value={(item.score / maxScore) * 100}
              tone="primary"
              active={false}
              showPercent={false}
              className="mt-3"
            />
          </li>
        ))}
      </ol>

      <div className="flex flex-wrap items-center gap-3 border-t border-line pt-4">
        <Button
          onClick={() => onExport("docx", true)}
          loading={exporting}
          icon={<Download aria-hidden className="h-4 w-4" />}
        >
          导出 Word（含答案）
        </Button>
        <Button variant="soft" onClick={() => onExport("docx", false)} loading={exporting}>
          导出 Word（仅试题）
        </Button>
        <Button
          variant="ghost"
          onClick={() => onExport("md", false)}
          loading={exporting}
          icon={<FileText aria-hidden className="h-4 w-4" />}
        >
          导出 Markdown
        </Button>
        {exportInfo ? (
          <a
            href={exportInfo.download_url}
            className="tap inline-flex items-center"
            aria-label={`下载 ${exportInfo.filename}`}
          >
            <Badge tone="success" icon={<Download aria-hidden className="h-3.5 w-3.5" />}>
              {exportInfo.filename}
            </Badge>
          </a>
        ) : null}
      </div>
    </div>
  );
}
