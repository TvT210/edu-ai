"use client";

import { Card } from "@/components/ui";

/** 下一步怎么练：可执行的动作清单，一条一件事。 */
export function SuggestionsSection({ suggestions }: { suggestions: string[] }) {
  if (!suggestions.length) return null;
  return (
    <Card title="下一步怎么练" description="照着这几条练，比盲目刷题管用">
      <ol className="grid gap-3">
        {suggestions.map((item, index) => (
          <li
            key={index}
            className="flex items-start gap-3 rounded-md border border-line bg-surface-2 px-4 py-3"
          >
            <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-pill bg-primary-soft text-sm font-semibold text-primary">
              {index + 1}
            </span>
            <p className="text-base text-fg">{item}</p>
          </li>
        ))}
      </ol>
    </Card>
  );
}
