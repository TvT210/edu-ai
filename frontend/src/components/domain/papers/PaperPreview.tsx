"use client";

import { Badge, Button, Progress } from "@/components/ui";
import type { ExportOut, PaperOut } from "@/lib/types";
import { DIFFICULTY_TONE, TYPE_LABEL } from "./labels";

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

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <Badge tone="brand">{paper.items.length} 题</Badge>
        <Badge tone="ok">满分 {paper.total_score} 分</Badge>
        <Badge tone="muted">{paper.subject}</Badge>
        {actualText ? (
          <Badge tone="warn">
            难度分布 {actualText}
            {targetText ? `（目标 ${targetText}）` : ""}
          </Badge>
        ) : null}
      </div>

      <ol className="space-y-3">
        {paper.items.map((item, i) => (
          <li
            key={item.question_id}
            className="enter rounded-card border border-surface-line bg-white px-4 py-3"
            style={{ animationDelay: `${i * 60}ms` }}
          >
            <div className="flex items-center gap-2">
              <span className="text-base font-semibold tabular-nums">{item.item_no}.</span>
              <Badge tone="brand">{TYPE_LABEL[item.question_type]}</Badge>
              <Badge tone={DIFFICULTY_TONE[item.difficulty] ?? "muted"}>{item.difficulty}</Badge>
              <span className="ml-auto text-base text-slate-500">{item.score} 分</span>
            </div>
            <p className="mt-2 text-base leading-relaxed">{item.stem}</p>
            {item.knowledge_point ? (
              <p className="mt-1 text-sm text-slate-500">知识点：{item.knowledge_point}</p>
            ) : null}
            <Progress
              value={(item.score / maxScore) * 100}
              tone="blue"
              active={false}
              showPercent={false}
              className="mt-2"
            />
          </li>
        ))}
      </ol>

      <div className="flex flex-wrap items-center gap-3">
        <Button onClick={() => onExport("docx", true)} loading={exporting}>
          导出 Word（含答案）
        </Button>
        <Button variant="soft" onClick={() => onExport("docx", false)} loading={exporting}>
          导出 Word（仅试题）
        </Button>
        <Button variant="ghost" onClick={() => onExport("md", false)} loading={exporting}>
          导出 Markdown
        </Button>
        {exportInfo ? (
          <a
            href={exportInfo.download_url}
            className="tap text-base font-medium text-brand underline decoration-brand/30 underline-offset-4"
          >
            ⬇ {exportInfo.filename}
          </a>
        ) : null}
      </div>
    </div>
  );
}
