import type { QuestionType } from "@/lib/types";

/** 题型的中文标签与学科色（学习机风格：不同题型一个颜色）。 */
export const TYPE_LABEL: Record<QuestionType, string> = {
  single_choice: "单选",
  multi_choice: "多选",
  fill_blank: "填空",
  numeric: "数值",
  expression: "表达式",
  subjective: "解答",
};

export const TYPE_TONE: Record<QuestionType, "blue" | "orange" | "green" | "purple" | "pink" | "yellow"> = {
  single_choice: "blue",
  multi_choice: "orange",
  fill_blank: "green",
  numeric: "purple",
  expression: "pink",
  subjective: "yellow",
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

/** 难度 → 标签色。 */
export const DIFFICULTY_TONE: Record<string, "ok" | "warn" | "err"> = {
  基础: "ok",
  提高: "warn",
  挑战: "err",
};
