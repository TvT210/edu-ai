/**
 * 图片批改域的文案口径与纯函数工具。
 *
 * 三条硬约束：
 * - 讲解要像老师讲题：拆成带小标题的段落，不是一行灰字；
 * - 错因要说人话：后端给的是错因代号，界面上要能一眼看懂；
 * - 颜色一律走语义令牌（这里不出现任何颜色值）。
 */

export type Tone = "neutral" | "primary" | "accent" | "success" | "warning" | "danger" | "info";

/** 错因代号 → 中文说法；后端没给的新错因原样透出，不猜。 */
const ERROR_TYPE_LABEL: Record<string, string> = {
  公式记错: "公式记错",
  计算失误: "计算失误",
  审题不清: "审题不清",
  思路偏差: "思路偏差",
  公式记错_符号: "公式记错（符号）",
  未作答: "未作答",
  空白作答: "空白作答",
};

export function errorTypeLabel(raw: string): string {
  const key = (raw ?? "").trim();
  if (!key) return "";
  return ERROR_TYPE_LABEL[key] ?? key;
}

/** 讲解里的小标题：识别「思路：」「易错点：」这类前缀。 */
const ANALYSIS_LABEL_SPLIT =
  /(思路|解法|方法|步骤|关键|注意|提醒|易错点|点评|小结|归纳|原因|分析|答案)\s*[:：]\s*/;

export type AnalysisBlock = {
  /** 小标题（没有小标题的段落为 null） */
  label: string | null;
  text: string;
};

/**
 * 把讲解文本拆成带小标题的段落。
 *
 * 后端的讲解既有整段一行、也有每行一个小标题的写法，
 * 所以按行切开后再按小标题切一次，两种写法都能拆出层次。
 */
export function parseAnalysis(text: string): AnalysisBlock[] {
  const blocks: AnalysisBlock[] = [];
  for (const line of (text ?? "").split(/\r?\n/)) {
    const trimmed = line.trim();
    if (!trimmed) continue;
    const parts = trimmed.split(ANALYSIS_LABEL_SPLIT);
    if (parts[0].trim()) blocks.push({ label: null, text: parts[0].trim() });
    for (let i = 1; i + 1 < parts.length; i += 2) {
      const label = parts[i].trim();
      const body = parts[i + 1].trim();
      if (label && body) blocks.push({ label, text: body });
    }
  }
  return blocks;
}

/** 批改阶段文案（等待态用）。 */
export const ANALYSIS_STAGES = [
  { title: "正在识别题目与作答", description: "从图片里找出题目、你的作答和分值", progress: 30 },
  { title: "正在判分", description: "对照标准答案逐题打分，标出错因", progress: 65 },
  { title: "正在生成逐题讲解", description: "写出解题思路和易错点，整理举一反三", progress: 90 },
] as const;

export function stageOf(index: number): (typeof ANALYSIS_STAGES)[number] {
  const clamped = Math.max(0, Math.min(ANALYSIS_STAGES.length - 1, index));
  return ANALYSIS_STAGES[clamped];
}

/** 文件大小展示：字节 → 人类可读。 */
export function formatBytes(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes <= 0) return "0 B";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

/** 得分率对应的色调：讲评时一眼看出这次考得怎么样。 */
export function scoreTone(rate: number): "success" | "primary" | "warning" | "danger" {
  if (rate >= 85) return "success";
  if (rate >= 60) return "primary";
  if (rate >= 40) return "warning";
  return "danger";
}
