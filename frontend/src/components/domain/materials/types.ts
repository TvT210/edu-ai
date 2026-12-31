/**
 * 资料域的视图类型。
 *
 * 为什么单独定义：契约里的「资料详情」由基本信息（MaterialOut）和文本块
 * （MaterialBlockOut）两部分组成，AI 整理结果也有自己的结构。
 * 这些类型放在本目录，避免改动冻结的 `frontend/src/lib/types.ts`。
 */

import type { MaterialBlockOut, MaterialOut } from "@/lib/types";

/** 知识点：AI 整理出的一条结论。 */
export type KnowledgePointView = {
  name: string;
  summary: string;
  evidence: string[];
  difficulty: string;
};

/** 疑难点：AI 整理出的容易卡住的地方。 */
export type DifficultPointView = {
  point: string;
  reason: string;
  evidence: string[];
};

/** 引用逐字校验的结果：被剔除的要点（找不到原文依据）。 */
export type DroppedPointView = {
  field: string;
  name: string;
  reason: string;
  quotes: string[];
};

/** AI 整理结果的 result 部分。 */
export type MaterialAnalysisResult = {
  summary: string;
  knowledge_points: KnowledgePointView[];
  difficult_points: DifficultPointView[];
  suggestions: string[];
  dropped_points: DroppedPointView[];
};

/** 一次 AI 整理的完整返回（契约 §2 `POST /materials/{id}/analyze`）。 */
export type MaterialAnalysis = {
  id: string;
  material_id: string;
  type: string;
  provider: string;
  model: string;
  prompt_version: string;
  tool_version: string;
  status: string;
  result: MaterialAnalysisResult;
  created_at: string;
};

/** 资料详情 = 基本信息 + 文本块。 */
export type MaterialDetail = MaterialOut & {
  blocks: MaterialBlockOut[];
};
