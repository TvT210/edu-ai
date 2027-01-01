"use client";

import { Badge, Accordion } from "@/components/ui";
import type { TutorCorrectionOut } from "@/lib/types";

import { errorTypeMeta, severityMeta } from "./turnMeta";

/**
 * 纠错列表：每条纠错可以展开看细节。
 *
 * 摘要行给"严重程度 + 错误类型 + 中文说明"，展开后给出「原来写的 → 改成什么」，
 * 方便学生一眼看出自己错在哪。
 */
export function CorrectionList({ corrections }: { corrections: TutorCorrectionOut[] }) {
  if (!corrections.length) {
    return <p className="text-base text-muted">这一轮没有需要纠正的地方，保持住！</p>;
  }

  return (
    <ul className="space-y-2">
      {corrections.map((correction, index) => {
        const severity = severityMeta(correction.severity);
        return (
          <li key={`${correction.original}-${index}`}>
            <Accordion
              title={
                <span className="flex flex-wrap items-center gap-2">
                  <Badge tone={severity.tone} size="sm">
                    {severity.label}
                  </Badge>
                  <span className="text-base text-fg">{errorTypeMeta(correction.error_type)}</span>
                  {correction.note ? (
                    <span className="text-base text-muted">{correction.note}</span>
                  ) : null}
                </span>
              }
            >
              <div className="space-y-1.5 text-base">
                <p>
                  <span className="text-muted">你写的：</span>
                  <span className="text-fg line-through">{correction.original}</span>
                </p>
                <p>
                  <span className="text-muted">改成：</span>
                  <span className="font-medium text-success">{correction.corrected}</span>
                </p>
              </div>
            </Accordion>
          </li>
        );
      })}
    </ul>
  );
}
