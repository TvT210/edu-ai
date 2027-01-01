"use client";

import { Minus, Plus } from "lucide-react";

import { Badge, Meter, TextInput } from "@/components/ui";
import type { Blueprint, BlueprintItem, QuestionType } from "@/lib/types";
import {
  DIFFICULTIES,
  DIFFICULTY_TONE,
  QUESTION_TYPES,
  TYPE_LABEL,
  TYPE_TONE,
} from "./labels";

const DIFFICULTY_METER_TONES = ["success", "warning", "danger"] as const;

/**
 * 配比编辑器：题型配额 + 难度配比 + 知识点范围。
 * 只改配比，不发请求；组卷由页面统一触发（服务端是权威实现）。
 */
export function BlueprintEditor({
  value,
  onChange,
}: {
  value: Blueprint;
  onChange: (next: Blueprint) => void;
}) {
  const totalCount = value.items.reduce((sum, item) => sum + item.count, 0);
  const totalScore = value.items.reduce((sum, item) => sum + item.count * item.score, 0);
  const ratioSum = Object.values(value.difficulty_ratio).reduce((sum, v) => sum + v, 0) || 1;

  const updateItem = (questionType: QuestionType, patch: Partial<BlueprintItem>) => {
    onChange({
      ...value,
      items: value.items.map((item) =>
        item.question_type === questionType ? { ...item, ...patch } : item,
      ),
    });
  };

  const setRatio = (difficulty: string, next: number) => {
    onChange({
      ...value,
      difficulty_ratio: { ...value.difficulty_ratio, [difficulty]: next },
    });
  };

  const setKnowledgePoints = (raw: string) => {
    onChange({
      ...value,
      knowledge_points: raw
        .split(/[,，、\s]+/)
        .map((k) => k.trim())
        .filter(Boolean),
    });
  };

  return (
    <div className="space-y-6">
      {/* 题型配额 */}
      <div>
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-base font-semibold text-fg">题型配额</h3>
          <Badge tone="primary">
            共 {totalCount} 题 · 满分 {totalScore} 分
          </Badge>
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          {value.items.map((item, index) => (
            <div
              key={item.question_type}
              className="enter flex flex-wrap items-center gap-3 rounded-md border border-line bg-surface-2 p-3.5"
              style={{ animationDelay: `${index * 50}ms` }}
            >
              <Badge size="sm" tone={TYPE_TONE[item.question_type]}>
                {TYPE_LABEL[item.question_type]}
              </Badge>
              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  aria-label={`减少${TYPE_LABEL[item.question_type]}题数`}
                  onClick={() =>
                    updateItem(item.question_type, { count: Math.max(0, item.count - 1) })
                  }
                  disabled={item.count <= 0}
                  className="tap flex h-9 w-9 items-center justify-center rounded-pill border border-line bg-surface text-fg transition-colors hover:border-line-strong disabled:cursor-not-allowed disabled:opacity-45"
                >
                  <Minus aria-hidden className="h-4 w-4" />
                </button>
                <span className="w-9 text-center text-lg font-semibold tabular-nums text-fg">
                  {item.count}
                </span>
                <button
                  type="button"
                  aria-label={`增加${TYPE_LABEL[item.question_type]}题数`}
                  onClick={() => updateItem(item.question_type, { count: item.count + 1 })}
                  className="tap flex h-9 w-9 items-center justify-center rounded-pill bg-primary-soft text-primary transition-colors hover:brightness-95"
                >
                  <Plus aria-hidden className="h-4 w-4" />
                </button>
              </div>
              <label className="ml-auto flex items-center gap-2 text-base text-muted">
                每题
                <input
                  type="number"
                  min={1}
                  max={30}
                  step={0.5}
                  value={item.score}
                  onChange={(e) =>
                    updateItem(item.question_type, { score: Number(e.target.value) || 1 })
                  }
                  className="w-20 rounded-md border border-line bg-surface px-2 py-1.5 text-center text-base tabular-nums text-fg outline-none transition-colors focus:border-primary/60 focus:ring-2 focus:ring-primary/15"
                />
                分
              </label>
            </div>
          ))}
        </div>
        <p className="mt-2.5 text-sm text-muted">
          题型：{QUESTION_TYPES.map((t) => TYPE_LABEL[t]).join(" / ")}
          ，把不需要的题型题数调成 0 即可。
        </p>
      </div>

      {/* 难度配比 */}
      <div>
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-base font-semibold text-fg">难度配比</h3>
          <span className="text-sm text-muted">按比例归一化，合计不必等于 100</span>
        </div>
        <div className="space-y-3.5">
          {DIFFICULTIES.map((difficulty) => {
            const raw = value.difficulty_ratio[difficulty] ?? 0;
            const percent = Math.round((raw / ratioSum) * 100);
            return (
              <div key={difficulty} className="flex items-center gap-3">
                <span className="w-14 shrink-0">
                  <Badge size="sm" tone={DIFFICULTY_TONE[difficulty] ?? "neutral"}>
                    {difficulty}
                  </Badge>
                </span>
                <input
                  type="range"
                  min={0}
                  max={100}
                  step={5}
                  value={raw}
                  aria-label={`${difficulty}占比`}
                  onChange={(e) => setRatio(difficulty, Number(e.target.value))}
                  className="h-2 flex-1 cursor-pointer accent-primary"
                />
                <span className="w-12 text-right text-base font-semibold tabular-nums text-fg">
                  {percent}%
                </span>
              </div>
            );
          })}
        </div>
        <div className="mt-3">
          <Meter
            segments={DIFFICULTIES.map((difficulty, index) => ({
              label: difficulty,
              value: value.difficulty_ratio[difficulty] ?? 0,
              tone: DIFFICULTY_METER_TONES[index % DIFFICULTY_METER_TONES.length],
            }))}
          />
        </div>
      </div>

      {/* 知识点范围 */}
      <div>
        <h3 className="mb-2 text-base font-semibold text-fg">知识点范围</h3>
        <TextInput
          type="text"
          defaultValue={value.knowledge_points.join("、")}
          placeholder="留空表示不限，例如：一元二次方程、二次函数"
          onBlur={(e) => setKnowledgePoints(e.target.value)}
        />
        <p className="mt-2 text-sm text-muted">用顿号或逗号分隔；留空表示从全部知识点抽题。</p>
      </div>
    </div>
  );
}
