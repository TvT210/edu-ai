"use client";

import { Grid3x3 } from "lucide-react";

import { Badge, EmptyState, Progress } from "@/components/ui";

import {
  cellLevel,
  cellSurface,
  groupByDimension,
  LEVEL_TEXT,
  LEVEL_TONE,
  remainingSamples,
} from "./knowledgeMeta";
import type { KnowledgeCell } from "./types";

/**
 * 知识矩阵热力图：知识点 × 维度。
 *
 * 颜色一律走语义令牌（按等级取底色），不写死颜色；
 * 每个格子同时给出文字（等级 + 掌握度），不靠颜色单独表意。
 */
export function KnowledgeMatrixHeatmap({ cells }: { cells: KnowledgeCell[] }) {
  if (!cells.length) {
    return (
      <EmptyState
        icon={<Grid3x3 className="h-5 w-5" />}
        title="这个学科还没有学习记录"
        description="做完几道题、提交一次作业，这里就会长出你的知识矩阵。"
      />
    );
  }

  const groups = groupByDimension(cells);

  return (
    <div className="space-y-5">
      {groups.map((group) => (
        <div key={group.dimension}>
          <p className="mb-2 text-sm font-medium text-muted">{group.dimension}</p>
          <ul className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
            {group.cells.map((cell) => (
              <li key={cell.point_id}>
                <MatrixCell cell={cell} />
              </li>
            ))}
          </ul>
        </div>
      ))}
    </div>
  );
}

/** 单个矩阵格子：等级 + 掌握度 + 学习进度。 */
export function MatrixCell({ cell }: { cell: KnowledgeCell }) {
  const level = cellLevel(cell);
  const hasScore = cell.mastery !== null && cell.mastery !== undefined;

  return (
    <div className={`rounded-md border p-3 ${cellSurface(cell)}`}>
      <div className="flex items-start justify-between gap-2">
        <p className="min-w-0 text-base font-medium text-fg">{cell.name}</p>
        <Badge tone={LEVEL_TONE[level]} size="sm">
          {/* 一次都没练过的点说"未开始"比"样本不足"更贴近事实 */}
          {cell.samples <= 0 ? LEVEL_TEXT.not_started : LEVEL_TEXT[level]}
        </Badge>
      </div>

      {hasScore ? (
        <p className="mt-1.5 text-sm tabular-nums text-fg/80">
          掌握度 {cell.mastery}% · 样本 {cell.samples} 条
        </p>
      ) : cell.samples > 0 ? (
        <p className="mt-1.5 text-sm text-fg/80">
          样本不足，还差 {remainingSamples(cell.samples)} 条作答
        </p>
      ) : (
        <p className="mt-1.5 text-sm text-fg/80">还没开始练，先补几条样本</p>
      )}

      <div className="mt-2">
        <Progress
          value={Math.round((cell.progress ?? 0) * 100)}
          tone={level === "proficient" ? "success" : level === "basic" ? "primary" : "warning"}
          showPercent={false}
          active={false}
          size="sm"
          label={`题库进度 ${Math.round((cell.progress ?? 0) * 100)}%`}
        />
      </div>

      {cell.tags.length ? (
        <ul className="mt-2 flex flex-wrap gap-1">
          {cell.tags.slice(0, 4).map((tag) => (
            <li
              key={tag}
              className="rounded-pill border border-line bg-surface/60 px-2 py-0.5 text-xs text-muted"
            >
              {tag}
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}
