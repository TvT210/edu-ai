"use client";

import { CircleAlert } from "lucide-react";

import { EmptyState, Meter, Progress } from "@/components/ui";

/** 错因维度：真实接口还会多给一个 percent，演示数据没有。 */
export type ErrorDimension = {
  dimension: string;
  count: number;
  percent?: number;
};

type Tone = "primary" | "accent" | "success" | "warning" | "danger" | "info";

/** 多维度分段用固定语义色轮换，避免同一张图里出现写死颜色。 */
const SEGMENT_TONES: Tone[] = ["danger", "warning", "info", "primary", "accent", "success"];

/**
 * 错因分布。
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
        icon={<CircleAlert className="h-5 w-5" />}
        title="这个班还没有错题记录"
        description="等作业批改完成、错因归类之后，这里会显示错因分布。"
      />
    );
  }

  const max = Math.max(...dimensions.map((item) => item.count));
  const segments = dimensions.map((item, index) => ({
    label: item.dimension,
    value: item.count,
    tone: SEGMENT_TONES[index % SEGMENT_TONES.length],
  }));
  const rows = dimensions.map((item, index) => ({
    item,
    tone: SEGMENT_TONES[index % SEGMENT_TONES.length],
    percent: item.percent ?? (total > 0 ? Math.round((item.count / total) * 100) : 0),
  }));

  return (
    <div>
      <Meter segments={segments} />

      <ul className="mt-5 space-y-3">
        {rows.map(({ item, tone, percent }) => (
          <li key={item.dimension}>
            <p className="text-base text-fg">
              {`${item.dimension} · ${item.count} 次 · ${percent}%`}
            </p>
            <Progress
              className="mt-1.5"
              value={max > 0 ? (item.count / max) * 100 : 0}
              tone={tone}
              showPercent={false}
              active={false}
              size="sm"
            />
          </li>
        ))}
      </ul>
    </div>
  );
}
