"use client";

import { Badge } from "@/components/ui";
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
    return <p className="text-sm text-slate-500">这一轮没有需要纠正的地方，保持住！</p>;
  }

  return (
    <ul className="space-y-2">
      {corrections.map((correction, index) => {
        const severity = severityMeta(correction.severity);
        return (
          <li
            key={`${correction.original}-${index}`}
            className="rounded-tile border border-surface-line bg-white px-3 py-2"
          >
            <details>
              <summary className="cursor-pointer list-none">
                <span className="flex flex-wrap items-center gap-2">
                  <Badge tone={severity.tone}>{severity.label}</Badge>
                  <span className="text-sm text-slate-500">{errorTypeMeta(correction.error_type)}</span>
                  {correction.note ? (
                    <span className="text-sm text-ink">{correction.note}</span>
                  ) : null}
                </span>
              </summary>
              <div className="mt-2 space-y-1 text-sm">
                <p className="text-slate-500">
                  你写的：<span className="text-ink line-through">{correction.original}</span>
                </p>
                <p className="text-slate-500">
                  改成：<span className="font-medium text-ink">{correction.corrected}</span>
                </p>
              </div>
            </details>
          </li>
        );
      })}
    </ul>
  );
}
