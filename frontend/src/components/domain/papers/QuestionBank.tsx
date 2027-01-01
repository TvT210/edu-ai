"use client";

import { useEffect, useMemo, useState } from "react";

import { BookOpen, RotateCcw, SearchX } from "lucide-react";

import { FigureView } from "@/components/domain/figure/FigureView";
import type { FigureComputed, FigureSpec } from "@/components/domain/figure/figureMath";
import { MathText } from "@/components/domain/math/MathText";
import {
  Badge,
  Button,
  Chip,
  EmptyState,
  ErrorState,
  Segmented,
  Skeleton,
} from "@/components/ui";
import { ApiError, api } from "@/lib/api";
import type { QuestionOut, QuestionStatus, QuestionType } from "@/lib/types";
import {
  DIFFICULTIES,
  DIFFICULTY_TONE,
  QUESTION_TYPES,
  TYPE_LABEL,
  TYPE_TONE,
  type BadgeTone,
} from "./labels";

const STATUS_META: Record<QuestionStatus, { text: string; tone: BadgeTone }> = {
  reviewed: { text: "已审", tone: "success" },
  draft: { text: "待审", tone: "warning" },
  rejected: { text: "退回", tone: "danger" },
};

type StatusFilter = "all" | QuestionStatus;
type TypeFilter = "all" | QuestionType;
type DifficultyFilter = "all" | (typeof DIFFICULTIES)[number];

const STATUS_OPTIONS: { value: StatusFilter; label: string }[] = [
  { value: "all", label: "全部" },
  { value: "reviewed", label: "已审" },
  { value: "draft", label: "待审" },
  { value: "rejected", label: "退回" },
];

const DIFFICULTY_OPTIONS: { value: DifficultyFilter; label: string }[] = [
  { value: "all", label: "全部" },
  ...DIFFICULTIES.map((difficulty) => ({ value: difficulty as DifficultyFilter, label: difficulty })),
];

/** 题库侧栏：组卷只能抽走已审题，所以状态必须一眼可见，并支持按题型/状态/难度筛选。 */
export function QuestionBank() {
  const [rows, setRows] = useState<QuestionOut[] | null>(null);
  const [error, setError] = useState("");
  const [reloadKey, setReloadKey] = useState(0);
  const [statusFilter, setStatusFilter] = useState<StatusFilter>("all");
  const [typeFilter, setTypeFilter] = useState<TypeFilter>("all");
  const [difficultyFilter, setDifficultyFilter] = useState<DifficultyFilter>("all");

  useEffect(() => {
    let alive = true;
    setRows(null);
    setError("");
    api
      .get<QuestionOut[]>("/api/v1/questions?limit=50")
      .then((data) => {
        if (alive) setRows(data);
      })
      .catch((err: unknown) => {
        if (!alive) return;
        setError(err instanceof ApiError ? err.message : "题库加载失败");
        setRows([]);
      });
    return () => {
      alive = false;
    };
  }, [reloadKey]);

  const filtered = useMemo(() => {
    const list = rows ?? [];
    return list.filter(
      (q) =>
        (statusFilter === "all" || q.status === statusFilter) &&
        (typeFilter === "all" || q.question_type === typeFilter) &&
        (difficultyFilter === "all" || q.difficulty === difficultyFilter),
    );
  }, [rows, statusFilter, typeFilter, difficultyFilter]);

  const hasFilter = statusFilter !== "all" || typeFilter !== "all" || difficultyFilter !== "all";

  const resetFilters = () => {
    setStatusFilter("all");
    setTypeFilter("all");
    setDifficultyFilter("all");
  };

  return (
    <div className="space-y-4">
      {/* 筛选：审题状态 / 题型 / 难度 */}
      <div className="flex flex-col gap-3 rounded-md border border-line bg-surface-2 p-3.5">
        <div
          role="group"
          aria-label="审题状态筛选"
          className="flex flex-wrap items-center gap-2"
        >
          <span className="w-16 shrink-0 text-sm text-muted">审题状态</span>
          <Segmented size="sm" value={statusFilter} onChange={setStatusFilter} options={STATUS_OPTIONS} />
        </div>
        <div role="group" aria-label="题型筛选" className="flex flex-wrap items-center gap-2">
          <span className="w-16 shrink-0 text-sm text-muted">题型</span>
          <div className="flex flex-wrap gap-1.5">
            <Chip active={typeFilter === "all"} onClick={() => setTypeFilter("all")}>
              全部
            </Chip>
            {QUESTION_TYPES.map((questionType) => (
              <Chip
                key={questionType}
                active={typeFilter === questionType}
                onClick={() => setTypeFilter(questionType)}
              >
                {TYPE_LABEL[questionType]}
              </Chip>
            ))}
          </div>
        </div>
        <div role="group" aria-label="难度筛选" className="flex flex-wrap items-center gap-2">
          <span className="w-16 shrink-0 text-sm text-muted">难度</span>
          <Segmented
            size="sm"
            value={difficultyFilter}
            onChange={setDifficultyFilter}
            options={DIFFICULTY_OPTIONS}
          />
        </div>
      </div>

      {error ? (
        <ErrorState
          title="题库没取到"
          message={error}
          action={
            <Button
              size="sm"
              variant="soft"
              icon={<RotateCcw aria-hidden className="h-4 w-4" />}
              onClick={() => setReloadKey((key) => key + 1)}
            >
              重试
            </Button>
          }
        />
      ) : rows === null ? (
        <div className="space-y-2.5">
          <Skeleton className="h-20 w-full" />
          <Skeleton className="h-20 w-full" />
          <Skeleton className="h-20 w-full" />
        </div>
      ) : rows.length === 0 ? (
        <EmptyState
          icon={<BookOpen aria-hidden className="h-5 w-5" />}
          title="题库还是空的"
          description="先录入或让 AI 出几道题，审题通过后就能组卷。"
        />
      ) : filtered.length === 0 ? (
        <EmptyState
          icon={<SearchX aria-hidden className="h-5 w-5" />}
          title="没有符合筛选的题"
          description="换个题型、审题状态或难度试试，也可以清空筛选看全部。"
          action={
            <Button size="sm" variant="secondary" onClick={resetFilters}>
              清空筛选
            </Button>
          }
        />
      ) : (
        <>
          <ul className="space-y-2.5">
            {filtered.map((q, index) => {
              const status = STATUS_META[q.status];
              return (
                <li
                  key={q.id}
                  className="enter lift rounded-md border border-line bg-surface px-4 py-3.5 shadow-soft"
                  style={{ animationDelay: `${Math.min(index, 8) * 40}ms` }}
                >
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge size="sm" tone={TYPE_TONE[q.question_type]}>
                      {TYPE_LABEL[q.question_type]}
                    </Badge>
                    <Badge size="sm" tone={status.tone}>
                      {status.text}
                    </Badge>
                    <Badge size="sm" tone={DIFFICULTY_TONE[q.difficulty] ?? "neutral"}>
                      {q.difficulty}
                    </Badge>
                    <span className="ml-auto text-sm text-subtle">
                      {q.knowledge_point || "未标注知识点"}
                    </span>
                  </div>
                  <p className="mt-2.5 text-base leading-relaxed text-fg">
                    <MathText text={q.stem} />
                  </p>
                  {q.figure && Object.keys(q.figure).length > 0 ? (
                    <div className="mt-3 max-w-md">
                      <FigureView
                        spec={q.figure as FigureSpec}
                        computed={q.figure as FigureComputed}
                        interactive={false}
                      />
                    </div>
                  ) : null}
                </li>
              );
            })}
          </ul>
          <p className="text-sm text-muted">
            共 {rows.length} 道题，当前显示 {filtered.length} 道；只有「已审」题能进卷。
          </p>
        </>
      )}
    </div>
  );
}
