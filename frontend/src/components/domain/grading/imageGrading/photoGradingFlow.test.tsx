import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeAll, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("next/navigation", () => ({ usePathname: () => "/assignments/photo" }));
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

beforeAll(() => {
  Object.defineProperty(URL, "createObjectURL", {
    writable: true,
    value: vi.fn(() => "blob:mock-photo"),
  });
  Object.defineProperty(URL, "revokeObjectURL", { writable: true, value: vi.fn() });
});

/**
 * 图片批改页的整条链路（mock 模式）。
 *
 * 目的：后端就绪前，页面必须能自己跑通「上传 → 等待 → 出结果」，
 * 靠的是 mock 分支与组件零改动（见 docs/api-contract.md §3.1）。
 * 注意用动态 import：USE_MOCK 在模块加载时读取，必须先 stub 环境变量。
 */
describe("图片批改页（mock 模式）", () => {
  beforeEach(() => {
    vi.resetModules();
    vi.stubEnv("NEXT_PUBLIC_USE_MOCK", "1");
  });

  it("上传照片后能拿到总分、逐题讲解和举一反三", async () => {
    const { default: PhotoGradingPage } = await import(
      "../../../../app/(student)/assignments/photo/page"
    );
    render(<PhotoGradingPage />);

    expect(screen.getByText("还没有选择图片")).toBeInTheDocument();

    const input = document.querySelector('input[type="file"]') as HTMLInputElement;
    const file = new File(["x"], "homework.png", { type: "image/png" });
    fireEvent.change(input, { target: { files: [file] } });
    fireEvent.click(screen.getByRole("button", { name: "开始批改" }));

    await waitFor(
      () => {
        expect(screen.getByText("本次成绩")).toBeInTheDocument();
      },
      { timeout: 15000 },
    );

    expect(screen.getByText("逐题讲解")).toBeInTheDocument();
    expect(screen.getByText("整体评语")).toBeInTheDocument();
    expect(screen.getByText("举一反三")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "再拍一张" })).toBeInTheDocument();
  }, 25000);
});
