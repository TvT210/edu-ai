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
  /** 去 LaTeX 的纯文本题干（检索/朗读用） */
  stem_plain?: string;
  /** 配图规格（坐标系函数图 / 几何图，见 docs/structured/figure-spec.json） */
  figure?: Record<string, unknown>;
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

/** 作业列表摘要（GET /assignments，不含题目与标准答案）。 */
export type AssignmentSummaryOut = {
  id: string;
  title: string;
  subject: string;
  class_id: string;
  full_score: number;
  status: string;
  item_count: number;
  created_at: string;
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
  /** 参考分出自哪个 provider / 模型（留痕） */
  ai_provider?: string;
  ai_model?: string;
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

/* ---------- 图片批改（契约 §3.1） ---------- */

/** 图片批改任务状态：queued → processing → done / failed。 */
export type ImageGradingStatus = "queued" | "processing" | "done" | "failed";

/** 识别出的一道题：题干、标准答案、学生作答、得分与讲解。 */
export type ImageGradingQuestionOut = {
  item_no: number;
  stem: string;
  knowledge_point: string;
  answer: string;
  student_answer: string;
  score: number;
  full_score: number;
  correct: boolean;
  /** 讲解：解题思路 + 易错点（自然段，可能带小标题） */
  analysis: string;
  /** 错因（取值同 grading-rules.json 的错因口径），答对时为空 */
  error_type: string;
};

/** 举一反三：同类变式题建议。 */
export type ImageGradingPracticeOut = {
  title: string;
  hint: string;
};

export type ImageGradingResultOut = {
  total_score: number;
  full_score: number;
  /** 得分率，统一归一成百分数（0~100） */
  score_rate: number;
  questions: ImageGradingQuestionOut[];
  /** 整体表现评语 */
  summary: string;
  /** 下一步怎么练（可执行建议） */
  suggestions: string[];
  /** 举一反三：同类变式题 */
  practice: ImageGradingPracticeOut[];
  /** 模型不可用时降级为规则分 */
  degraded: boolean;
  ai_provider: string;
  ai_model: string;
  degrade_reason: string;
  /** 图片识别提醒（必须展示，让学生核对原图） */
  recognition_warning: string;
};

/** 图片批改任务：POST 立刻返回，GET 轮询取进度与结果。 */
export type ImageGradingTaskOut = {
  id: string;
  status: ImageGradingStatus;
  result: ImageGradingResultOut | null;
};

/** 图片批改列表项。 */
export type ImageGradingSummaryOut = {
  id: string;
  status: string;
  subject: string;
  total_score: number | null;
  created_at: string;
};
