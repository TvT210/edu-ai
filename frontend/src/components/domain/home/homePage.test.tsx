import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "@/lib/api";

import HomePage from "../../../app/page";

vi.mock("next/navigation", () => ({ usePathname: () => "/" }));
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

describe("学习台首页", () => {
  const getMock = vi.mocked(api.get);

  beforeEach(() => {
    window.localStorage.clear();
    getMock.mockReset();
    getMock.mockImplementation((path) => {
      if (path.includes("/meta/health")) {
        return Promise.resolve({
          app: "edu-ai",
          status: "up",
          providers: ["dev-mock"],
          default_provider: "dev-mock",
          tools: [],
        });
      }
      return Promise.reject(new Error(`未预期的请求：${path}`));
    });
  });

  it("展示今日目标、四项统计与功能入口，并标明演示数据", async () => {
    render(<HomePage />);

    expect(screen.getByText("今日学习")).toBeInTheDocument();
    expect(screen.getAllByText("演示数据").length).toBeGreaterThan(0);
    expect(screen.getByText("学习时长")).toBeInTheDocument();
    expect(screen.getByText("连续打卡")).toBeInTheDocument();
    expect(screen.getByText("待订正")).toBeInTheDocument();
    expect(screen.getByText("综合掌握")).toBeInTheDocument();
    expect(await screen.findByText(/后端在线/)).toBeInTheDocument();

    const hrefs = screen.getAllByRole("link").map((link) => link.getAttribute("href"));
    expect(hrefs).toContain("/materials");
    expect(hrefs).toContain("/assignments");
    expect(hrefs).toContain("/error-book");
    expect(hrefs).toContain("/papers");
    expect(hrefs).toContain("/tools/function-graph");
    expect(hrefs).toContain("/tutor");
    expect(hrefs).toContain("/analytics");
  });

  it("学生视角不显示班级看板，教师视角才显示", async () => {
    const { unmount } = render(<HomePage />);
    await screen.findByText(/后端在线/);
    expect(screen.queryByRole("link", { name: /班级看板/ })).not.toBeInTheDocument();
    unmount();

    window.localStorage.setItem(
      "edu-ai.session",
      JSON.stringify({ userId: "teacher-01", name: "老师", role: "teacher" }),
    );
    render(<HomePage />);
    await screen.findByText(/后端在线/);
    expect(screen.getAllByRole("link", { name: /班级看板/ }).length).toBeGreaterThan(0);
  });

  it("勾选今日任务后完成数与目标环同步更新", async () => {
    render(<HomePage />);
    await screen.findByText(/后端在线/);

    expect(screen.getByText("1/4 已完成")).toBeInTheDocument();
    fireEvent.click(screen.getAllByRole("button", { name: "标记为已完成" })[0]);
    expect(screen.getByText("2/4 已完成")).toBeInTheDocument();
  });
});
