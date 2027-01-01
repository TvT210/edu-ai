/**
 * 图片批改域的数据访问与形状归一。
 *
 * 与批改域其他模块同一个思路：页面只认归一后的形状，
 * mock 与真实后端共用一套组件（见 docs/api-contract.md §3.1）。
 */

import { api } from "@/lib/api";
import type {
  ImageGradingPracticeOut,
  ImageGradingQuestionOut,
  ImageGradingResultOut,
  ImageGradingStatus,
  ImageGradingSummaryOut,
  ImageGradingTaskOut,
} from "@/lib/types";

const BASE = "/api/v1";

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function asText(value: unknown, fallback = ""): string {
  return typeof value === "string" ? value : fallback;
}

function asNumber(value: unknown, fallback = 0): number {
  return typeof value === "number" && Number.isFinite(value) ? value : fallback;
}

function asBool(value: unknown): boolean {
  return Boolean(value);
}

function toArray(value: unknown): unknown[] {
  return Array.isArray(value) ? value : [];
}

/** 任务状态归一：后端用词不统一，页面只认四种。 */
function normalizeStatus(raw: unknown): ImageGradingStatus {
  const text = asText(raw).toLowerCase();
  if (text === "done" || text === "success" || text === "completed" || text === "finished") {
    return "done";
  }
  if (text === "failed" || text === "error" || text === "cancelled") return "failed";
  if (text === "processing" || text === "running" || text === "grading" || text === "in_progress") {
    return "processing";
  }
  return "queued";
}

/**
 * 得分率归一成分百分数。
 *
 * 后端可能给 0~1 的比例，也可能给 0~100 的百分数，
 * 两种都要能画环，所以这里统一成 0~100。
 */
function normalizeRate(raw: unknown, total: number, full: number): number {
  const value = asNumber(raw, Number.NaN);
  if (Number.isFinite(value) && value >= 0) {
    if (value > 0 && value <= 1) return Math.round(value * 100);
    return Math.min(100, Math.round(value));
  }
  return full > 0 ? Math.round((total / full) * 100) : 0;
}

function normalizeQuestion(raw: unknown): ImageGradingQuestionOut | null {
  if (!isRecord(raw)) return null;
  return {
    item_no: asNumber(raw.item_no),
    stem: asText(raw.stem),
    knowledge_point: asText(raw.knowledge_point),
    answer: asText(raw.answer),
    student_answer: asText(raw.student_answer),
    score: asNumber(raw.score),
    full_score: asNumber(raw.full_score),
    correct: asBool(raw.correct),
    analysis: asText(raw.analysis),
    error_type: asText(raw.error_type),
  };
}

function normalizePractice(raw: unknown): ImageGradingPracticeOut | null {
  if (!isRecord(raw)) return null;
  const title = asText(raw.title) || asText(raw.question) || asText(raw.stem);
  if (!title) return null;
  return { title, hint: asText(raw.hint) || asText(raw.tip) };
}

function normalizeResult(raw: Record<string, unknown>): ImageGradingResultOut {
  const total = asNumber(raw.total_score);
  const full = asNumber(raw.full_score);
  return {
    total_score: total,
    full_score: full,
    score_rate: normalizeRate(raw.score_rate, total, full),
    questions: toArray(raw.questions)
      .map(normalizeQuestion)
      .filter((item): item is ImageGradingQuestionOut => item !== null),
    summary: asText(raw.summary),
    suggestions: toArray(raw.suggestions).filter((item): item is string => typeof item === "string"),
    practice: toArray(raw.practice)
      .map(normalizePractice)
      .filter((item): item is ImageGradingPracticeOut => item !== null),
    degraded: asBool(raw.degraded),
    ai_provider: asText(raw.ai_provider),
    ai_model: asText(raw.ai_model),
    degrade_reason: asText(raw.degrade_reason),
    recognition_warning: asText(raw.recognition_warning),
  };
}

/** 上传图片：multipart（image / subject / grade），后端立刻返回任务 id。 */
export async function submitImageGrading(
  file: File,
  subject: string,
  grade: string,
): Promise<ImageGradingTaskOut> {
  const form = new FormData();
  form.append("image", file);
  form.append("subject", subject);
  if (grade) form.append("grade", grade);
  const raw = await api.upload<unknown>(`${BASE}/grading/images`, form);
  const source = isRecord(raw) ? raw : {};
  return {
    id: asText(source.id),
    status: normalizeStatus(source.status),
    result: null,
  };
}

/** 轮询任务状态与结果。 */
export async function fetchImageGradingTask(id: string): Promise<ImageGradingTaskOut> {
  const raw = await api.get<unknown>(`${BASE}/grading/images/${id}`);
  const source = isRecord(raw) ? raw : {};
  return {
    id: asText(source.id, id),
    status: normalizeStatus(source.status),
    result: isRecord(source.result) ? normalizeResult(source.result) : null,
  };
}

/** 本人的图片批改列表。 */
export async function fetchImageGradingList(limit = 20): Promise<ImageGradingSummaryOut[]> {
  const raw = await api.get<unknown>(`${BASE}/grading/images?limit=${limit}`);
  return toArray(raw)
    .filter(isRecord)
    .map((item) => ({
      id: asText(item.id),
      status: asText(item.status),
      subject: asText(item.subject),
      total_score: typeof item.total_score === "number" ? item.total_score : null,
      created_at: asText(item.created_at),
    }));
}
