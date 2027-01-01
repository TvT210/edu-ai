"use client";

import { MathText } from "@/components/domain/math/MathText";
import { Card } from "@/components/ui";

/** 整体评语：一次批改的总结，语气像老师讲评，不是数据罗列。 */
export function SummarySection({ summary }: { summary: string }) {
  if (!summary) return null;
  return (
    <Card title="整体评语" description="这次作业的整体表现">
      <p className="text-base text-fg">
        <MathText text={summary} />
      </p>
    </Card>
  );
}
