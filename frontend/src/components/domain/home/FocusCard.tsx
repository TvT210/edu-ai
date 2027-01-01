import Link from "next/link";

import { ArrowRight, NotebookPen } from "lucide-react";

/** 重点卡：用主色实底卡片把"当前最该做的一件事"单独拎出来。 */
export function FocusCard({ pendingRedo }: { pendingRedo: number }) {
  return (
    <section className="enter flex flex-col rounded-lg bg-primary p-5 text-primary-fg shadow-float">
      <span className="inline-flex w-fit items-center gap-1.5 rounded-pill bg-primary-fg/15 px-2.5 py-1 text-xs font-medium">
        <NotebookPen aria-hidden className="h-3.5 w-3.5" />
        当前重点
      </span>
      <h2 className="mt-4 text-title font-semibold">先把 {pendingRedo} 道错题拿下</h2>
      <p className="mt-2 flex-1 text-base text-primary-fg/90">
        错题重做对了才算真的会；今天清掉这批，掌握度会明显往上走。
      </p>
      <Link
        href="/error-book"
        className="tap mt-5 inline-flex h-11 w-fit items-center justify-center gap-2 rounded-pill border border-line bg-surface px-5 text-base font-medium text-fg shadow-soft transition-colors hover:border-line-strong hover:bg-surface-2"
      >
        去错题本
        <ArrowRight aria-hidden className="h-4 w-4" />
      </Link>
    </section>
  );
}
