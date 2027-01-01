/**
 * 组卷页演示数据（mock 模式使用，形状对齐契约 §4）。
 * 真实接口就绪后只需把 mock 开关关掉，组件代码零改动。
 */

import type { Blueprint, PaperOut, QuestionOut } from "@/lib/types";

/** 演示用配图：抛物线 y = x^2 - 3x + 2（含零点与顶点），形状与后端 build_figure 输出一致。 */
const mockParabolaFigure = {
  kind: "coordinate",
  title: "y = x² - 3x + 2 的图象",
  axes: {
    x: { min: -1, max: 5, label: "x", ticks: 1 },
    y: { min: -1, max: 5, label: "y", ticks: 1 },
    grid: true,
    origin: true,
    unit_x: 1,
    unit_y: 1,
  },
  functions: [
    {
      id: "f1",
      expr: "x**2 - 3*x + 2",
      evaluated_expr: "x**2 - 3*x + 2",
      label: "y = x² - 3x + 2",
      style: "solid",
      token: "primary",
      visible: true,
      domain: [-1, 5],
      params: [],
      points: [
        [-1, 6],
        [0, 2],
        [0.5, 0.75],
        [1, 0],
        [1.5, -0.25],
        [2, 0],
        [2.5, 0.75],
        [3, 2],
        [3.5, 4.25],
        [4, 6],
        [4.5, 8.75],
        [5, 12],
      ],
      zeros: [
        [1, 0],
        [2, 0],
      ],
      key_points: [
        { type: "vertex", x: 1.5, y: -0.25, label: "顶点(1.5, -0.25)" },
        { type: "axis", x: 1.5, label: "对称轴 x=1.5" },
      ],
    },
  ],
  points: [],
  segments: [],
  polygons: [],
  circles: [],
  annotations: [],
  marks: [],
  tool_version: "figure@1.0.0",
};

export const mockQuestions: QuestionOut[] = [
  {
    id: "q-mock-001",
    subject: "数学",
    knowledge_point: "一元二次方程",
    question_type: "single_choice",
    stem: "方程 $x^{2} - 3x + 2 = 0$ 的两根是（ ）",
    options: [
      { key: "A", text: "1 和 2" },
      { key: "B", text: "1 和 3" },
      { key: "C", text: "2 和 3" },
    ],
    answer: "A",
    analysis: "因式分解 $(x-1)(x-2)=0$。",
    full_score: 3,
    difficulty: "基础",
    status: "reviewed",
    source: "manual",
    created_by: "teacher-01",
    reviewed_by: "teacher-01",
    tool_version: "",
    created_at: "2026-12-22T09:00:00Z",
  },
  {
    id: "q-mock-002",
    subject: "数学",
    knowledge_point: "二次函数",
    question_type: "single_choice",
    stem: "函数 $y = x^{2} - 4x + 3$ 的对称轴是（ ）",
    options: [
      { key: "A", text: "$x = 2$" },
      { key: "B", text: "$x = -2$" },
      { key: "C", text: "$x = 1$" },
    ],
    answer: "A",
    analysis: "对称轴 $x = -b/(2a) = 2$。",
    full_score: 3,
    difficulty: "提高",
    status: "reviewed",
    source: "manual",
    created_by: "teacher-01",
    reviewed_by: "teacher-01",
    tool_version: "",
    created_at: "2026-12-22T09:10:00Z",
    figure: mockParabolaFigure,
  },
  {
    id: "q-mock-003",
    subject: "数学",
    knowledge_point: "概率初步",
    question_type: "fill_blank",
    stem: "同时抛掷两枚均匀硬币，恰好出现一正一反的概率是 ______。",
    options: [],
    answer: "1/2",
    analysis: "四种等可能结果中有两种满足。",
    full_score: 4,
    difficulty: "基础",
    status: "reviewed",
    source: "ai",
    created_by: "teacher-01",
    reviewed_by: "teacher-01",
    tool_version: "question-generate@v1+dedup@1.0.0",
    created_at: "2026-12-22T09:20:00Z",
  },
  {
    id: "q-mock-004",
    subject: "数学",
    knowledge_point: "二次函数",
    question_type: "subjective",
    stem: "已知二次函数 $y = x^{2} - 4x + 3$，求它的顶点坐标与最小值。",
    options: [],
    answer: "顶点 $(2, -1)$，最小值 $-1$",
    analysis: "配方得 $y = (x-2)^{2} - 1$。",
    full_score: 8,
    difficulty: "挑战",
    status: "draft",
    source: "ai",
    created_by: "teacher-01",
    reviewed_by: "",
    tool_version: "question-generate@v1+dedup@1.0.0",
    created_at: "2026-12-22T09:30:00Z",
  },
];

/** 按配比生成试卷草稿（mock 版；服务端才是权威实现）。 */
export function mockCompose(title: string, subject: string, blueprint: Blueprint): PaperOut {
  const items: PaperOut["items"] = [];
  let no = 1;
  for (const spec of blueprint.items) {
    const pool = mockQuestions.filter(
      (q) =>
        q.question_type === spec.question_type &&
        q.status === "reviewed" &&
        (!blueprint.knowledge_points.length ||
          blueprint.knowledge_points.includes(q.knowledge_point)),
    );
    const picked = pool.slice(0, Math.min(spec.count, pool.length));
    for (const q of picked) {
      items.push({
        item_no: no++,
        question_id: q.id,
        score: spec.score,
        question_type: q.question_type,
        difficulty: q.difficulty,
        knowledge_point: q.knowledge_point,
        stem: q.stem,
      });
    }
  }
  return {
    id: "paper-mock-01",
    title,
    subject,
    status: "draft",
    total_score: items.reduce((sum, item) => sum + item.score, 0),
    items,
    created_at: "2026-12-22T10:00:00Z",
  };
}
