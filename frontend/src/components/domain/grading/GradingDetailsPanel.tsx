"use client";

import { Badge, Card, EmptyState } from "@/components/ui";
import type { GradingDetailsOut } from "@/lib/types";

import { detailSourceLabel } from "./gradingMeta";

/**
 * 逐步依据。
 *
 * 每条得分都要能回溯：评分要点、命中与否、命中的原文片段、规则编号。
 * `details` 是汇总口径（复核优先），`history` 是全部留痕。
 */
export function GradingDetailsPanel({
  details,
  showHistory = false,
}: {
  details: GradingDetailsOut;
  showHistory?: boolean;
}) {
  const rows = details.details;
  const history = details.history;

  if (!rows.length && !history.length) {
    return (
      <Card title="逐步依据">
        <EmptyState
          icon="🔍"
          title="还没有评分依据"
          description="判分完成后，这里会列出每个评分要点和对应的原文片段。"
        />
      </Card>
    );
  }

  return (
    <Card title="逐步依据">
      <ul className="space-y-3">
        {rows.map((item, index) => {
          const source = detailSourceLabel(item.source);
          return (
            <li
              key={`${item.item_no}-${item.point}-${index}`}
              className="rounded-card border border-surface-line bg-white px-4 py-3"
            >
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-base font-semibold text-ink">第 {item.item_no} 题</span>
                <Badge tone={item.hit ? "ok" : "muted"}>{item.hit ? "命中" : "未命中"}</Badge>
                <Badge tone={source.tone}>{source.label}</Badge>
                <Badge tone="muted">
                  {item.score} / {item.full_score} 分
                </Badge>
                {item.rule_id ? <Badge tone="muted">规则 {item.rule_id}</Badge> : null}
              </div>
              <p className="mt-2 text-base text-ink">{item.point}</p>
              {item.evidence ? (
                <p className="mt-1 rounded-tile bg-surface px-3 py-2 text-sm text-slate-600">
                  原文片段：{item.evidence}
                </p>
              ) : (
                <p className="mt-1 text-sm text-slate-400">没有找到对应的原文片段，这一要点按未命中处理。</p>
              )}
            </li>
          );
        })}
      </ul>

      {showHistory && history.length ? (
        <details className="mt-4">
          <summary className="cursor-pointer text-sm text-slate-500">
            查看全部留痕（{history.length} 条）
          </summary>
          <ul className="mt-2 space-y-2">
            {history.map((item, index) => {
              const source = detailSourceLabel(item.source);
              return (
                <li
                  key={`history-${item.item_no}-${index}`}
                  className="rounded-tile border border-surface-line bg-white px-3 py-2 text-sm"
                >
                  <span className="text-ink">第 {item.item_no} 题</span>
                  <span className="mx-2 text-slate-500">{source.label}</span>
                  <span className="text-slate-500">{item.point}</span>
                  <span className="ml-2 text-slate-400">
                    {item.hit ? "命中" : "未命中"} · {item.score} 分
                  </span>
                </li>
              );
            })}
          </ul>
        </details>
      ) : null}
    </Card>
  );
}
