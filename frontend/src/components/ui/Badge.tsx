type Tone = "brand" | "ok" | "warn" | "err" | "muted";

const TONE_CLASS: Record<Tone, string> = {
  brand: "bg-brand-soft text-brand border-brand/20",
  ok: "bg-emerald-50 text-emerald-700 border-emerald-200",
  warn: "bg-amber-50 text-amber-700 border-amber-200",
  err: "bg-rose-50 text-rose-700 border-rose-200",
  muted: "bg-slate-100 text-slate-600 border-slate-200",
};

/** 共享标签（由 A 冻结，既有导出只增不改）。 */
export function Badge({
  children,
  tone = "muted",
}: {
  children: React.ReactNode;
  tone?: Tone;
}) {
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-sm ${TONE_CLASS[tone]}`}
    >
      {children}
    </span>
  );
}

/** AI 生成内容角标：所有模型产出的文本都要带（配合"待复核"状态）。 */
export function AiBadge({ pendingReview = true }: { pendingReview?: boolean }) {
  return (
    <Badge tone="warn">
      AI 生成{pendingReview ? " · 待复核" : ""}
    </Badge>
  );
}
