"use client";

import { Loader2 } from "lucide-react";

import { Badge, Card, Progress, Skeleton } from "@/components/ui";

import { stageOf } from "./imageGradingMeta";

/**
 * 等待态：图片批改要等云端多模态模型，可能要几十秒。
 *
 * 所以要把"正在做什么"讲清楚（识别题目 → 判分 → 生成讲解），
 * 而不是给一个不知道在不在转的圈。
 */
export function ImageGradingWaitingCard({ stage }: { stage: number }) {
  const current = stageOf(stage);

  return (
    <Card title="正在识别并批改" extra={<Badge tone="warning">批改中</Badge>}>
      <div className="flex items-center gap-3">
        <Loader2 aria-hidden className="h-5 w-5 shrink-0 animate-spin text-primary" />
        <div className="min-w-0">
          <p className="text-base font-medium text-fg">{current.title}</p>
          <p className="text-sm text-muted">{current.description}</p>
        </div>
      </div>

      <Progress value={current.progress} label="处理进度" className="mt-4" />

      <div className="mt-4 space-y-3" aria-hidden>
        <Skeleton className="h-5 w-1/3" />
        <Skeleton className="h-3 w-3/4" />
        <Skeleton className="h-3 w-2/3" />
      </div>
    </Card>
  );
}
