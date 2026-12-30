"use client";

import { Badge } from "@/components/ui";
import type { Blueprint, BlueprintItem, QuestionType } from "@/lib/types";
import { DIFFICULTIES, QUESTION_TYPES, TYPE_LABEL } from "./labels";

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
    <div className="space-y-5">
      {/* 题型配额 */}
      <div>
        <div className="mb-2 flex items-center justify-between">
          <h3 className="text-base font-semibold">题型配额</h3>
          <Badge tone="brand">
            共 {totalCount} 题 · 满分 {totalScore} 分
          </Badge>
        </div>
        <div className="grid gap-2 sm:grid-cols-2">
          {value.items.map((item) => (
            <div
              key={item.question_type}
              className="enter flex items-center gap-3 rounded-card border border-surface-line bg-surface px-4 py-3"
            >
              <span className="w-14 shrink-0 text-base">{TYPE_LABEL[item.question_type]}</span>
              <div className="flex items-center gap-1">
                <button
                  type="button"
                  aria-label={`减少${TYPE_LABEL[item.question_type]}题数`}
                  onClick={() => updateItem(item.question_type, { count: Math.max(0, item.count - 1) })}
                  className="tap h-8 w-8 rounded-pill border border-surface-line bg-white text-lg leading-none text-slate-500 hover:text-brand"
                >
                  −
                </button>
                <span className="w-8 text-center text-lg font-semibold tabular-nums">{item.count}</span>
                <button
                  type="button"
                  aria-label={`增加${TYPE_LABEL[item.question_type]}题数`}
                  onClick={() => updateItem(item.question_type, { count: item.count + 1 })}
                  className="tap h-8 w-8 rounded-pill bg-brand-soft text-lg leading-none text-brand hover:bg-brand/20"
                >
                  ＋
                </button>
              </div>
              <label className="ml-auto flex items-center gap-2 text-sm text-slate-500">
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
                  className="w-16 rounded-pill border border-surface-line bg-white px-2 py-1 text-base tabular-nums"
                />
                分
              </label>
            </div>
          ))}
        </div>
        <p className="mt-2 text-sm text-slate-500">
          题型：{QUESTION_TYPES.map((t) => TYPE_LABEL[t]).join(" / ")}，把不需要的题型题数调成 0 即可。
        </p>
      </div>

      {/* 难度配比 */}
      <div>
        <h3 className="mb-2 text-base font-semibold">难度配比</h3>
        <div className="space-y-3">
          {DIFFICULTIES.map((difficulty) => {
            const raw = value.difficulty_ratio[difficulty] ?? 0;
            const percent = Math.round((raw / ratioSum) * 100);
            return (
              <div key={difficulty} className="flex items-center gap-3">
                <span className="w-10 shrink-0 text-base">{difficulty}</span>
                <input
                  type="range"
                  min={0}
                  max={100}
                  step={5}
                  value={raw}
                  aria-label={`${difficulty}占比`}
                  onChange={(e) => setRatio(difficulty, Number(e.target.value))}
                  className="h-2 flex-1 cursor-pointer accent-brand"
                />
                <span className="w-12 text-right text-base font-semibold tabular-nums">{percent}%</span>
              </div>
            );
          })}
        </div>
      </div>

      {/* 知识点范围 */}
      <div>
        <h3 className="mb-2 text-base font-semibold">知识点范围</h3>
        <input
          type="text"
          defaultValue={value.knowledge_points.join("、")}
          placeholder="留空表示不限，例如：一元二次方程、二次函数"
          onBlur={(e) => setKnowledgePoints(e.target.value)}
          className="w-full rounded-card border border-surface-line bg-white px-4 py-3 text-base"
        />
        <p className="mt-2 text-sm text-slate-500">用顿号或逗号分隔；留空表示从全部知识点抽题。</p>
      </div>
    </div>
  );
}
