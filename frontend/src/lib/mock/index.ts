/**
 * 前端 mock 层：B 在后端接口就绪前照常开发。
 *
 * 规则（与 docs/plan/00-立项与分工.md §5 一致）：
 * - 开启 NEXT_PUBLIC_USE_MOCK=1 时，所有请求走本地假数据；
 * - 数据形状严格对齐 docs/api-contract.md；
 * - 后端就绪后只需把开关关掉，**组件代码零改动**。
 */

import { blocks, classMastery, health, materials, searchHits, tools } from "./seed";
import { mockCompose, mockQuestions } from "./papers";
import {
  mockDiagnoses,
  mockKnowledgeMatrix,
  mockKnowledgePoints,
  mockPlans,
} from "./knowledge";
import { findZeros, parabolaVertex, sampleCurve, substituteParams } from "./graph";
import {
  mockAssignment,
  mockAssignmentList,
  mockClassErrors,
  mockClassMastery,
  mockDetails,
  mockErrorBook,
  mockImageList,
  mockImageTask,
  mockInterventions,
  mockLevels,
  mockMastery,
  mockProfile,
  mockResult,
  mockTask,
  mockTutorSession,
  mockTutorTurn,
  mockVoices,
  masteryFor,
} from "./grading";
import type { Blueprint } from "@/lib/types";

type MockResult = { found: boolean; data?: unknown };

const NOT_FOUND: MockResult = { found: false };

export function mockGet(path: string): MockResult {
  const [base, query = ""] = path.split("?");
  const params = new URLSearchParams(query);

  if (base.startsWith("/api/v1/meta/health")) return { found: true, data: health };
  if (base.startsWith("/api/v1/meta/tools")) return { found: true, data: tools };
  if (base.startsWith("/api/v1/materials/search")) return { found: true, data: searchHits };
  if (base.startsWith("/api/v1/materials")) return { found: true, data: materials };

  // 批改域
  if (base.startsWith("/api/v1/error-book")) {
    const point = params.get("knowledge_point");
    const status = params.get("status");
    let rows = mockErrorBook;
    if (point) rows = rows.filter((row) => row.knowledge_point === point);
    if (status) rows = rows.filter((row) => row.status === status);
    return { found: true, data: rows };
  }
  if (base.startsWith("/api/v1/grading-tasks")) {
    if (base.endsWith("/result")) return { found: true, data: mockResult };
    if (base.endsWith("/details")) return { found: true, data: mockDetails };
    return { found: true, data: mockTask };
  }
  // 图片批改：/images 是列表，/images/{id} 是单个任务
  if (base.startsWith("/api/v1/grading/images")) {
    const id = base.slice("/api/v1/grading/images".length).replace(/^\//, "");
    if (id) return { found: true, data: mockImageTask(id) };
    return { found: true, data: mockImageList };
  }
  if (base === "/api/v1/assignments") {
    const classId = params.get("class_id");
    const subject = params.get("subject");
    const rows = mockAssignmentList.filter(
      (row) => (!classId || row.class_id === classId) && (!subject || row.subject === subject),
    );
    return { found: true, data: rows };
  }
  if (base.startsWith("/api/v1/assignments/")) return { found: true, data: mockAssignment };

  // 学情域
  if (base.startsWith("/api/v1/students/me/mastery")) {
    const subject = params.get("subject") ?? "数学";
    return { found: true, data: masteryFor(subject) };
  }
  if (base.startsWith("/api/v1/students/me/profile")) {
    const subject = params.get("subject") ?? "数学";
    const mastery = masteryFor(subject);
    return {
      found: true,
      data: {
        student_id: mastery.student_id,
        subject,
        strengths: mastery.items.slice(1),
        weaknesses: mastery.items.slice(0, 1),
        suggestions: mockProfile.suggestions,
      },
    };
  }
  if (base.startsWith("/api/v1/classes")) {
    if (base.endsWith("/errors")) return { found: true, data: mockClassErrors };
    if (base.endsWith("/interventions")) return { found: true, data: mockInterventions };
    return { found: true, data: mockClassMastery };
  }

  // 虚拟外教
  if (base.startsWith("/api/v1/tutor/voices")) return { found: true, data: mockVoices };
  if (base.startsWith("/api/v1/tutor/levels")) return { found: true, data: mockLevels };
  if (base.startsWith("/api/v1/tutor/sessions")) return { found: true, data: mockTutorSession };

  // 知识矩阵域
  if (base.startsWith("/api/v1/knowledge/points")) {
    return { found: true, data: mockKnowledgePoints };
  }
  if (base.startsWith("/api/v1/knowledge/graph")) {
    return {
      found: true,
      data: {
        nodes: mockKnowledgeMatrix.cells.map((cell) => ({
          id: cell.point_id,
          name: cell.name,
          dimension: cell.dimension,
          mastery: cell.mastery,
          samples: cell.samples,
          progress: cell.progress,
          level: cell.level,
        })),
        edges: mockKnowledgePoints
          .flatMap((point) => point.prereq.map((prereq) => ({ from: prereq, to: point.id })))
          .map((edge) => ({ from: edge.from, to: edge.to })),
      },
    };
  }
  if (base.startsWith("/api/v1/knowledge/class-matrix")) {
    return {
      found: true,
      data: {
        class_id: "class-01",
        subject: "数学",
        student_count: 42,
        average_mastery: 61,
        coverage: 0.56,
        weak_points: mockKnowledgeMatrix.cells
          .filter((cell) => cell.level === "weak")
          .map((cell) => ({
            knowledge_point: cell.name,
            mastery: cell.mastery ?? 0,
            samples: cell.samples,
          })),
        error_dimensions: [
          { dimension: "审题不清", count: 34 },
          { dimension: "计算失误", count: 28 },
          { dimension: "公式记错", count: 19 },
          { dimension: "思路偏差", count: 11 },
        ],
      },
    };
  }
  if (base.startsWith("/api/v1/knowledge/matrix")) {
    return { found: true, data: mockKnowledgeMatrix };
  }
  if (base.startsWith("/api/v1/knowledge/diagnoses")) {
    return { found: true, data: mockDiagnoses };
  }
  if (base.startsWith("/api/v1/knowledge/plans")) {
    const kind = params.get("kind") ?? "review";
    const plan = mockPlans[kind as keyof typeof mockPlans] ?? mockPlans.review;
    return { found: true, data: plan };
  }

  if (base.startsWith("/api/v1/questions")) {
    // 组卷页：题库列表（默认只看已审题）
    const status = params.get("status");
    const list = status ? mockQuestions.filter((q) => q.status === status) : mockQuestions;
    return { found: true, data: list };
  }
  return NOT_FOUND;
}

export function mockPost(path: string, body?: unknown): MockResult {
  const [base] = path.split("?");

  if (base.includes("/knowledge/plans")) {
    const kind = ((body as { kind?: string })?.kind ?? "review") as keyof typeof mockPlans;
    const plan = mockPlans[kind] ?? mockPlans.review;
    return { found: true, data: { ...plan, kind } };
  }

  if (base.includes("/papers/compose")) {
    const payload = (body ?? {}) as { title?: string; subject?: string; blueprint?: Blueprint };
    return {
      found: true,
      data: mockCompose(
        payload.title ?? "mock 试卷",
        payload.subject ?? "数学",
        payload.blueprint ?? { items: [], difficulty_ratio: {}, knowledge_points: [] },
      ),
    };
  }
  if (base.includes("/export")) {
    const payload = (body ?? {}) as { format?: string; include_answers?: boolean };
    const paperId = path.split("/")[3] ?? "paper-mock-01";
    const fmt = payload.format ?? "docx";
    return {
      found: true,
      data: {
        paper_id: paperId,
        format: fmt,
        filename: `${paperId}.${fmt}`,
        download_url: `/api/v1/exports/${paperId}.${fmt}`,
        include_answers: Boolean(payload.include_answers),
      },
    };
  }
  if (base.includes("/analyze")) {
    return {
      found: true,
      data: {
        id: "analysis-mock-01",
        material_id: path.split("/")[4] ?? "m-0001",
        type: "summarize",
        provider: "dev-mock",
        model: "mock-echo",
        prompt_version: "materials-summary@v1",
        tool_version: "chunker@1.0.0",
        status: "done",
        result: {
          summary: "（mock）本资料围绕二次函数的图像与性质展开，含顶点与对称轴公式。",
          knowledge_points: [
            {
              name: "二次函数的图像与性质",
              summary: "顶点式与对称轴公式的使用",
              evidence: ["对称轴公式 x = -b/(2a)，顶点坐标 (-b/(2a), (4ac-b^2)/(4a))。"],
              difficulty: "基础",
            },
          ],
          difficult_points: [],
          suggestions: [],
        },
        created_at: "2026-12-22T09:00:00Z",
      },
    };
  }
  if (base.includes("/materials/upload")) {
    return {
      found: true,
      data: {
        id: "m-mock-upload",
        title: (body as { title?: string })?.title ?? "mock 资料",
        subject: "通用",
        filename: "mock.txt",
        size: 1024,
        sha256: "0".repeat(64),
        visibility: "private",
        status: "parsed",
        created_at: new Date().toISOString(),
      },
    };
  }

  // 批改域
  if (base.includes("/grading/images")) {
    // multipart 上传：立刻返回任务 id，后台批改（与契约 §3.1 一致）
    return { found: true, data: { id: "img-mock-001", status: "queued" } };
  }
  if (base.includes("/submissions")) {
    return {
      found: true,
      data: {
        submission_id: "sub-mock-001",
        grading_task_id: mockTask.id,
        status: "done",
        progress: 100,
      },
    };
  }
  if (base.includes("/assignments")) {
    return { found: true, data: mockAssignment };
  }
  if (base.includes("/review")) {
    return { found: true, data: { ...mockResult, total_score: 12, review: { final_score: 12, comment: "过程规范", reviewer: "teacher-01", reviewed_at: new Date().toISOString() } } };
  }
  if (base.includes("/redo")) {
    return {
      found: true,
      data: {
        error: { ...mockErrorBook[0], status: "已订正", redo_count: 1 },
        redo: { id: 1, answer: "答案", correct: true, created_at: new Date().toISOString() },
      },
    };
  }

  // 学情域
  if (base.includes("/interventions")) {
    return {
      found: true,
      data: {
        ...mockInterventions[0],
        id: "int-mock-new",
        status: "confirmed",
        confirmed_at: new Date().toISOString(),
        created_at: new Date().toISOString(),
      },
    };
  }

  // 虚拟外教
  if (base.includes("/tutor/sessions") && base.endsWith("/turns")) {
    return { found: true, data: mockTutorTurn };
  }
  if (base.includes("/tutor/sessions")) {
    return { found: true, data: mockTutorSession };
  }

  if (base.includes("/tools/geometry-figure")) {
    const payload = (body ?? {}) as { kind?: string; points?: { x: number; y: number; label?: string }[] };
    const kind = payload.kind ?? "triangle";
    const pts = payload.points ?? [
      { x: 0, y: 0, label: "A" },
      { x: 4, y: 0, label: "B" },
      { x: 0, y: 3, label: "C" },
    ];
    return {
      found: true,
      data: {
        type: "geometry",
        kind,
        points: pts.map((p) => [p.x, p.y] as [number, number]),
        edges: [
          { from: 0, to: 1 },
          { from: 1, to: 2 },
          { from: 2, to: 0 },
        ],
        labels: pts.map((p) => ({ text: p.label ?? "", x: p.x, y: p.y, kind: "point" })),
        axes: { x: { min: -1, max: 5 }, y: { min: -1, max: 4 } },
        tool_version: "geometry_figure@1.0.0",
      },
    };
  }
  if (base.includes("/tools/function-graph")) {
    const payload = (body ?? {}) as {
      expr?: string;
      xmin?: number;
      xmax?: number;
      params?: { name: string; value: number }[];
    };
    const expr = payload.expr ?? "x**2 - 3*x + 2";
    const xmin = payload.xmin ?? -10;
    const xmax = payload.xmax ?? 10;
    const params = payload.params ?? [];
    // mock 也要画出真实曲线（自己写的迷你求值器，不联网、不执行用户代码）
    const evaluated = substituteParams(expr, params);
    const points = sampleCurve(evaluated, xmin, xmax, 201);
    const zeros = findZeros(points);
    const vertex = parabolaVertex(evaluated.replace(/\s/g, ""));
    const keyPoints = vertex
      ? [
          {
            type: "vertex",
            x: vertex.x,
            y: vertex.y,
            label: `顶点(${vertex.x}, ${vertex.y})`,
          },
        ]
      : [];
    const ys = points.map((p) => p[1]);
    return {
      found: true,
      data: {
        type: "function",
        expr,
        evaluated_expr: evaluated,
        domain: [xmin, xmax],
        points,
        key_points: keyPoints,
        zeros,
        axes: {
          x: { min: xmin, max: xmax },
          y: { min: ys.length ? Math.min(...ys) : -1, max: ys.length ? Math.max(...ys) : 12 },
        },
        labels: [],
        params,
        tool_version: "function_graph@1.0.0",
      },
    };
  }
  return NOT_FOUND;
}

export { blocks, classMastery };
