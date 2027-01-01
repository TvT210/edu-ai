"use client";

import katex from "katex";
import { Fragment, useMemo } from "react";

/**
 * 理科题目的公式渲染（KaTeX）。
 *
 * 口径见 `docs/api-contract.md` §4「理科题目的 LaTeX 约定」：行内 `$...$`、
 * 独立成行 `$$...$$`。
 *
 * 三条硬规则：
 * 1. **只有 KaTeX 生成的 HTML 才走 `dangerouslySetInnerHTML`**——纯文本片段一律
 *    当作 React 文本子节点输出（React 自带转义），用户输入不会被当成 HTML 注入；
 * 2. **公式渲染失败要优雅降级**——显示公式原文并给出 `title` 提示，不白屏；
 * 3. **颜色只走语义令牌**（`text-fg` / `text-warning`），不写死颜色。
 *
 * 用法：
 * ```tsx
 * import { MathText } from "@/components/domain/math/MathText";
 *
 * <MathText text="已知 $x^{2}$，求 $\frac{1}{2}$ 的值" />
 * ```
 */

/** KaTeX 排版需要的样式表（字体与布局）；Next.js 允许在任意组件里引入全局样式。 */
import "katex/dist/katex.min.css";

export type MathTextProps = {
  /** 原始文本，`$...$` / `$$...$$` 会被识别成公式 */
  text: string;
  /** 附加类名（排版微调） */
  className?: string;
  /** 强制行内渲染：`$$...$$` 也不再独占一行 */
  inline?: boolean;
};

type Segment =
  | { kind: "text"; value: string }
  | { kind: "math"; value: string; display: boolean };

/** `$$...$$`（可跨行）与 `$...$`（不跨行） */
const MATH_SPLIT_RE = /\$\$([\s\S]+?)\$\$|\$([^$\n]+?)\$/g;

function splitSegments(text: string): Segment[] {
  const segments: Segment[] = [];
  let cursor = 0;

  for (const match of text.matchAll(MATH_SPLIT_RE)) {
    const start = match.index ?? 0;
    if (start > cursor) {
      segments.push({ kind: "text", value: text.slice(cursor, start) });
    }
    const display = match[1] !== undefined;
    segments.push({ kind: "math", value: display ? match[1] : match[2], display });
    cursor = start + match[0].length;
  }

  if (cursor < text.length) {
    segments.push({ kind: "text", value: text.slice(cursor) });
  }
  return segments;
}

type RenderResult = { html: string; error: string | null };

function renderFormula(tex: string, displayMode: boolean): RenderResult {
  try {
    const html = katex.renderToString(tex, {
      displayMode,
      throwOnError: false,
      output: "htmlAndMathml",
      strict: false,
    });
    // throwOnError=false 时 KaTeX 会把错误渲染成 <span class="katex-error">，一样是炸的
    if (html.includes("katex-error")) {
      return { html: "", error: "公式无法解析" };
    }
    return { html, error: null };
  } catch (error) {
    return { html: "", error: error instanceof Error ? error.message : "公式渲染失败" };
  }
}

export function MathText({ text, className, inline = false }: MathTextProps) {
  const segments = useMemo(() => splitSegments(text ?? ""), [text]);

  return (
    <span className={className ? `text-fg ${className}` : "text-fg"}>
      {segments.map((segment, index) => {
        if (segment.kind === "text") {
          // 纯文本：交给 React 转义输出，不拼 HTML
          return <Fragment key={index}>{segment.value}</Fragment>;
        }

        const display = segment.display && !inline;
        const { html, error } = renderFormula(segment.value, display);

        if (error !== null) {
          // 降级：显示公式原文 + title 提示，不白屏
          return (
            <span key={index} className="text-warning" title={`公式渲染失败，已显示原文：${error}`}>
              {segment.value}
            </span>
          );
        }

        return (
          <span
            key={index}
            className={display ? "my-[0.5em] block" : undefined}
            dangerouslySetInnerHTML={{ __html: html }}
          />
        );
      })}
    </span>
  );
}
