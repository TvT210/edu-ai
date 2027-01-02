/**
 * 批改域的数据访问与形状归一。
 *
 * 与资料域同样的思路：页面只认归一后的形状，mock 与真实后端共用一套组件。
 */

import { api } from "@/lib/api";
import type {
  AssignmentOut,
  AssignmentSummaryOut,
  ErrorBookItemOut,
  GradingDetailOut,
  GradingDetailsOut,
  GradingResultOut,
  GradingTaskOut,
  RedoOut,
  SubmissionOut,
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

/* ---------- 作业 ---------- */

/** 作业列表摘要（GET /assignments，支持按班级/学科筛选，不含标准答案）。 */
export async function fetchAssignments(options?: {
  classId?: string;
  subject?: string;
}): Promise<AssignmentSummaryOut[]> {
  const params = new URLSearchParams();
  if (options?.classId) params.set("class_id", options.classId);
  if (options?.subject) params.set("subject", options.subject);
  const query = params.toString();
  const raw = await api.get<unknown>(`${BASE}/assignments${query ? `?${query}` : ""}`);
  return toArray(raw).flatMap((item) => {
    if (!isRecord(item)) return [];
    return [
      {
        id: asText(item.id),
        title: asText(item.title),
        subject: asText(item.subject, "数学"),
        class_id: asText(item.class_id),
        full_score: asNumber(item.full_score),
        status: asText(item.status, "published"),
        item_count: asNumber(item.item_count),
        created_at: asText(item.created_at),
      },
    ];
  });
}

/** 作业详情（题目在 items 里，不含标准答案）。 */
export async function fetchAssignment(assignmentId: string): Promise<AssignmentOut | null> {
  const raw = await api.get<unknown>(`${BASE}/assignments/${assignmentId}`);
  if (!isRecord(raw)) return null;
  return {
    id: asText(raw.id, assignmentId),
    title: asText(raw.title),
    subject: asText(raw.subject),
    class_id: asText(raw.class_id),
    full_score: asNumber(raw.full_score),
    status: asText(raw.status),
    items: toArray(raw.items).flatMap((item) => {
      if (!isRecord(item)) return [];
      return [
        {
          item_no: asNumber(item.item_no),
          question_type: asText(item.question_type, "single_choice") as AssignmentOut["items"][number]["question_type"],
          stem: asText(item.stem),
          options: toArray(item.options).flatMap((option) => {
            if (!isRecord(option)) return [];
            return [{ key: asText(option.key), text: asText(option.text) }];
          }),
          full_score: asNumber(item.full_score),
          knowledge_point: asText(item.knowledge_point),
          difficulty: asText(item.difficulty),
        },
      ];
    }),
    created_at: asText(raw.created_at),
  };
}

/* ---------- 提交与判分 ---------- */

export async function submitAnswers(
  assignmentId: string,
  answers: Record<string, string>,
  idempotencyKey: string,
): Promise<SubmissionOut> {
  const raw = await api.post<unknown>(`${BASE}/assignments/${assignmentId}/submissions`, {
    answers,
    idempotency_key: idempotencyKey,
  });
  const source = isRecord(raw) ? raw : {};
  return {
    submission_id: asText(source.submission_id),
    grading_task_id: asText(source.grading_task_id),
    status: asText(source.status),
    progress: asNumber(source.progress),
  };
}

export async function fetchTask(taskId: string): Promise<GradingTaskOut> {
  const raw = await api.get<unknown>(`${BASE}/grading-tasks/${taskId}`);
  const source = isRecord(raw) ? raw : {};
  return {
    id: asText(source.id, taskId),
    submission_id: asText(source.submission_id),
    assignment_id: asText(source.assignment_id),
    student_id: asText(source.student_id),
    status: asText(source.status),
    progress: asNumber(source.progress),
    degraded: asBool(source.degraded),
    degrade_reason: asText(source.degrade_reason),
    created_at: asText(source.created_at),
    finished_at: asText(source.finished_at),
  };
}

export async function fetchResult(taskId: string): Promise<GradingResultOut | null> {
  const raw = await api.get<unknown>(`${BASE}/grading-tasks/${taskId}/result`);
  if (!isRecord(raw)) return null;
  return {
    id: asText(raw.id),
    assignment_id: asText(raw.assignment_id),
    submission_id: asText(raw.submission_id),
    task_id: asText(raw.task_id, taskId),
    student_id: asText(raw.student_id),
    subject: asText(raw.subject),
    total_score: asNumber(raw.total_score),
    full_score: asNumber(raw.full_score),
    degraded: asBool(raw.degraded),
    degrade_reason: asText(raw.degrade_reason),
    ai_provider: asText(raw.ai_provider),
    ai_model: asText(raw.ai_model),
    objective: toArray(raw.objective).flatMap((item) => {
      if (!isRecord(item)) return [];
      return [
        {
          item_no: asNumber(item.item_no),
          stem: asText(item.stem),
          answer: asText(item.answer),
          student_answer: asText(item.student_answer),
          score: asNumber(item.score),
          full_score: asNumber(item.full_score),
          correct: asBool(item.correct),
          rule_id: asText(item.rule_id),
        },
      ];
    }),
    subjective: toArray(raw.subjective).flatMap((item) => {
      if (!isRecord(item)) return [];
      const range = toArray(item.score_range).map((value) => asNumber(value));
      const review = isRecord(item.review) ? item.review : null;
      return [
        {
          item_no: asNumber(item.item_no),
          stem: asText(item.stem),
          reference_score: asNumber(item.reference_score),
          score_range: [range[0] ?? 0, range[1] ?? 0] as [number, number],
          pending_review: asBool(item.pending_review),
          review: review
            ? {
                final_score: typeof review.final_score === "number" ? review.final_score : null,
                comment: asText(review.comment),
                reviewer: asText(review.reviewer),
                reviewed_at: asText(review.reviewed_at),
              }
            : null,
        },
      ];
    }),
    review: isRecord(raw.review)
      ? {
          final_score: typeof raw.review.final_score === "number" ? raw.review.final_score : null,
          comment: asText(raw.review.comment),
          reviewer: asText(raw.review.reviewer),
          reviewed_at: asText(raw.review.reviewed_at),
        }
      : null,
    created_at: asText(raw.created_at),
  };
}

export async function fetchDetails(taskId: string): Promise<GradingDetailsOut> {
  const raw = await api.get<unknown>(`${BASE}/grading-tasks/${taskId}/details`);
  const source = isRecord(raw) ? raw : {};
  const toDetail = (item: unknown): GradingDetailOut | null => {
    if (!isRecord(item)) return null;
    return {
      item_no: asNumber(item.item_no),
      point: asText(item.point),
      hit: asBool(item.hit),
      evidence: asText(item.evidence),
      score: asNumber(item.score),
      full_score: asNumber(item.full_score),
      rule_id: asText(item.rule_id),
      source: asText(item.source, "rule") as GradingDetailOut["source"],
    };
  };
  return {
    result_id: asText(source.result_id),
    details: toArray(source.details).flatMap((item) => {
      const detail = toDetail(item);
      return detail ? [detail] : [];
    }),
    history: toArray(source.history).flatMap((item) => {
      const detail = toDetail(item);
      return detail ? [detail] : [];
    }),
  };
}

/* ---------- 错题本 ---------- */

export async function fetchErrorBook(filters: {
  knowledgePoint?: string;
  status?: string;
}): Promise<ErrorBookItemOut[]> {
  const params = new URLSearchParams();
  if (filters.knowledgePoint) params.set("knowledge_point", filters.knowledgePoint);
  if (filters.status) params.set("status", filters.status);
  const query = params.toString();
  const raw = await api.get<unknown>(`${BASE}/error-book${query ? `?${query}` : ""}`);
  return toArray(raw).flatMap((item) => {
    if (!isRecord(item)) return [];
    return [
      {
        id: asText(item.id),
        student_id: asText(item.student_id),
        subject: asText(item.subject),
        knowledge_point: asText(item.knowledge_point),
        question: asText(item.question),
        answer: asText(item.answer),
        source: asText(item.source),
        wrong_reason: asText(item.wrong_reason),
        difficulty: asText(item.difficulty),
        status: asText(item.status),
        redo_count: asNumber(item.redo_count),
        created_at: asText(item.created_at),
      },
    ];
  });
}

export async function redoError(errorId: string, answer: string): Promise<RedoOut> {
  const raw = await api.post<unknown>(`${BASE}/error-book/${errorId}/redo`, { answer });
  const source = isRecord(raw) ? raw : {};
  const error = isRecord(source.error) ? source.error : {};
  const redo = isRecord(source.redo) ? source.redo : {};
  return {
    error: {
      id: asText(error.id, errorId),
      student_id: asText(error.student_id),
      subject: asText(error.subject),
      knowledge_point: asText(error.knowledge_point),
      question: asText(error.question),
      answer: asText(error.answer),
      source: asText(error.source),
      wrong_reason: asText(error.wrong_reason),
      difficulty: asText(error.difficulty),
      status: asText(error.status),
      redo_count: asNumber(error.redo_count),
      created_at: asText(error.created_at),
    },
    redo: {
      id: asNumber(redo.id),
      answer: asText(redo.answer),
      correct: asBool(redo.correct),
      created_at: asText(redo.created_at),
    },
  };
}
