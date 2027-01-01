"use client";

import { School, ShieldCheck } from "lucide-react";

import { Badge, Card, EmptyState, Meter, Progress, StatCard } from "@/components/ui";

import { normalizeClassMatrix, toPercent } from "./knowledgeMeta";
import type { ClassMatrixOut } from "./types";

type Tone = "primary" | "accent" | "success" | "warning" | "danger" | "info";

/** 错因分段用固定语义色轮换，避免同一张图里出现写死颜色。 */
const SEGMENT_TONES: Tone[] = ["danger", "warning", "info", "primary", "accent", "success"];

/**
 * 班级知识矩阵（教师视角）。
 *
 * 隐私红线：只给**班级整体**——覆盖率、平均掌握度、薄弱知识点 Top-N、错因分布；
 * **不做班级排名**，也不出现学生个人分数列表。
 */
export function ClassMatrixPanel({
  data,
  interventionHint,
}: {
  data: ClassMatrixOut;
  interventionHint?: string;
}) {
  const view = normalizeClassMatrix(data);
  const segments = view.errorDimensions.map((item, index) => ({
    label: item.dimension,
    value: item.count,
    tone: SEGMENT_TONES[index % SEGMENT_TONES.length],
  }));

  return (
    <div className="space-y-5">
      <Card
        title={`班级覆盖概览 · ${data.subject ?? "本学科"}`}
        description="只看班级整体，不按学生排名"
        extra={<Badge tone="primary">教师视角</Badge>}
      >
        <div className="flex flex-wrap items-center gap-6">
          <div className="grid min-w-[16rem] flex-1 grid-cols-2 gap-3">
            <StatCard
              label="知识点覆盖率"
              value={Math.round(view.coverage * 100)}
              unit="%"
              tone="info"
              icon={<School className="h-4 w-4" />}
            />
            <StatCard
              label="班级平均掌握度"
              value={toPercent(view.averageMastery) ?? 0}
              unit="%"
              tone="primary"
            />
          </div>
          <p className="min-w-[12rem] text-base text-muted">
            参与统计 {view.studentCount} 名学生，覆盖率按知识点覆盖情况统计，
            不展开到学生个人。
          </p>
        </div>
      </Card>

      <Card
        title="薄弱知识点 Top-N"
        description="按班级平均掌握度从低到高，只到知识点粒度"
        extra={<Badge tone="warning">优先安排讲评</Badge>}
      >
        {view.weakPoints.length ? (
          <ul className="space-y-3">
            {view.weakPoints.map((point, index) => (
              <li
                key={`${point.name}-${index}`}
                className="rounded-md border border-line bg-surface-2 p-4"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="text-base font-medium text-fg">{point.name}</p>
                  <span className="text-base tabular-nums text-fg">
                    {toPercent(point.mastery) ?? 0}%
                  </span>
                </div>
                <Progress
                  className="mt-2"
                  value={toPercent(point.mastery) ?? 0}
                  tone="warning"
                  showPercent={false}
                  active={false}
                  size="sm"
                />
                <p className="mt-1.5 text-sm text-muted">
                  {point.dimension ? `${point.dimension} · ` : ""}
                  {point.studentCount
                    ? `${point.studentCount} 名学生有有效作答`
                    : `${point.samples} 条有效作答`}
                </p>
              </li>
            ))}
          </ul>
        ) : (
          <EmptyState
            title="暂时没有薄弱知识点"
            description="班级的知识点掌握度都还在入门以上，先保持现在的节奏。"
          />
        )}
      </Card>

      <Card title="错因分布" description="按错因维度统计，不展开到学生个人">
        {segments.length ? (
          <Meter segments={segments} />
        ) : (
          <EmptyState
            title="这个班还没有错题记录"
            description="等作业批改完成、错因归类之后，这里会显示错因分布。"
          />
        )}
      </Card>

      <Card title="干预建议入口" description="建议经教师确认后下发并留痕">
        <div className="flex items-start gap-3">
          <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-md bg-primary-soft text-primary">
            <ShieldCheck aria-hidden className="h-5 w-5" />
          </span>
          <div className="min-w-0">
            <p className="text-base font-semibold text-fg">把上面的薄弱点变成讲评安排</p>
            <p className="mt-1 text-base text-muted">
              {interventionHint ??
                "到「班级看板」里针对薄弱知识点新建干预建议，确认后下发并留痕；本页面不展示学生个人分数，也不做排名。"}
            </p>
          </div>
        </div>
      </Card>
    </div>
  );
}
