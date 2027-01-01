/**
 * 虚拟外教域的纯函数：纠错级别、错误类型、边界守卫、难度档位的展示口径。
 *
 * 抽成纯函数是为了让"语气/难度怎么显示"有唯一的定义，也方便 vitest 直接覆盖。
 */

import type { TutorCorrectionOut } from "@/lib/types";

/** 展示用的语义色调，与设计系统 Badge / Progress 的 tone 对齐。 */
export type Tone = "primary" | "success" | "warning" | "danger" | "neutral";

/** 纠错严重程度：must 必须改，suggest 建议改，minor 小提示。 */
export function severityMeta(severity: TutorCorrectionOut["severity"]): {
  label: string;
  tone: Tone;
} {
  if (severity === "must") return { label: "必须改", tone: "danger" };
  if (severity === "suggest") return { label: "建议改", tone: "warning" };
  return { label: "小提示", tone: "neutral" };
}

/** 错误类型的中文名。 */
export function errorTypeMeta(errorType: TutorCorrectionOut["error_type"]): string {
  if (errorType === "grammar") return "语法";
  if (errorType === "vocabulary") return "词汇";
  if (errorType === "word_order") return "语序";
  return "发音";
}

/** 难度档位的中文名（拿不到档位表时兜底）。 */
export function levelLabel(level: string): string {
  if (level === "basic") return "入门";
  if (level === "zhongkao") return "中考";
  if (level === "gaokao") return "高考";
  return level;
}

/**
 * 纠错严格程度的中文名。
 *
 * 真实接口给的是 lenient/normal/strict，演示数据给的是中文，
 * 界面统一显示中文给学生看。
 */
export function strictnessLabel(strictness: string): string {
  if (strictness === "lenient") return "宽松";
  if (strictness === "normal") return "适中";
  if (strictness === "strict") return "严格";
  return strictness;
}

/**
 * 边界守卫提示。
 *
 * guard 非空表示这一轮没有走正常外教回复（例如学科问题被转交批改链路），
 * 界面必须把它单独讲清楚，不能当成一条普通回复展示。
 */
export function guardMeta(guard: string): { title: string; description: string } | null {
  if (!guard.trim()) return null;
  if (guard === "subject_question") {
    return {
      title: "这是学科问题，已转交批改链路",
      description: "外教只负责英语口语交流，学科题已经转给解题批改流程，这里不会给答案。",
    };
  }
  return {
    title: "这一轮被边界规则拦下了",
    description: guard,
  };
}

/** 克隆音色状态说明：让学生知道这不是真人外教。 */
export function voiceStatusMeta(status?: string): { label: string; tone: Tone } | null {
  if (!status) return null;
  if (status === "ready") return { label: "克隆音色·已就绪", tone: "success" };
  if (status === "pending") return { label: "克隆音色·生成中", tone: "warning" };
  return { label: "克隆音色·不可用", tone: "danger" };
}

/** 音色是否可选：克隆音色没就绪时不能用。 */
export function voiceSelectable(cloned: boolean, status?: string): boolean {
  if (!cloned) return true;
  return !status || status === "ready";
}

/** 降级提示文案。 */
export function degradedMeta(reason: string): { title: string; description: string } {
  return {
    title: "本次回答是降级版本",
    description: reason || "模型或语音服务暂时不可用，外教改用规则版追问继续和你聊。",
  };
}
