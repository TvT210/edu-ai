import type { QuestionType } from "@/lib/types";

/** 题型的中文标签与语义色调（不同题型用不同色调区分）。 */
export const TYPE_LABEL: Record<QuestionType, string> = {
  single_choice: "单选",
  multi_choice: "多选",
  fill_blank: "填空",
  numeric: "数值",
  expression: "表达式",
  subjective: "解答",
};

/** 与设计系统 Badge 的语义色调一一对应。 */
export type BadgeTone =
  | "neutral"
  | "primary"
  | "accent"
  | "success"
  | "warning"
  | "danger"
  | "info";

export const TYPE_TONE: Record<QuestionType, BadgeTone> = {
  single_choice: "primary",
  multi_choice: "accent",
  fill_blank: "info",
  numeric: "success",
  expression: "warning",
  subjective: "neutral",
};

export const QUESTION_TYPES: QuestionType[] = [
  "single_choice",
  "multi_choice",
  "fill_blank",
  "numeric",
  "expression",
  "subjective",
];

export const DIFFICULTIES = ["基础", "提高", "挑战"];

/** 难度 → 语义色调（基础安全、提高注意、挑战偏难）。 */
export const DIFFICULTY_TONE: Record<string, "success" | "warning" | "danger"> = {
  基础: "success",
  提高: "warning",
  挑战: "danger",
};
