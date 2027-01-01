/**
 * 批改域的纯函数：题目类型、判分状态、依据来源、错题状态的展示口径。
 *
 * 抽成纯函数是为了让"怎么显示"有唯一定义，也方便 vitest 直接覆盖。
 */

import type {
  AssignmentItemOut,
  GradingDetailOut,
  GradingResultOut,
  ObjectiveDetailOut,
  SubjectiveDetailOut,
} from "@/lib/types";

export type Tone = "neutral" | "primary" | "accent" | "success" | "warning" | "danger" | "info";

/** 题型中文名。 */
export function questionTypeLabel(type: string): string {
  switch (type) {
    case "single_choice":
      return "单选题";
    case "multi_choice":
      return "多选题";
    case "fill_blank":
      return "填空题";
    case "numeric":
      return "计算题";
    case "expression":
      return "化简题";
    case "subjective":
      return "解答题";
    default:
      return "题目";
  }
}

/** 题型对应的作答控件。 */
export function answerKind(type: string): "choice" | "multi" | "text" | "number" | "long" {
  switch (type) {
    case "single_choice":
      return "choice";
    case "multi_choice":
      return "multi";
    case "numeric":
      return "number";
    case "subjective":
      return "long";
    default:
      return "text";
  }
}

/** 客观题对错标签。 */
export function objectiveVerdict(item: ObjectiveDetailOut): { label: string; tone: Tone } {
  if (item.correct) return { label: "答对", tone: "success" };
  if (item.score > 0) return { label: "部分得分", tone: "warning" };
  return { label: "答错", tone: "danger" };
}

/**
 * 主观题状态。
 *
 * 红线：AI 给的参考分一律 `pending_review=true`，界面必须显示"待复核"，
 * 不能把还没复核的参考分说成正式成绩。
 */
export function subjectiveVerdict(item: SubjectiveDetailOut): {
  label: string;
  tone: Tone;
  pending: boolean;
} {
  if (item.pending_review) return { label: "待复核", tone: "warning", pending: true };
  if (item.review) return { label: "已复核", tone: "success", pending: false };
  return { label: "待复核", tone: "warning", pending: true };
}

/** 分数区间文案（如 3.5 ~ 6.5 分）。 */
export function scoreRangeLabel(range: [number, number]): string {
  return `${range[0]} ~ ${range[1]} 分`;
}

/** 依据来源标签：规则判分 / 模型参考分 / 教师复核。 */
export function detailSourceLabel(source: GradingDetailOut["source"]): { label: string; tone: Tone } {
  switch (source) {
    case "rule":
      return { label: "规则判分", tone: "primary" };
    case "ai":
      return { label: "模型参考分", tone: "warning" };
    case "teacher":
      return { label: "教师复核", tone: "success" };
    default:
      return { label: "其他依据", tone: "neutral" };
  }
}

/**
 * 降级提示。
 *
 * 模型不可用时后端会降级为规则分并标 `degraded=true`，
 * 界面必须如实说明"本次判分降级"，不能当成正常 AI 判分来讲。
 */
export function degradedNotice(
  degraded: boolean,
  reason: string,
): { title: string; description: string } | null {
  if (!degraded) return null;
  return {
    title: "本次判分降级",
    description: reason || "判分模型暂时不可用，主观题只按规则给了参考分，这个分数还要等老师复核。",
  };
}

/** 错题订正状态。 */
export const ERROR_STATUS: Record<string, { label: string; tone: Tone }> = {
  待订正: { label: "待订正", tone: "danger" },
  订正中: { label: "订正中", tone: "warning" },
  已订正: { label: "已订正", tone: "success" },
};

export function errorStatusMeta(status: string): { label: string; tone: Tone } {
  return ERROR_STATUS[status] ?? { label: status || "未知", tone: "neutral" };
}

/**
 * 重做结果对应的订正状态。
 *
 * 答对 → 已订正；答错 → 订正中（保留在错题本里继续练）。
 */
export function redoStatus(correct: boolean): string {
  return correct ? "已订正" : "订正中";
}

/** 重做结果的提示文案（面向学生，不说教）。 */
export function redoFeedback(correct: boolean): { text: string; tone: "success" | "warning" } {
  return correct
    ? { text: "已订正，这道题过了。", tone: "success" }
    : { text: "再想想，对照答案看看差在哪。", tone: "warning" };
}

/** 提交前的检查：哪些题还没作答。 */
export function unansweredItems(
  items: AssignmentItemOut[],
  answers: Record<string, string>,
): AssignmentItemOut[] {
  return items.filter((item) => !answers[String(item.item_no)]?.trim());
}

/** 生成幂等键：同一次提交重复点击不会重复判分。 */
export function newIdempotencyKey(): string {
  const random = Math.random().toString(36).slice(2, 10);
  return `sub-${Date.now().toString(36)}-${random}`;
}

/** 总分是否满分（用于给个鼓励的表情）。 */
export function isPerfectScore(result: GradingResultOut): boolean {
  return result.full_score > 0 && result.total_score >= result.full_score;
}
