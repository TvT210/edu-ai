"use client";

import { FileSearch } from "lucide-react";

import {
  Accordion,
  Badge,
  Card,
  DataTable,
  EmptyState,
  type Column,
} from "@/components/ui";
import type { GradingDetailOut, GradingDetailsOut } from "@/lib/types";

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
          icon={<FileSearch className="h-5 w-5" />}
          title="还没有评分依据"
          description="判分完成后，这里会列出每个评分要点和对应的原文片段。"
        />
      </Card>
    );
  }

  const columns: Column<GradingDetailOut>[] = [
    {
      key: "item_no",
      title: "题号",
      render: (item) => `第 ${item.item_no} 题`,
    },
    {
      key: "point",
      title: "评分要点",
      render: (item) => (
        <div className="min-w-40">
          <p className="text-base text-fg">{item.point}</p>
          <p className="mt-0.5 text-sm text-muted">
            {item.score} / {item.full_score} 分
          </p>
        </div>
      ),
    },
    {
      key: "hit",
      title: "命中",
      render: (item) => (
        <Badge tone={item.hit ? "success" : "neutral"}>{item.hit ? "命中" : "未命中"}</Badge>
      ),
    },
    {
      key: "evidence",
      title: "原文片段",
      render: (item) =>
        item.evidence ? (
          <span className="text-base text-fg">{item.evidence}</span>
        ) : (
          <span className="text-sm text-subtle">
            没有找到对应的原文片段，这一要点按未命中处理。
          </span>
        ),
    },
    {
      key: "source",
      title: "来源",
      render: (item) => {
        const source = detailSourceLabel(item.source);
        return <Badge tone={source.tone}>{source.label}</Badge>;
      },
    },
    {
      key: "rule",
      title: "规则编号",
      render: (item) => (item.rule_id ? `规则 ${item.rule_id}` : "—"),
    },
  ];

  return (
    <Card
      title="逐步依据"
      description="每一条得分都能追溯到评分要点、原文片段与规则编号"
      extra={<Badge>{rows.length} 条要点</Badge>}
    >
      <DataTable columns={columns} rows={rows} caption="评分要点明细" />

      {showHistory && history.length ? (
        <div className="mt-4">
          <Accordion
            title={`查看全部留痕（${history.length} 条）`}
            extra={<Badge size="sm">{history.length}</Badge>}
          >
            <DataTable columns={columns} rows={history} dense empty="没有留痕记录" />
          </Accordion>
        </div>
      ) : null}
    </Card>
  );
}
