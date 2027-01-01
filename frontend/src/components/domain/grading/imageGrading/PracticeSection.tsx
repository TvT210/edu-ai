"use client";

import { MathText } from "@/components/domain/math/MathText";
import { Card } from "@/components/ui";
import type { ImageGradingPracticeOut } from "@/lib/types";

/**
 * 举一反三：同类变式题。
 *
 * 没有变式题时整块不渲染——宁可少一块，也不要留一个空标题。
 */
export function PracticeSection({ practice }: { practice: ImageGradingPracticeOut[] }) {
  if (!practice.length) return null;
  return (
    <Card title="举一反三" description="同类的变式题，做完才算真的会">
      <ul className="grid gap-3">
        {practice.map((item, index) => (
          <li key={index} className="rounded-md border border-line bg-surface-2 px-4 py-3">
            <p className="text-base font-medium text-fg">
              <MathText text={item.title} />
            </p>
            {item.hint ? (
              <p className="mt-1 text-base text-muted">
                <MathText text={item.hint} />
              </p>
            ) : null}
          </li>
        ))}
      </ul>
    </Card>
  );
}
