/**
 * 种子假数据（mock 模式使用）。
 *
 * 形状与 docs/api-contract.md 的契约严格一致：切到真实接口时组件代码零改动。
 * 后端真实接口就绪前，前端用 NEXT_PUBLIC_USE_MOCK=1 开发。
 */

import type { HealthOut, MaterialOut, SearchHitOut, ToolInfo } from "@/lib/types";

export const health: HealthOut = {
  app: "中学 AI 学习平台",
  status: "up",
  providers: ["dev-mock"],
  default_provider: "dev-mock",
  tools: ["chunker", "retriever", "function_graph"],
};

export const tools: ToolInfo[] = [
  {
    name: "chunker",
    version: "chunker@1.0.0",
    description: "文本分块，保留字符区间用于出处定位",
    input_schema: { type: "object", properties: { text: { type: "string" } } },
    output_schema: { type: "object", properties: { blocks: { type: "array" } } },
  },
  {
    name: "retriever",
    version: "retriever@1.0.0",
    description: "关键词召回 + 出处定位",
    input_schema: { type: "object", properties: { query: { type: "string" } } },
    output_schema: { type: "object", properties: { hits: { type: "array" } } },
  },
];

export const materials: MaterialOut[] = [
  {
    id: "m-0001",
    title: "二次函数笔记（必修）",
    subject: "数学",
    filename: "note_quadratic.txt",
    size: 2048,
    sha256: "9f2c1a".padEnd(64, "0"),
    visibility: "private",
    status: "parsed",
    created_at: "2026-12-20T09:12:00Z",
  },
  {
    id: "m-0002",
    title: "三角函数复习提纲",
    subject: "数学",
    filename: "note_trig.txt",
    size: 3072,
    sha256: "3ab7d4".padEnd(64, "0"),
    visibility: "class",
    status: "parsed",
    created_at: "2026-12-21T14:03:00Z",
  },
  {
    id: "m-0003",
    title: "Unit 3 单词表与例句",
    subject: "英语",
    filename: "unit3_words.txt",
    size: 1536,
    sha256: "7c9e02".padEnd(64, "0"),
    visibility: "private",
    status: "parsed",
    created_at: "2026-12-22T08:41:00Z",
  },
];

export const searchHits: SearchHitOut[] = [
  {
    material_id: "m-0001",
    material_title: "二次函数笔记（必修）",
    block_index: 1,
    text: "对称轴公式 x = -b/(2a)，顶点坐标 (-b/(2a), (4ac-b^2)/(4a))。",
    score: 3.42,
    char_start: 96,
    char_end: 148,
  },
  {
    material_id: "m-0002",
    material_title: "三角函数复习提纲",
    block_index: 0,
    text: "当角 θ 位于第二象限时，正弦为正、余弦为负、正切为负。",
    score: 1.87,
    char_start: 12,
    char_end: 54,
  },
];

export const blocks = [
  {
    idx: 0,
    page: 1,
    text: "二次函数的图像与性质\n抛物线 y = ax^2 + bx + c 开口向上，a > 0 时有最小值。",
    char_start: 0,
    char_end: 42,
  },
  {
    idx: 1,
    page: 1,
    text: "对称轴公式 x = -b/(2a)，顶点坐标 (-b/(2a), (4ac-b^2)/(4a))。",
    char_start: 96,
    char_end: 148,
  },
];

export const errorBook = [
  {
    id: "e-01",
    question: "已知二次函数 y = x^2 - 4x + 3，求顶点坐标与最小值。",
    subject: "数学",
    knowledge_point: "二次函数的图像与性质",
    difficulty: "基础",
    source: "作业一 / 第 3 题",
    wrong_reason: "顶点坐标代入公式时符号写错",
    redo_count: 0,
    status: "待订正",
  },
  {
    id: "e-02",
    question: "sin 150° 的值是多少？",
    subject: "数学",
    knowledge_point: "三角函数的诱导公式",
    difficulty: "基础",
    source: "作业一 / 第 7 题",
    wrong_reason: "把 150° 当成第一象限角处理",
    redo_count: 1,
    status: "订正中",
  },
];

export const classMastery = [
  { knowledge_point: "二次函数的图像与性质", mastery: 0.42, samples: 68, trend: -0.06 },
  { knowledge_point: "三角函数的诱导公式", mastery: 0.55, samples: 51, trend: 0.03 },
  { knowledge_point: "一次函数与反比例函数", mastery: 0.78, samples: 44, trend: 0.11 },
  { knowledge_point: "函数的概念与性质", mastery: 0.86, samples: 37, trend: 0.02 },
];
