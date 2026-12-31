"use client";

import { EmptyState } from "@/components/ui";

/** 错因维度：真实接口还会多给一个 percent，演示数据没有。 */
export type ErrorDimension = {
  dimension: string;
  count: number;
  percent?: number;
};

/**
 * 错因分布条形图。
 *
 * 只展示"哪类原因错得多"，不展开到某个学生的具体分数——
 * 班级层面看到的是分布，不是名单。
 */
export function ErrorDistribution({
  dimensions,
  total,
}: {
  dimensions: ErrorDimension[];
  total: number;
}) {
  if (!dimensions.length) {
    return (
      <EmptyState
        icon="🔍"
        title="这个班还没有错题记录"
        description="等作业批改完成、错因归类之后，这里会显示错因分布。"
      />
    );
  }

  const max = Math.max(...dimensions.map((item) => item.count));

  return (
    <ul className="space-y-3">
      {dimensions.map((item) => {
        const percent =
          item.percent ?? (total > 0 ? Math.round((item.count / total) * 100) : 0);
        return (
          <li key={item.dimension}>
            <div className="flex items-center justify-between text-sm">
              <span className="text-ink">{item.dimension}</span>
              <span className="tabular-nums text-slate-500">
                {item.count} 次 · {percent}%
              </span>
            </div>
            <div className="mt-1 h-3 w-full overflow-hidden rounded-pill bg-slate-100">
              <div
                className="h-full rounded-pill bg-tone-orange transition-[width] duration-700 ease-out"
                style={{ width: `${max > 0 ? (item.count / max) * 100 : 0}%` }}
              />
            </div>
          </li>
        );
      })}
    </ul>
  );
}
