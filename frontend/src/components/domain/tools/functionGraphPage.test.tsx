import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "@/lib/api";
import type { GraphSpecOut } from "@/lib/types";

import FunctionGraphPage from "../../../app/(student)/tools/function-graph/page";

vi.mock("next/navigation", () => ({ usePathname: () => "/tools/function-graph" }));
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

const SPEC: GraphSpecOut = {
  type: "function",
  expr: "a*x**2",
  evaluated_expr: "1*x**2",
  domain: [-10, 10],
  points: [
    [-10, 100],
    [0, 0],
    [10, 100],
  ],
  key_points: [],
  zeros: [[0, 0]],
  axes: { x: { min: -10, max: 10 }, y: { min: 0, max: 100 } },
  labels: [],
  params: [{ name: "a", value: 1, min: -5, max: 5, step: 1, unit: "" }],
  tool_version: "function_graph@1.0.0",
};

describe("函数图页", () => {
  const postMock = vi.mocked(api.post);

  beforeEach(() => {
    postMock.mockReset();
    postMock.mockImplementation((path) => {
      if (String(path).includes("/tools/function-graph")) return Promise.resolve(SPEC);
      if (String(path).includes("/tools/geometry-figure")) {
        return Promise.reject(new Error("本用例不关心几何图"));
      }
      return Promise.reject(new Error(`未预期的请求：${path}`));
    });
  });

  it("进页面自动画一张图，并渲染出 SVG 曲线", async () => {
    const { container } = render(<FunctionGraphPage />);

    expect(await screen.findByText("原式：")).toBeInTheDocument();
    // 外壳图标也是 SVG path，这里只取函数图本身的那一张 SVG
    expect(container.querySelector('svg[role="img"] path')?.getAttribute("d")).toBe(
      "M56.00,24.00 L376.00,376.00 L696.00,24.00",
    );
  });

  it("拖动参数 → 重新请求服务端 → 曲线重绘", async () => {
    render(<FunctionGraphPage />);

    const slider = await screen.findByLabelText("参数 a");
    fireEvent.change(slider, { target: { value: "3" } });

    await vi.waitFor(() => {
      const calls = postMock.mock.calls.filter((call) =>
        String(call[0]).includes("/tools/function-graph"),
      );
      expect(calls.length).toBeGreaterThan(1);
      const lastPayload = calls[calls.length - 1][1] as {
        params?: { name: string; value: number }[];
      };
      expect(lastPayload.params?.[0].value).toBe(3);
    });
  });

  it("表达式和参数一起发给服务端", async () => {
    render(<FunctionGraphPage />);

    await vi.waitFor(() => {
      expect(postMock).toHaveBeenCalled();
    });
    const payload = postMock.mock.calls[0][1] as { expr: string; xmin: number; xmax: number };
    expect(payload.expr).toBe("x**2 - 3*x + 2");
    expect(payload.xmin).toBe(-10);
    expect(payload.xmax).toBe(10);
  });
});
