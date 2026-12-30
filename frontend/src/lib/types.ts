/** 与 docs/api-contract.md 对应的类型定义。契约变更时先改契约，再改这里。 */

export type HealthOut = {
  app: string;
  status: "up" | "down";
  providers: string[];
  default_provider: string | null;
  tools: string[];
};

export type ToolInfo = {
  name: string;
  version: string;
  description: string;
  input_schema: Record<string, unknown>;
  output_schema: Record<string, unknown>;
};

export type MaterialOut = {
  id: string;
  title: string;
  subject: string;
  filename: string;
  size: number;
  sha256: string;
  visibility: string;
  status: string;
  created_at: string;
};

export type SearchHitOut = {
  material_id: string;
  material_title: string;
  block_index: number;
  text: string;
  score: number;
  char_start: number;
  char_end: number;
};

/* ---------- 组卷与题库域（契约 §4） ---------- */

export type QuestionType =
  | "single_choice"
  | "multi_choice"
  | "fill_blank"
  | "numeric"
  | "expression"
  | "subjective";

export type QuestionStatus = "draft" | "reviewed" | "rejected";

export type QuestionOut = {
  id: string;
  subject: string;
  knowledge_point: string;
  question_type: QuestionType;
  stem: string;
  options: { key: string; text: string }[];
  answer: string;
  analysis: string;
  full_score: number;
  difficulty: string;
  status: QuestionStatus;
  source: string;
  created_by: string;
  reviewed_by: string;
  tool_version: string;
  created_at: string;
};

export type BlueprintItem = {
  question_type: QuestionType;
  count: number;
  score: number;
};

export type Blueprint = {
  items: BlueprintItem[];
  difficulty_ratio: Record<string, number>;
  knowledge_points: string[];
};

export type PaperItemOut = {
  item_no: number;
  question_id: string;
  score: number;
  question_type: QuestionType;
  difficulty: string;
  knowledge_point: string;
  stem: string;
};

export type PaperOut = {
  id: string;
  title: string;
  subject: string;
  status: string;
  total_score: number;
  items: PaperItemOut[];
  difficulty_actual?: Record<string, number>;
  difficulty_target?: Record<string, number>;
  created_at: string;
};

export type ExportOut = {
  paper_id: string;
  format: string;
  filename: string;
  download_url: string;
  include_answers: boolean;
};
