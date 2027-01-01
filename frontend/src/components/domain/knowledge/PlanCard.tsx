"use client";

import { CalendarClock, ListChecks } from "lucide-react";

import { Badge, EmptyState } from "@/components/ui";

import {
  PLAN_KIND_TEXT,
  PRIORITY_TEXT,
  PRIORITY_TONE,
  sortPlanItems,
} from "./knowledgeMeta";
import type { PlanItem, PlanKind } from "./types";

/**
 * 一条计划：标题 + 为什么（reason）+ 可执行动作清单 + 优先级 + 建议时限。
 *
 * 动作要具体到"重做哪类题 / 看哪种图 / 复习哪个公式"，
 * 不写"加强练习"这类没法照着做的空话。
 */
export function PlanCard({ item }: { item: PlanItem }) {
  return (
    <li className="rounded-md border border-line bg-surface-2 p-4">
      <div className="flex flex-wrap items-center gap-2">
        <p className="text-base font-semibold text-fg">{item.title}</p>
        <Badge tone={PRIORITY_TONE[item.priority]} size="sm">
          {PRIORITY_TEXT[item.priority]}
        </Badge>
        {item.due_hint ? (
          <Badge tone="neutral" size="sm" icon={<CalendarClock className="h-3.5 w-3.5" />}>
            {item.due_hint}
          </Badge>
        ) : null}
      </div>

      <p className="mt-1.5 text-base text-fg/80">{item.reason}</p>

      {item.actions.length ? (
        <ul className="mt-3 space-y-1.5">
          {item.actions.map((action) => (
            <li key={action} className="flex items-start gap-2 text-base text-fg">
              <ListChecks aria-hidden className="mt-1 h-4 w-4 shrink-0 text-primary" />
              <span>{action}</span>
            </li>
          ))}
        </ul>
      ) : null}

      {item.point_names?.length ? (
        <p className="mt-3 text-sm text-muted">涉及知识点：{item.point_names.join("、")}</p>
      ) : null}
    </li>
  );
}

/** 某一类计划（预习 / 复习 / 习惯）的卡片列表。 */
export function PlanList({ kind, items }: { kind: PlanKind; items: PlanItem[] }) {
  const sorted = sortPlanItems(items);

  if (!sorted.length) {
    return (
      <EmptyState
        icon={<ListChecks className="h-5 w-5" />}
        title={`暂时没有${PLAN_KIND_TEXT[kind]}建议`}
        description="多做几道题、提交一次作业，系统就会按你的情况给出安排。"
      />
    );
  }

  return (
    <ul className="space-y-3">
      {sorted.map((item) => (
        <PlanCard key={`${item.type}-${item.title}`} item={item} />
      ))}
    </ul>
  );
}
