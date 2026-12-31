import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "@/lib/api";
import type { InterventionOut } from "@/lib/types";

import ClassesPage from "../../../app/(teacher)/classes/page";

vi.mock("next/navigation", () => ({ usePathname: () => "/classes" }));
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

const MASTERY = {
  class_id: "class-01",
  subject: "数学",
  student_count: 42,
  average_mastery: 0.61,
  weak_points: [{ knowledge_point: "二次函数的图像与性质", mastery: 0.42, samples: 68 }],
};

const ERRORS = {
  class_id: "class-01",
  subject: "数学",
  total: 128,
  dimensions: [{ dimension: "公式记错", count: 46 }],
};

const INTERVENTIONS: InterventionOut[] = [
  {
    id: "int-01",
    class_id: "class-01",
    student_id: "",
    knowledge_point: "二次函数的图像与性质",
    suggestion: "布置 5 道顶点坐标专项练习",
    source: "rule",
    status: "confirmed",
    confirmed_by: "teacher-01",
    confirmed_at: "2026-12-30T09:00:00Z",
    created_at: "2026-12-30T09:00:00Z",
  },
];

describe("班级看板页", () => {
  const getMock = vi.mocked(api.get);
  const postMock = vi.mocked(api.post);

  beforeEach(() => {
    getMock.mockReset();
    postMock.mockReset();

    getMock.mockImplementation((path) => {
      if (path.includes("/mastery")) return Promise.resolve(MASTERY);
      if (path.includes("/errors")) return Promise.resolve(ERRORS);
      if (path.includes("/interventions")) return Promise.resolve(INTERVENTIONS);
      return Promise.reject(new Error(`未预期的请求：${path}`));
    });

    postMock.mockImplementation(() =>
      Promise.resolve({
        ...INTERVENTIONS[0],
        id: "int-02",
        suggestion: "下节课讲评",
      }),
    );
  });

  it("展示班级平均、薄弱知识点和错因分布", async () => {
    render(<ClassesPage />);

    // 知识点同时出现在薄弱表格、干预列表和表单里
    expect((await screen.findAllByText("二次函数的图像与性质")).length).toBeGreaterThan(0);
    expect(screen.getByText("公式记错")).toBeInTheDocument();
    expect(screen.getByText("42%")).toBeInTheDocument();
    expect(screen.getByText("68 条")).toBeInTheDocument();
  });

  it("页面写明不做排名、不展示学生个人分数", async () => {
    render(<ClassesPage />);

    expect(await screen.findByText(/不提供班级排名，也不展示学生个人分数列表/)).toBeInTheDocument();
  });

  it("新建干预建议要带上确认人，写入即确认", async () => {
    render(<ClassesPage />);

    await screen.findAllByText("二次函数的图像与性质");

    fireEvent.change(screen.getByPlaceholderText("例如：布置 5 道顶点坐标专项练习，下节课集中讲评"), {
      target: { value: "下节课讲评" },
    });
    fireEvent.change(screen.getByPlaceholderText("例如：王老师"), { target: { value: "王老师" } });
    fireEvent.click(screen.getByRole("button", { name: "确认并下发建议" }));

    await vi.waitFor(() => {
      expect(postMock).toHaveBeenCalled();
    });
    const [path, payload] = postMock.mock.calls[0];
    expect(String(path)).toContain("/api/v1/classes/class-01/interventions");
    expect(payload).toMatchObject({
      knowledge_point: "二次函数的图像与性质",
      suggestion: "下节课讲评",
      confirmed_by: "王老师",
    });
  });

  it("已下发的建议要把确认人显示出来", async () => {
    render(<ClassesPage />);

    expect(await screen.findByText(/确认人：teacher-01/)).toBeInTheDocument();
  });
});
