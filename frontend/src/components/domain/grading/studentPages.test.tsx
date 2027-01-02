import { render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("next/navigation", () => ({ usePathname: () => "/x" }));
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

/**
 * 三个学生端页面的冒烟用例（mock 模式）。
 *
 * 目的：保证页面在 mock 数据下能真正渲染出内容——
 * 后端就绪后把开关关掉即可，组件代码不用改。
 * 注意用动态 import：USE_MOCK 在模块加载时读取，必须先 stub 环境变量。
 */
describe("页面冒烟（mock 模式）", () => {
  beforeEach(() => {
    vi.resetModules();
    vi.stubEnv("NEXT_PUBLIC_USE_MOCK", "1");
  });

  it("资料页能渲染列表", async () => {
    const { default: MaterialsPage } = await import("../../../app/(student)/materials/page");
    render(<MaterialsPage />);
    await waitFor(() => {
      expect(screen.getByText("二次函数笔记（必修）")).toBeInTheDocument();
    });
  }, 60000);

  it("错题本能渲染错题列表", async () => {
    const { default: ErrorBookPage } = await import("../../../app/(student)/error-book/page");
    render(<ErrorBookPage />);
    await waitFor(() => {
      expect(screen.getByText(/求顶点坐标与最小值/)).toBeInTheDocument();
    });
  }, 60000);

  it("作业页能渲染作答表单", async () => {
    const { default: AssignmentsPage } = await import("../../../app/(student)/assignments/page");
    render(<AssignmentsPage />);
    await waitFor(() => {
      expect(screen.getByText("第一章检测（数学）")).toBeInTheDocument();
    });
    expect(screen.getByText("提交并批改")).toBeInTheDocument();
    expect(screen.getByLabelText("作业列表")).toBeInTheDocument();
    expect(screen.getByText(/共 2 份作业/)).toBeInTheDocument();
  }, 60000);
});

