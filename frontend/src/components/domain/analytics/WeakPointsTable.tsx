"use client";

import { DataTable, Progress } from "@/components/ui";

import { masteryTone, toPercent } from "./masteryMeta";

/**
 * 薄弱知识点。
 *
 * 后端给的字段名有两种（演示数据用 samples，真实接口用 student_count），
 * 这里都读一遍，保证两种口径下表格都有内容。
 */
export type WeakPoint = {
  knowledge_point: string;
  mastery: number;
  samples?: number;
  student_count?: number;
};

export function WeakPointsTable({ weakPoints }: { weakPoints: WeakPoint[] }) {
  return (
    <DataTable<WeakPoint>
      columns={[
        { key: "knowledge_point", title: "知识点" },
        {
          key: "mastery",
          title: "班级平均掌握度",
          render: (row) => {
            const percent = toPercent(row.mastery) ?? 0;
            return (
              <div className="flex items-center gap-3">
                <Progress
                  value={percent}
                  tone={masteryTone(percent)}
                  showPercent={false}
                  className="w-28"
                />
                <span className="tabular-nums text-sm text-ink">{percent}%</span>
              </div>
            );
          },
        },
        {
          key: "samples",
          title: "有效作答",
          align: "right",
          render: (row) => `${row.samples ?? row.student_count ?? 0} 条`,
        },
      ]}
      rows={weakPoints}
      empty="这个班还没有足够的学习记录"
    />
  );
}
