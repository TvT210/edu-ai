/**
 * 学情域的展示口径与纯函数。
 *
 * 单独抽出来是为了两件事：
 * 1. 页面组件只管渲染，判定逻辑集中一处，避免同一个口径在三个区块里各写一遍；
 * 2. 这些是纯函数，可以直接被 vitest 覆盖（不依赖 DOM）。
 */

import type { MasteryItemOut } from "@/lib/types";

/** 样本不足错误码：所有知识点的有效作答都不足 5 条时后端返回（契约 §6）。 */
export const SAMPLE_INSUFFICIENT_CODE = 60001;

/** 每个知识点至少要有的有效作答条数，与后端 MIN_SAMPLE 一致。 */
export const MIN_SAMPLE = 5;

/**
 * 是否是"样本不足"（60001）。
 *
 * 注意：后端把业务错误码放在响应体的 `code` 里，但 HTTP 状态是 400；
 * 而共享的 api 层在响应非 2xx 时会先抛错，只把 HTTP 状态码带出来，
 * 业务码取不到。学情域这两个接口唯一的业务错误就是 60001（样本不足），
 * 所以这里把 HTTP 400 也一并认成"样本不足"，页面才能给出专门说明而不是通用报错。
 * （api 层若改成先读响应体再判断，这里只要删掉 400 的判断即可。）
 */
export function isSampleInsufficient(err: unknown): boolean {
  if (typeof err !== "object" || err === null) return false;
  const code = (err as { code?: unknown }).code;
  return code === SAMPLE_INSUFFICIENT_CODE || code === 400;
}

/**
 * 掌握度折算成百分数。
 *
 * 后端掌握度是百分数（0~100），而 mock 种子数据给的是比例（0~1），
 * 两种口径都在契约里出现过，所以统一在这里折算，页面里只出现一种写法。
 */
export function toPercent(value: number | null | undefined): number | null {
  if (value === null || value === undefined) return null;
  if (!Number.isFinite(value)) return null;
  if (value > 0 && value <= 1) return Math.round(value * 100);
  return Math.round(value);
}

/** 趋势箭头：上升 / 下降 / 持平。 */
export function trendMark(trend: MasteryItemOut["trend"]): string {
  if (trend === "up") return "↑";
  if (trend === "down") return "↓";
  return "→";
}

/** 趋势的中文说明，给学生看的是"最近怎么样"，不是评价。 */
export function trendText(trend: MasteryItemOut["trend"]): string {
  if (trend === "up") return "最近在进步";
  if (trend === "down") return "最近有点下滑";
  return "基本持平";
}

/** 趋势对应的语义色调（配合 Badge 使用）。 */
export function trendTone(trend: MasteryItemOut["trend"]): "success" | "danger" | "neutral" {
  if (trend === "up") return "success";
  if (trend === "down") return "danger";
  return "neutral";
}

/** 掌握度分档用的进度条颜色（只做中性分档，不做优劣标签）。 */
export function masteryTone(percent: number): "success" | "primary" | "warning" {
  if (percent >= 80) return "success";
  if (percent >= 60) return "primary";
  return "warning";
}

/** 掌握度分档的中文说明。 */
export function masteryLevelText(percent: number): string {
  if (percent >= 80) return "掌握得不错";
  if (percent >= 60) return "再多练几题就稳了";
  return "建议重点复习";
}

/** 从任意异常里取可读文案。 */
export function errorMessage(err: unknown, fallback: string): string {
  if (err instanceof Error && err.message) return err.message;
  if (typeof err === "object" && err !== null) {
    const message = (err as { message?: unknown }).message;
    if (typeof message === "string" && message) return message;
  }
  return fallback;
}

/** 样本不足时告诉学生还差多少条。 */
export function remainingSamples(sampleSize: number): number {
  return Math.max(0, MIN_SAMPLE - sampleSize);
}

/**
 * 样本不足的说明文案（真实接口的 400 拿不到后端原文，这里给固定说法）。
 */
export function sampleInsufficientText(subject: string): string {
  return `${subject} 的有效作答还不够（每个知识点至少要 5 条），所以先不给掌握度数字。多做几道题、提交一次作业，这里就会自动算出来。`;
}
