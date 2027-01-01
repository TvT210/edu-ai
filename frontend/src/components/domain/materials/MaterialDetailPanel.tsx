"use client";

import { AlertTriangle, FileText, Lightbulb, Sparkles } from "lucide-react";

import {
  AiBadge,
  Badge,
  Button,
  Card,
  CardSkeleton,
  EmptyState,
  ErrorState,
} from "@/components/ui";
import type { MaterialBlockOut } from "@/lib/types";

import type { MaterialAnalysis, MaterialDetail } from "./types";

/** 检索命中位置（用于在文本块里高亮对应的字）。 */
export type FocusRange = { start: number; end: number };

/**
 * 资料详情面板：文本块（带页码与字符区间）+ AI 整理结果。
 *
 * 从检索结果跳进来时，命中位置所在的块会被标出来，并高亮命中的字，
 * 这样学生能一眼看到原文出处。
 */
export function MaterialDetailPanel({
  detail,
  loading,
  error,
  focusRange,
  analysis,
  analyzing,
  analysisError,
  onRetry,
  onAnalyze,
}: {
  detail: MaterialDetail | null;
  loading: boolean;
  error: string;
  focusRange: FocusRange | null;
  analysis: MaterialAnalysis | null;
  analyzing: boolean;
  analysisError: string;
  onRetry: () => void;
  onAnalyze: () => void;
}) {
  const visibilityLabel = VISIBILITY_LABEL[detail?.visibility ?? ""] ?? detail?.visibility ?? "";

  return (
    <Card
      title={detail ? detail.title : "资料内容"}
      description={detail ? `${detail.filename} · ${formatSize(detail.size)}` : "原文文本块与 AI 整理结果"}
      extra={
        detail ? (
          <Button
            size="sm"
            icon={<Sparkles className="h-4 w-4" />}
            onClick={onAnalyze}
            loading={analyzing}
          >
            AI 整理
          </Button>
        ) : null
      }
    >
      {loading ? (
        <div className="grid gap-3">
          <CardSkeleton lines={3} />
          <CardSkeleton lines={4} />
        </div>
      ) : error ? (
        <ErrorState
          title="资料没打开"
          message={error}
          action={
            <Button size="sm" variant="soft" onClick={onRetry}>
              重试
            </Button>
          }
        />
      ) : detail ? (
        <div className="grid gap-5">
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone="primary">{detail.subject}</Badge>
            <Badge tone="info">{visibilityLabel}</Badge>
            <Badge>{detail.filename}</Badge>
          </div>

          <section>
            <h3 className="mb-2 text-title font-semibold text-fg">文本块</h3>
            {detail.blocks.length ? (
              <ul className="grid gap-3">
                {detail.blocks.map((block) => {
                  const focused = isFocused(block, focusRange);
                  return (
                    <li
                      key={`${block.idx}-${block.char_start}`}
                      className={`rounded-md border px-4 py-3 transition-colors ${
                        focused
                          ? "border-accent/50 bg-accent-soft"
                          : "border-line bg-surface-2"
                      }`}
                    >
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge size="sm">第 {block.idx + 1} 段</Badge>
                        {block.page > 0 ? <Badge size="sm">第 {block.page} 页</Badge> : null}
                        <Badge size="sm">
                          字符 {block.char_start}-{block.char_end}
                        </Badge>
                        {focused ? (
                          <Badge size="sm" tone="accent">
                            检索命中位置
                          </Badge>
                        ) : null}
                      </div>
                      <p className="mt-2 whitespace-pre-wrap text-base leading-relaxed text-fg">
                        <BlockText block={block} focusRange={focusRange} />
                      </p>
                    </li>
                  );
                })}
              </ul>
            ) : (
              <EmptyState
                icon={<FileText className="h-5 w-5" />}
                title="这份资料还没有文本块"
                description="解析完成后就能在这里看到可定位的原文片段。"
              />
            )}
          </section>

          <section>
            <h3 className="mb-2 text-title font-semibold text-fg">AI 整理</h3>
            {analysisError ? (
              <ErrorState
                title="AI 整理没成功"
                message={analysisError}
                action={
                  <Button size="sm" variant="soft" onClick={onAnalyze}>
                    重试
                  </Button>
                }
              />
            ) : analyzing ? (
              <CardSkeleton lines={3} />
            ) : analysis ? (
              <AnalysisView analysis={analysis} />
            ) : (
              <div className="flex items-start gap-2 rounded-md border border-dashed border-line bg-surface-2 px-4 py-3">
                <Sparkles aria-hidden className="mt-0.5 h-4 w-4 shrink-0 text-primary" />
                <p className="text-base text-muted">
                  点右上角「AI 整理」，让 AI 把这份资料的知识点和疑难点理一遍。
                </p>
              </div>
            )}
          </section>
        </div>
      ) : null}
    </Card>
  );
}

/** 命中块判定：字符区间有交集即算命中。 */
function isFocused(block: MaterialBlockOut, focus: FocusRange | null): boolean {
  if (!focus) return false;
  return block.char_start <= focus.start && focus.start < block.char_end;
}

function BlockText({
  block,
  focusRange,
}: {
  block: MaterialBlockOut;
  focusRange: FocusRange | null;
}) {
  if (!isFocused(block, focusRange) || !focusRange) return <>{block.text}</>;
  const start = Math.max(0, Math.min(block.text.length, focusRange.start - block.char_start));
  const end = Math.max(start, Math.min(block.text.length, focusRange.end - block.char_start));
  if (end <= start) return <>{block.text}</>;
  return (
    <>
      {block.text.slice(0, start)}
      <mark className="rounded-sm bg-accent-soft px-0.5 text-fg">
        {block.text.slice(start, end)}
      </mark>
      {block.text.slice(end)}
    </>
  );
}

function AnalysisView({ analysis }: { analysis: MaterialAnalysis }) {
  const { result } = analysis;
  return (
    <div className="grid gap-4">
      <div className="rounded-md border border-line bg-surface-2 px-4 py-3">
        <div className="mb-1 flex flex-wrap items-center gap-2">
          <AiBadge />
          <span className="text-sm text-muted">摘要</span>
        </div>
        <p className="text-base leading-relaxed text-fg">
          {result.summary || "这次没整理出摘要。"}
        </p>
      </div>

      {result.knowledge_points.length ? (
        <div>
          <p className="mb-2 text-sm text-muted">知识点</p>
          <ul className="grid gap-3">
            {result.knowledge_points.map((point, index) => (
              <li
                key={`${point.name}-${index}`}
                className="rounded-md border border-line bg-surface px-4 py-3"
              >
                <div className="flex flex-wrap items-center gap-2">
                  <AiBadge />
                  <span className="text-base font-semibold text-fg">{point.name}</span>
                  {point.difficulty ? <Badge>{point.difficulty}</Badge> : null}
                </div>
                {point.summary ? (
                  <p className="mt-2 text-base text-fg">{point.summary}</p>
                ) : null}
                {point.evidence.length ? (
                  <ul className="mt-2 grid gap-1.5">
                    {point.evidence.map((quote, quoteIndex) => (
                      <li
                        key={`${quote}-${quoteIndex}`}
                        className="rounded-sm border-l-2 border-primary/40 bg-surface-2 px-3 py-2 text-sm text-muted"
                      >
                        原文：{quote}
                      </li>
                    ))}
                  </ul>
                ) : null}
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      {result.difficult_points.length ? (
        <div>
          <p className="mb-2 text-sm text-muted">疑难点</p>
          <ul className="grid gap-2">
            {result.difficult_points.map((point, index) => (
              <li
                key={`${point.point}-${index}`}
                className="rounded-md border border-line bg-surface px-4 py-3"
              >
                <div className="flex flex-wrap items-center gap-2">
                  <AiBadge />
                  <span className="text-base font-semibold text-fg">{point.point}</span>
                </div>
                {point.reason ? (
                  <p className="mt-1 text-sm text-muted">{point.reason}</p>
                ) : null}
                {point.evidence.map((quote, quoteIndex) => (
                  <p
                    key={`${quote}-${quoteIndex}`}
                    className="mt-1 rounded-sm bg-surface-2 px-3 py-2 text-sm text-muted"
                  >
                    原文：{quote}
                  </p>
                ))}
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      {result.suggestions.length ? (
        <div>
          <p className="mb-2 text-sm text-muted">学习建议</p>
          <ul className="grid gap-1.5">
            {result.suggestions.map((suggestion, index) => (
              <li key={`${suggestion}-${index}`} className="flex items-start gap-2 text-base text-fg">
                <Lightbulb aria-hidden className="mt-1 h-4 w-4 shrink-0 text-primary" />
                {suggestion}
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      {result.dropped_points.length ? (
        <p className="flex items-start gap-2 rounded-md border border-warning/25 bg-warning-soft px-4 py-3 text-sm text-fg">
          <AlertTriangle aria-hidden className="mt-0.5 h-4 w-4 shrink-0" />
          有 {result.dropped_points.length} 条结论在原文里找不到依据，已经剔除了。
        </p>
      ) : null}
    </div>
  );
}

const VISIBILITY_LABEL: Record<string, string> = {
  private: "私有",
  class: "班级可见",
  subject: "学科可见",
};

function formatSize(size: number): string {
  if (!size) return "0 B";
  if (size < 1024) return `${size} B`;
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`;
  return `${(size / 1024 / 1024).toFixed(1)} MB`;
}
