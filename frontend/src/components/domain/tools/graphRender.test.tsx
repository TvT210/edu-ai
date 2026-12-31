import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import type { GraphSpecOut, ParamOut } from "@/lib/types";

import { FunctionGraphView } from "./FunctionGraphView";
import { ParamSliders } from "./ParamSliders";

const SPEC: GraphSpecOut = {
  type: "function",
  expr: "x**2 - 3*x + 2",
  evaluated_expr: "x**2 - 3*x + 2",
  domain: [-10, 10],
  points: [
    [-10, 132],
    [0, 2],
    [10, 72],
  ],
  key_points: [{ type: "vertex", x: 1.5, y: -0.25, label: "顶点(1.5, -0.25)" }],
  zeros: [
    [1, 0],
    [2, 0],
  ],
  axes: { x: { min: -10, max: 10 }, y: { min: -1, max: 132 } },
  labels: [],
  params: [],
  tool_version: "function_graph@1.0.0",
};

describe("函数图 SVG 渲染", () => {
  it("按 x 区间和 y 区间把点映射到画布坐标", () => {
    const { container } = render(<FunctionGraphView spec={SPEC} />);
    const path = container.querySelector("path");
    expect(path).not.toBeNull();

    // 画布可视区：left=56 top=24 width=640 height=352
    // x=-10 → 56；x=0 → 376；x=10 → 696；y 越大越靠上
    expect(path?.getAttribute("d")).toBe("M56.00,24.00 L376.00,368.06 L696.00,182.80");
  });

  it("零点和关键点都画出来，并带上关键点文字", () => {
    const { container } = render(<FunctionGraphView spec={SPEC} />);
    // 2 个零点 + 1 个关键点
    expect(container.querySelectorAll("circle")).toHaveLength(3);
    expect(screen.getByText("顶点(1.5, -0.25)")).toBeInTheDocument();
  });

  it("没有采样点时给出提示，不画空图", () => {
    const { container } = render(
      <FunctionGraphView spec={{ ...SPEC, points: [], zeros: [] }} />,
    );
    expect(container.querySelector("path")).toBeNull();
    expect(screen.getByText("本次没有返回曲线采样点")).toBeInTheDocument();
  });
});

describe("可动参数联动", () => {
  const params: ParamOut[] = [
    { name: "a", value: 1, min: -5, max: 5, step: 1, unit: "" },
  ];

  it("拖动滑块会把新的参数值抛出去（上层据此重新取图）", () => {
    const onChange = vi.fn();
    render(<ParamSliders params={params} onChange={onChange} />);

    const slider = screen.getByLabelText("参数 a");
    fireEvent.change(slider, { target: { value: "3" } });

    expect(onChange).toHaveBeenCalledWith("a", 3);
  });

  it("没有参数时不渲染滑块", () => {
    const onChange = vi.fn();
    const { container } = render(<ParamSliders params={[]} onChange={onChange} />);
    expect(container.firstChild).toBeNull();
  });
});
