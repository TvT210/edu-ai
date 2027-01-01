/**
 * 知识矩阵域的类型（对齐 docs/api-contract.md §6.1）。
 *
 * 与 `@/lib/types` 一样放在前端本地：知识矩阵是本域专属的数据形状，
 * 不混进全局类型文件。
 */

/** 等级：熟练 / 入门 / 薄弱 / 样本不足 / 未开始。 */
export type KnowledgeLevel =
  | "proficient"
  | "basic"
  | "weak"
  | "insufficient"
  | "not_started";

export type KnowledgeCell = {
  point_id: string;
  name: string;
  dimension: string;
  stage?: string;
  importance?: number;
  mastery: number | null;
  samples: number;
  correct?: number;
  exercised: number;
  available: number;
  progress: number;
  progress_percent?: number;
  level: KnowledgeLevel;
  started?: boolean;
  trend?: "up" | "down" | "flat";
  recent_accuracy?: number;
  tags: string[];
  prereq: string[];
  dependents?: string[];
  keywords?: string[];
  misconceptions?: string[];
};

export type MatrixSummary = {
  total_points: number;
  covered_points: number;
  coverage: number;
  coverage_percent?: number;
  weak_points: number;
  basic_points?: number;
  strong_points: number;
  insufficient_points?: number;
  untouched_points?: number;
  average_mastery: number | null;
  average_progress?: number;
};

export type MatrixOut = {
  student_id?: string;
  subject?: string;
  dimension?: string;
  cells: KnowledgeCell[];
  summary: MatrixSummary;
  generated_at?: string;
};

export type DiagnosisCause = {
  cause_point_id: string;
  cause_name?: string;
  reason: string;
  confidence: "high" | "medium" | "low";
  rule_id?: string;
};

export type DiagnosisItem = {
  point_id: string;
  name: string;
  dimension?: string;
  level: KnowledgeLevel;
  mastery: number | null;
  samples: number;
  causes: DiagnosisCause[];
};

export type DiagnosesOut = {
  student_id?: string;
  subject?: string;
  items: DiagnosisItem[];
  generated_at?: string;
};

export type PlanKind = "preview" | "review" | "habit";

export type PlanItem = {
  type: PlanKind;
  title: string;
  reason: string;
  point_ids: string[];
  point_names?: string[];
  actions: string[];
  priority: "high" | "medium" | "low";
  due_hint: string;
  confidence?: string;
  dimension?: string;
  percent?: number;
  rule_id?: string;
  prereq_count?: number;
};

export type PlanOut = {
  id: string;
  student_id: string;
  subject: string;
  kind: PlanKind;
  items: PlanItem[];
  created_at: string;
};

export type KnowledgePointOut = {
  id: string;
  name: string;
  subject: string;
  stage: string;
  dimension: string;
  aliases: string[];
  keywords: string[];
  importance: number;
  prereq: string[];
};

export type GraphNode = {
  id: string;
  name: string;
  dimension: string;
  mastery: number | null;
  samples: number;
  progress: number;
  level: KnowledgeLevel;
};

export type GraphEdge = { from: string; to: string };

export type GraphOut = {
  subject: string;
  student_id: string;
  nodes: GraphNode[];
  edges: GraphEdge[];
  summary: MatrixSummary;
};

/* ---------- 教师视角：班级矩阵（只给整体，不排名） ---------- */

export type ClassMatrixCell = {
  point_id: string;
  name: string;
  dimension: string;
  mastery: number | null;
  samples: number;
  student_count: number;
  level: KnowledgeLevel;
};

export type ClassMatrixSummary = {
  total_points: number;
  covered_points: number;
  coverage: number;
  average_mastery: number | null;
  weak_points: ClassMatrixCell[];
  weak_point_count: number;
  error_total: number;
  error_dimensions: { dimension: string; count: number; percent: number }[];
};

export type ClassMatrixOut = {
  class_id?: string;
  subject?: string;
  student_count?: number;
  cells?: ClassMatrixCell[];
  summary?: ClassMatrixSummary;
  /** 扁平口径（演示数据）：覆盖率与平均掌握度直接放在顶层。 */
  coverage?: number;
  average_mastery?: number | null;
  /** 扁平口径的薄弱点：知识点用 `knowledge_point`（名称）而不是 `name`。 */
  weak_points?: {
    knowledge_point?: string;
    name?: string;
    mastery: number;
    samples?: number;
  }[];
  error_dimensions?: { dimension: string; count: number; percent?: number }[];
};
