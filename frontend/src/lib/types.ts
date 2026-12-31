/**
 * 与 docs/api-contract.md 对应的类型定义。契约变更时先改契约，再改这里。
 */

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

export type MaterialBlockOut = {
  idx: number;
  page: number;
  text: string;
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

/* ---------- 作业与批改域（契约 §3） ---------- */

export type AssignmentItemOut = {
  item_no: number;
  question_type: QuestionType;
  stem: string;
  options?: { key: string; text: string }[];
  full_score: number;
  knowledge_point: string;
  difficulty?: string;
};

export type AssignmentOut = {
  id: string;
  title: string;
  subject: string;
  class_id: string;
  full_score: number;
  status: string;
  items: AssignmentItemOut[];
  created_at: string;
};

export type SubmissionOut = {
  submission_id: string;
  grading_task_id: string;
  status: string;
  progress: number;
};

export type GradingTaskOut = {
  id: string;
  submission_id: string;
  assignment_id: string;
  student_id: string;
  status: string;
  progress: number;
  degraded: boolean;
  degrade_reason: string;
  created_at: string;
  finished_at: string;
};

export type ObjectiveDetailOut = {
  item_no: number;
  stem: string;
  answer: string;
  student_answer: string;
  score: number;
  full_score: number;
  correct: boolean;
  rule_id: string;
};

export type SubjectiveDetailOut = {
  item_no: number;
  stem: string;
  reference_score: number;
  score_range: [number, number];
  pending_review: boolean;
  review: GradingReviewOut | null;
};

export type GradingReviewOut = {
  final_score: number | null;
  comment: string;
  reviewer: string;
  reviewed_at: string;
};

export type GradingResultOut = {
  id: string;
  assignment_id: string;
  submission_id: string;
  task_id: string;
  student_id: string;
  subject: string;
  total_score: number;
  full_score: number;
  degraded: boolean;
  degrade_reason: string;
  objective: ObjectiveDetailOut[];
  subjective: SubjectiveDetailOut[];
  review: GradingReviewOut | null;
  created_at: string;
};

export type GradingDetailOut = {
  item_no: number;
  point: string;
  hit: boolean;
  evidence: string;
  score: number;
  full_score: number;
  rule_id: string;
  source: "rule" | "ai" | "teacher";
};

export type GradingDetailsOut = {
  result_id: string;
  details: GradingDetailOut[];
  history: GradingDetailOut[];
};

export type ErrorBookItemOut = {
  id: string;
  student_id: string;
  subject: string;
  knowledge_point: string;
  question: string;
  answer: string;
  source: string;
  wrong_reason: string;
  difficulty: string;
  status: string;
  redo_count: number;
  created_at: string;
};

export type RedoOut = {
  error: ErrorBookItemOut;
  redo: { id: number; answer: string; correct: boolean; created_at: string };
};

/* ---------- 学情域（契约 §6） ---------- */

export type MasteryItemOut = {
  knowledge_point: string;
  mastery: number | null;
  sample_size: number;
  trend: "up" | "down" | "flat";
  recent_accuracy: number;
};

export type MasteryOut = {
  student_id: string;
  subject: string;
  sample_size: number;
  items: MasteryItemOut[];
};

export type ProfileOut = {
  student_id: string;
  subject: string;
  strengths: MasteryItemOut[];
  weaknesses: MasteryItemOut[];
  suggestions: string[];
};

export type ClassMasteryOut = {
  class_id: string;
  subject: string;
  student_count: number;
  average_mastery: number;
  weak_points: { knowledge_point: string; mastery: number; samples: number }[];
};

export type ClassErrorsOut = {
  class_id: string;
  subject: string;
  total: number;
  dimensions: { dimension: string; count: number }[];
};

export type InterventionOut = {
  id: string;
  class_id: string;
  student_id: string;
  knowledge_point: string;
  suggestion: string;
  source: string;
  status: string;
  confirmed_by: string;
  confirmed_at: string;
  created_at: string;
};

/* ---------- 教学工具域（契约 §5） ---------- */

export type ParamOut = {
  name: string;
  value: number;
  min: number;
  max: number;
  step: number;
  unit: string;
};

export type GraphKeyPoint = {
  type: string;
  x?: number;
  y?: number;
  label: string;
};

export type GraphSpecOut = {
  type: string;
  expr: string;
  evaluated_expr?: string;
  domain: [number, number];
  points: [number, number][];
  key_points: GraphKeyPoint[];
  zeros: [number, number][];
  axes: { x: { min: number; max: number }; y: { min: number; max: number } };
  labels: { text: string; x: number; y: number }[];
  params?: ParamOut[];
  tool_version: string;
};

export type GeometrySpecOut = {
  type: "geometry";
  kind: string;
  points: [number, number][];
  edges: { from: number; to: number }[];
  labels: { text: string; x: number; y: number; kind?: string }[];
  axes: { x: { min: number; max: number }; y: { min: number; max: number } };
  tool_version: string;
};

/* ---------- 虚拟外教（契约 §5） ---------- */

export type VoiceOut = {
  voice_id: string;
  name: string;
  gender: string;
  speed: number;
  pitch: number;
  levels: string[];
  description: string;
  cloned?: boolean;
  status?: string;
};

export type TutorLevelOut = {
  level: string;
  name: string;
  max_sentence_words: number;
  strictness: string;
  topics: string[];
};

export type TutorSessionOut = {
  id: string;
  level: string;
  level_name: string;
  voice_id: string;
  topic: string;
  topic_index: number;
  topics: string[];
  turns_count: number;
  max_turns: number;
  status: string;
};

export type TutorCorrectionOut = {
  original: string;
  corrected: string;
  error_type: "grammar" | "vocabulary" | "word_order" | "pronunciation";
  severity: "must" | "suggest" | "minor";
  note: string;
};

export type TutorTurnOut = {
  session_id: string;
  turn_idx: number;
  reply: string;
  follow_up: string;
  corrections: TutorCorrectionOut[];
  topic: string;
  topic_index: number;
  level: string;
  voice_id: string;
  audio_ref: string | null;
  degraded: boolean;
  degrade_reason: string;
  guard: string;
  encourage: string;
  tts_tool_version: string;
};
