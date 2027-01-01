/**
 * 知识矩阵域的展示口径与纯函数。
 *
 * 单独抽出来是为了两件事：
 * 1. 页面组件只管渲染，判定逻辑集中一处，避免同一个口径在三个区块里各写一遍；
 * 2. 这些是纯函数，可以直接被 vitest 覆盖（不依赖 DOM）。
 *
 * 口径与后端一致（docs/api-contract.md §6.1）：
 * 掌握度阶梯 `≥85` 熟练 / `≥60` 入门 / `>0` 薄弱 / `0` 未开始 / `null` 样本不足。
 */

import type {
  ClassMatrixOut,
  DiagnosisItem,
  KnowledgeCell,
  KnowledgeLevel,
  MatrixSummary,
  PlanItem,
  PlanKind,
} from "./types";

/** 样本不足错误码：所有知识点的有效作答都不足 5 条时后端返回（契约 §6）。 */
export const SAMPLE_INSUFFICIENT_CODE = 60001;

/** 每个知识点至少要有的有效作答条数，与后端 MIN_SAMPLE 一致。 */
export const MIN_SAMPLE = 5;

/** 等级的中文说法（给学生看的是"现在什么状态"，不是评价）。 */
export const LEVEL_TEXT: Record<KnowledgeLevel, string> = {
  proficient: "熟练",
  basic: "入门",
  weak: "薄弱",
  insufficient: "样本不足",
  not_started: "未开始",
};

/** 等级对应的语义色调（配合 Badge 使用，不写死颜色）。 */
export const LEVEL_TONE: Record<
  KnowledgeLevel,
  "success" | "primary" | "warning" | "neutral" | "info"
> = {
  proficient: "success",
  basic: "primary",
  weak: "warning",
  insufficient: "info",
  not_started: "neutral",
};
/**
 * 掌握度折算成百分数。
 *
 * 后端掌握度是百分数（0~100），而演示数据给的是比例（0~1），
 * 两种口径都在契约里出现过，所以统一在这里折算，页面里只出现一种写法。
 */
export function toPercent(value: number | null | undefined): number | null {
  if (value === null || value === undefined) return null;
  if (!Number.isFinite(value)) return null;
  if (value > 0 && value <= 1) return Math.round(value * 100);
  return Math.round(value);
}

/**
 * 等级分档（前端兜底口径，与后端 level_of 一致）。
 *
 * 后端已给 `level`，这里再算一次是为了两件事：
 * 1. mock 数据只有掌握度没有 level 时也能画热力图；
 * 2. 前端做局部筛选时不必再回后端。
 */
export function levelOf(mastery: number | null | undefined, samples = 0): KnowledgeLevel {
  const percent = toPercent(mastery);
  if (percent === null) return "insufficient";
  if (percent >= 85) return "proficient";
  if (percent >= 60) return "basic";
  if (percent > 0) return "weak";
  return "not_started";
}

/**
 * 单元格的实际等级：后端给了就信后端，没给（mock）才自己算。
 *
 * 后端给的等级是契约里的五档；遇到不认识的值（例如演示数据里的 "ok"）
 * 一律回落到"按掌握度自己算"，不显示空白标签。
 */
export function cellLevel(
  cell: Pick<KnowledgeCell, "level" | "mastery" | "samples">,
): KnowledgeLevel {
  const known = LEVEL_TEXT[cell.level as KnowledgeLevel];
  if (known) return cell.level as KnowledgeLevel;
  return levelOf(cell.mastery, cell.samples);
}

/** 样本不足时告诉学生还差多少条。 */
export function remainingSamples(sampleSize: number): number {
  return Math.max(0, MIN_SAMPLE - sampleSize);
}

/** 是否是"样本不足"（60001）。 */
export function isSampleInsufficient(err: unknown): boolean {
  if (typeof err !== "object" || err === null) return false;
  const code = (err as { code?: unknown }).code;
  return code === SAMPLE_INSUFFICIENT_CODE || code === 400;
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

/** 样本不足时的说明文案。 */
export function sampleInsufficientText(subject: string): string {
  return `${subject} 的有效作答还不够（每个知识点至少要 5 条），所以先不给掌握度数字。多做几道题、提交一次作业，这里就会自动算出来。`;
}

/* ---------- 矩阵汇总 ---------- */

/**
 * 矩阵汇总（前端自算，后端没给 summary 时兜底）。
 *
 * 口径与后端一致：
 * - 覆盖率 = 有作答记录的知识点数 / 知识点总数；
 * - 薄弱点数 = 掌握度低 **且** 样本足（不是按 level 标签数）；
 * - 优势点数 = 熟练档的知识点数；
 * - 平均掌握度 = 只对有数的知识点求平均，没数就不给。
 */
export function summarize(cells: KnowledgeCell[]): MatrixSummary {
  const total = cells.length;
  const covered = cells.filter((cell) => cell.samples > 0).length;
  const scored = cells.filter((cell) => cell.mastery !== null && cell.mastery !== undefined);
  const weak = cells.filter(
    (cell) =>
      cell.mastery !== null &&
      cell.mastery !== undefined &&
      cell.samples >= MIN_SAMPLE &&
      cell.mastery < 60,
  ).length;
  const strong = cells.filter((cell) => cellLevel(cell) === "proficient").length;
  const average = scored.length
    ? Math.round(
        (scored.reduce((sum, cell) => sum + (cell.mastery ?? 0), 0) / scored.length) * 10,
      ) / 10
    : null;
  return {
    total_points: total,
    covered_points: covered,
    coverage: total ? Math.round((covered / total) * 10000) / 10000 : 0,
    coverage_percent: total ? Math.round((covered / total) * 100) : 0,
    weak_points: weak,
    strong_points: strong,
    average_mastery: average,
    average_progress:
      total > 0
        ? Math.round((cells.reduce((sum, cell) => sum + (cell.progress ?? 0), 0) / total) * 10000) / 10000
        : 0,
  };
}

/** 把矩阵按维度分组（热力图的行）。 */
export function groupByDimension(cells: KnowledgeCell[]): { dimension: string; cells: KnowledgeCell[] }[] {
  const groups = new Map<string, KnowledgeCell[]>();
  for (const cell of cells) {
    const key = cell.dimension || "其他";
    const list = groups.get(key);
    if (list) list.push(cell);
    else groups.set(key, [cell]);
  }
  return Array.from(groups.entries()).map(([dimension, list]) => ({
    dimension,
    cells: list,
  }));
}

/** 热力图格子的语义底色（按等级取，不用写死颜色）。 */
export function cellSurface(cell: KnowledgeCell): string {
  switch (cellLevel(cell)) {
    case "proficient":
      return "bg-success-soft border-success/25 text-success";
    case "basic":
      return "bg-primary-soft border-primary/25 text-primary";
    case "weak":
      return "bg-warning-soft border-warning/25 text-warning";
    case "insufficient":
      return "bg-info-soft border-info/25 text-info";
    default:
      return "bg-surface-2 border-line text-muted";
  }
}

/* ---------- 归因 ---------- */

/** 置信度的中文说法。 */
export const CONFIDENCE_TEXT: Record<"high" | "medium" | "low", string> = {
  high: "有把握",
  medium: "大概率",
  low: "先补样本",
};

/** 置信度对应的语义色调。 */
export const CONFIDENCE_TONE: Record<"high" | "medium" | "low", "success" | "warning" | "info"> = {
  high: "success",
  medium: "warning",
  low: "info",
};

/** 置信度徽标上的完整说法（含解释，避免只有颜色）。 */
export function confidenceLabel(confidence: "high" | "medium" | "low"): string {
  return CONFIDENCE_TEXT[confidence] ?? CONFIDENCE_TEXT.low;
}

/**
 * 归因展示用的行：把每个失分知识点的候选缺口摊平。
 *
 * 置信度低的排后面——它们只是"待确认"，不该和"有把握"的结论混在一起。
 */
export function flattenDiagnoses(items: DiagnosisItem[]): {
  point: DiagnosisItem;
  cause: DiagnosisItem["causes"][number];
}[] {
  const order: Record<string, number> = { high: 0, medium: 1, low: 2 };
  const rows: { point: DiagnosisItem; cause: DiagnosisItem["causes"][number] }[] = [];
  for (const point of items) {
    for (const cause of point.causes) {
      rows.push({ point, cause });
    }
  }
  rows.sort(
    (a, b) =>
      (order[a.cause.confidence] ?? 3) - (order[b.cause.confidence] ?? 3) ||
      a.point.mastery! - b.point.mastery!,
  );
  return rows;
}

/* ---------- 计划 ---------- */

/** 计划类型的标签。 */
export const PLAN_KIND_TEXT: Record<PlanKind, string> = {
  preview: "预习",
  review: "复习",
  habit: "习惯调整",
};

/** 优先级的语义色调。 */
export const PRIORITY_TONE: Record<"high" | "medium" | "low", "danger" | "warning" | "neutral"> = {
  high: "danger",
  medium: "warning",
  low: "neutral",
};

/** 优先级的中文说法。 */
export const PRIORITY_TEXT: Record<"high" | "medium" | "low", string> = {
  high: "优先做",
  medium: "这周做",
  low: "有空做",
};

/**
 * 计划排序：前置优先 → 薄弱优先 → 遗忘加权（久未练的靠前）。
 *
 * 与后端的排序口径一致，前端再排一次是为了让"读回来的历史计划"
 * 也保持同样的顺序。
 */
export function sortPlanItems(items: PlanItem[]): PlanItem[] {
  const priorityOrder: Record<string, number> = { high: 0, medium: 1, low: 2 };
  return [...items].sort(
    (a, b) =>
      (priorityOrder[a.priority] ?? 3) - (priorityOrder[b.priority] ?? 3) ||
      (b.prereq_count ?? 0) - (a.prereq_count ?? 0) ||
      a.title.localeCompare(b.title, "zh-Hans-CN"),
  );
}

/* ---------- 载荷归一 ---------- */

/**
 * 班级矩阵载荷归一。
 *
 * 后端给的是「顶层 `summary` + `cells`」的完整口径，
 * 演示数据给的是「顶层扁平字段」；两种都接住，页面里只出现一种写法。
 */
export function normalizeClassMatrix(data: ClassMatrixOut): {
  studentCount: number;
  coverage: number;
  averageMastery: number | null;
  weakPoints: {
    name: string;
    mastery: number;
    samples: number;
    dimension?: string;
    studentCount?: number;
  }[];
  errorTotal: number;
  errorDimensions: { dimension: string; count: number; percent: number }[];
} {
  const summary = data.summary;
  const rawWeak = summary?.weak_points ?? data.weak_points ?? [];
  const weakPoints = rawWeak.map((item) => {
    const wide = item as {
      name?: string;
      knowledge_point?: string;
      mastery: number;
      samples?: number;
      dimension?: string;
      student_count?: number;
    };
    return {
      name: wide.name ?? wide.knowledge_point ?? "",
      mastery: wide.mastery ?? 0,
      samples: wide.samples ?? 0,
      dimension: wide.dimension,
      studentCount: wide.student_count,
    };
  });

  const rawDimensions = summary?.error_dimensions ?? data.error_dimensions ?? [];
  const dimensionTotal = rawDimensions.reduce((sum, item) => sum + item.count, 0);

  return {
    studentCount: data.student_count ?? summary?.total_points ?? 0,
    coverage: summary?.coverage ?? data.coverage ?? 0,
    averageMastery: summary?.average_mastery ?? data.average_mastery ?? null,
    weakPoints,
    errorTotal: summary?.error_total ?? dimensionTotal,
    errorDimensions: rawDimensions.map((item) => ({
      dimension: item.dimension,
      count: item.count,
      percent: item.percent ?? (dimensionTotal > 0 ? (item.count / dimensionTotal) * 100 : 0),
    })),
  };
}
