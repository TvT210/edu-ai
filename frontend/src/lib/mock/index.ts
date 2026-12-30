/**
 * 前端 mock 层：B 在后端接口就绪前照常开发。
 *
 * 规则（与 docs/plan/00-立项与分工.md §5 一致）：
 * - 开启 NEXT_PUBLIC_USE_MOCK=1 时，所有请求走本地假数据；
 * - 数据形状严格对齐 docs/api-contract.md；
 * - 后端就绪后只需把开关关掉，**组件代码零改动**。
 */

import { blocks, classMastery, errorBook, health, materials, searchHits, tools } from "./seed";
import { mockCompose, mockQuestions } from "./papers";
import type { Blueprint } from "@/lib/types";

type MockResult = { found: boolean; data?: unknown };

const NOT_FOUND: MockResult = { found: false };

export function mockGet(path: string): MockResult {
  if (path.startsWith("/api/v1/meta/health")) return { found: true, data: health };
  if (path.startsWith("/api/v1/meta/tools")) return { found: true, data: tools };
  if (path.startsWith("/api/v1/materials/search")) return { found: true, data: searchHits };
  if (path.startsWith("/api/v1/materials")) return { found: true, data: materials };
  if (path.startsWith("/api/v1/error-book")) return { found: true, data: errorBook };
  if (path.startsWith("/api/v1/classes")) return { found: true, data: classMastery };
  if (path.startsWith("/api/v1/questions")) {
    // 组卷页：题库列表（默认只看已审题）
    const status = new URLSearchParams(path.split("?")[1] ?? "").get("status");
    const list = status ? mockQuestions.filter((q) => q.status === status) : mockQuestions;
    return { found: true, data: list };
  }
  return NOT_FOUND;
}

export function mockPost(path: string, body?: unknown): MockResult {
  if (path.includes("/papers/compose")) {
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
  if (path.includes("/export")) {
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
  if (path.includes("/analyze")) {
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
  if (path.includes("/materials/upload")) {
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
  if (path.includes("/tools/function-graph")) {
    return {
      found: true,
      data: {
        type: "function",
        expr: "x**2 - 3*x + 2",
        domain: [-10, 10],
        points: [],
        key_points: [],
        zeros: [],
        axes: { x: { min: -10, max: 10 }, y: { min: -1, max: 12 } },
        labels: [],
        tool_version: "function_graph@1.0.0",
      },
    };
  }
  return NOT_FOUND;
}

export { blocks };
