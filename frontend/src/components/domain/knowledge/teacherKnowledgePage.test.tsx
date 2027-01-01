import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "@/lib/api";

import TeacherKnowledgePage from "../../../app/(teacher)/classes/knowledge/page";

vi.mock("next/navigation", () => ({ usePathname: () => "/classes/knowledge" }));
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

const CLASS_MATRIX = {
  class_id: "class-01",
  subject: "数学",
  student_count: 42,
  summary: {
    total_points: 32,
    covered_points: 18,
    coverage: 0.56,
    average_mastery: 61,
    weak_points: [
      {
        point_id: "math.coordinate.system",
        name: "平面直角坐标系",
        dimension: "几何",
        mastery: 42,
        samples: 6,
        student_count: 12,
        level: "weak",
      },
    ],
    weak_point_count: 1,
    error_total: 92,
    error_dimensions: [
      { dimension: "审题不清", count: 34, percent: 37 },
      { dimension: "计算失误", count: 28, percent: 30.4 },
    ],
  },
};

describe("班级知识矩阵页", () => {
  const getMock = vi.mocked(api.get);

  beforeEach(() => {
    getMock.mockReset();
  });

  it("只展示班级整体：覆盖率、平均掌握度、薄弱知识点、错因分布", async () => {
    getMock.mockResolvedValue(CLASS_MATRIX);

    render(<TeacherKnowledgePage />);

    expect(await screen.findByText("知识点覆盖率")).toBeInTheDocument();
    expect(screen.getByText("班级平均掌握度")).toBeInTheDocument();
    expect(screen.getByText("平面直角坐标系")).toBeInTheDocument();
    expect(screen.getByText("审题不清")).toBeInTheDocument();
    expect(screen.getByText("计算失误")).toBeInTheDocument();
  });

  it("写明不做排名、不展示学生个人分数", async () => {
    getMock.mockResolvedValue(CLASS_MATRIX);

    render(<TeacherKnowledgePage />);

    expect(
      await screen.findByText(/不提供班级排名，也不展示学生个人分数列表/),
    ).toBeInTheDocument();
    expect(screen.getByText("把上面的薄弱点变成讲评安排")).toBeInTheDocument();
  });

  it("出错时给出可重试的错误态", async () => {
    getMock.mockRejectedValue(new Error("请求失败：500"));

    render(<TeacherKnowledgePage />);

    expect(await screen.findByText("班级矩阵没取到")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "重试" })).toBeInTheDocument();
  });
});
