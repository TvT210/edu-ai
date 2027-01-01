import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "@/lib/api";

import StudentKnowledgePage from "../../../app/(student)/knowledge/page";

vi.mock("next/navigation", () => ({ usePathname: () => "/knowledge" }));
vi.mock("next/link", () => ({
  default: ({
    href,
    children,
    ...rest
  }: {
    href: string;
    children: React.ReactNode;
  }) => (
    <a href={href} {...rest}>
      {children}
    </a>
  ),
}));

vi.mock("@/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api")>();
  return { ...actual, api: { get: vi.fn(), post: vi.fn() } };
});

const MATRIX = {
  student_id: "student-01",
  subject: "数学",
  cells: [
    {
      point_id: "math.coordinate.system",
      name: "平面直角坐标系",
      dimension: "几何",
      mastery: 35,
      samples: 6,
      exercised: 2,
      available: 4,
      progress: 0.5,
      level: "weak",
      tags: ["二次函数"],
      prereq: [],
    },
  ],
  summary: {
    total_points: 32,
    covered_points: 18,
    coverage: 0.56,
    coverage_percent: 56,
    weak_points: 5,
    strong_points: 6,
    average_mastery: 51.5,
  },
};

const DIAGNOSES = {
  student_id: "student-01",
  subject: "数学",
  items: [
    {
      point_id: "math.func.quadratic.moving_point",
      name: "二次函数与动点综合",
      level: "weak",
      mastery: 30,
      samples: 5,
      causes: [
        {
          cause_point_id: "math.coordinate.system",
          cause_name: "平面直角坐标系",
          reason: "坐标系理解不牢，设元与取值范围都会出错。",
          confidence: "high",
          rule_id: "DR-001",
        },
      ],
    },
  ],
};

const PLAN = {
  id: "plan-1",
  student_id: "student-01",
  subject: "数学",
  kind: "review",
  items: [
    {
      type: "review",
      title: "先补前置「平面直角坐标系」",
      reason: "它卡着二次函数与动点综合",
      point_ids: ["math.coordinate.system"],
      point_names: ["平面直角坐标系"],
      actions: ["重做 3 道基础题"],
      priority: "high",
      due_hint: "建议 2 天内",
    },
  ],
  created_at: "2027-01-01T03:00:00Z",
};

describe("我的知识矩阵页", () => {
  const getMock = vi.mocked(api.get);

  beforeEach(() => {
    getMock.mockReset();
  });

  it("展示矩阵、归因与复习计划", async () => {
    getMock.mockImplementation((path) => {
      if (path.includes("/knowledge/matrix")) return Promise.resolve(MATRIX);
      if (path.includes("/knowledge/diagnoses")) return Promise.resolve(DIAGNOSES);
      if (path.includes("/knowledge/plans")) return Promise.resolve([PLAN]);
      return Promise.reject(new Error(`未预期的请求：${path}`));
    });

    render(<StudentKnowledgePage />);

    expect(await screen.findByText("平面直角坐标系")).toBeInTheDocument();
    expect(screen.getByText("薄弱")).toBeInTheDocument();
    expect(screen.getByText(/掌握度 35%/)).toBeInTheDocument();

    // 归因卡：人话解释 + 置信度
    expect(await screen.findByText(/坐标系理解不牢/)).toBeInTheDocument();
    expect(screen.getByText("有把握")).toBeInTheDocument();

    // 计划卡：可执行动作
    expect(screen.getByText("先补前置「平面直角坐标系」")).toBeInTheDocument();
    expect(screen.getByText("重做 3 道基础题")).toBeInTheDocument();

    // 写明只面向本人
    expect(screen.getByText(/这张矩阵只给你自己看/)).toBeInTheDocument();
  });

  it("矩阵为空时给空态", async () => {
    getMock.mockImplementation((path) => {
      if (path.includes("/knowledge/matrix")) {
        return Promise.resolve({
          ...MATRIX,
          cells: [],
          summary: { ...MATRIX.summary, total_points: 0, covered_points: 0 },
        });
      }
      if (path.includes("/knowledge/diagnoses")) return Promise.resolve(DIAGNOSES);
      if (path.includes("/knowledge/plans")) return Promise.resolve([]);
      return Promise.reject(new Error(`未预期的请求：${path}`));
    });

    render(<StudentKnowledgePage />);

    expect(await screen.findByText("这个学科还没有学习记录")).toBeInTheDocument();
  });

  it("普通错误给出可重试的错误态", async () => {
    getMock.mockImplementation((path) => {
      if (path.includes("/knowledge/matrix")) {
        return Promise.reject(new Error("请求失败：500"));
      }
      if (path.includes("/knowledge/diagnoses")) return Promise.resolve(DIAGNOSES);
      if (path.includes("/knowledge/plans")) return Promise.resolve([]);
      return Promise.reject(new Error(`未预期的请求：${path}`));
    });

    render(<StudentKnowledgePage />);

    expect(await screen.findByText("知识矩阵没取到")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "重试" })).toBeInTheDocument();
  });
});
