import { act, fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { FigureView } from "./FigureView";
import type { FigureComputed, FigureSpec } from "./figureMath";

const SPEC: FigureSpec = {
  kind: "coordinate",
  title: "抛物线与直线",
  axes: { x: { min: -10, max: 10 }, y: { min: -10, max: 10 } },
  functions: [
    { id: "f1", expr: "x**2 - 3*x + 2", label: "y = x^2 - 3x + 2", token: "primary" },
    { id: "f2", expr: "2*x + 1", label: "y = 2x + 1", token: "accent" },
  ],
  points: [{ id: "A", x: 1, y: 0, label: "A", token: "accent" }],
  segments: [{ id: "s1", from: [0, 0], to: [4, 0], label: "AB", token: "info" }],
  polygons: [{ id: "p1", points: [[0, 0], [4, 0], [0, 3]], token: "warning" }],
  circles: [{ id: "c1", center: [0, 0], radius: 2, token: "danger" }],
  annotations: [{ id: "a1", text: "顶点", x: 2, y: -1, anchor: "ne", token: "muted" }],
  marks: [{ id: "m1", x: 2, y: -1, kind: "right_angle", size: 0.4 }],
};

const COMPUTED: FigureComputed = {
  axes: { x: { min: -10, max: 10 }, y: { min: -10, max: 10 } },
  functions: [
    {
      id: "f1",
      expr: "x**2 - 3*x + 2",
      label: "y = x^2 - 3x + 2",
      token: "primary",
      domain: [-10, 10],
      points: [
        [-10, 132],
        [0, 2],
        [10, 72],
      ],
      zeros: [
        [1, 0],
        [2, 0],
      ],
    },
    {
      id: "f2",
      expr: "2*x + 1",
      label: "y = 2x + 1",
      token: "accent",
      domain: [-10, 10],
      points: [
        [-10, -19],
        [0, 1],
        [10, 21],
      ],
    },
  ],
  intersections: [{ x: 0.2, y: 1.4 }],
};

function fireWheel(svg: Element, deltaY: number, clientX = 380, clientY = 230) {
  const event = new Event("wheel", { bubbles: true, cancelable: true });
  Object.defineProperty(event, "deltaY", { value: deltaY });
  Object.defineProperty(event, "clientX", { value: clientX });
  Object.defineProperty(event, "clientY", { value: clientY });
  act(() => {
    svg.dispatchEvent(event);
  });
}

describe("复合图渲染", () => {
  it("坐标系、多条函数、几何对象、标注都画出来", () => {
    const { container } = render(<FigureView spec={SPEC} computed={COMPUTED} />);

    expect(container.querySelector("path.stroke-primary")).not.toBeNull();
    expect(container.querySelector("path.stroke-accent")).not.toBeNull();
    expect(container.querySelector("polygon")).not.toBeNull();
    expect(container.querySelector("ellipse")).not.toBeNull();
    expect(screen.getByText("顶点")).toBeInTheDocument();
    expect(screen.getByText("AB")).toBeInTheDocument();
    // 标题、刻度数字
    expect(screen.getByText("抛物线与直线")).toBeInTheDocument();
  });

  it("点被点击时回调坐标", () => {
    const onPointClick = vi.fn();
    const { container } = render(
      <FigureView spec={SPEC} computed={COMPUTED} onPointClick={onPointClick} />,
    );
    const dot = container.querySelector("circle.fill-accent");
    expect(dot).not.toBeNull();
    fireEvent.click(dot as Element);
    expect(onPointClick).toHaveBeenCalledWith(
      expect.objectContaining({ x: 1, y: 0 }),
    );
  });

  it("图例点击可以显示 / 隐藏某条函数", () => {
    const { container } = render(<FigureView spec={SPEC} computed={COMPUTED} />);
    expect(container.querySelector("path.stroke-accent")).not.toBeNull();

    const legendItem = screen.getByRole("button", { name: /y = 2x \+ 1/ });
    fireEvent.click(legendItem);

    expect(container.querySelector("path.stroke-accent")).toBeNull();
    expect(container.querySelector("path.stroke-primary")).not.toBeNull();

    fireEvent.click(legendItem);
    expect(container.querySelector("path.stroke-accent")).not.toBeNull();
  });

  it("滚轮以光标为中心缩放，映射随之改变", () => {
    const { container } = render(<FigureView spec={SPEC} computed={COMPUTED} />);
    const svg = container.querySelector("svg");
    expect(svg).not.toBeNull();

    const before = svg?.getAttribute("data-view-x-min");
    const pathBefore = container.querySelector("path.stroke-primary")?.getAttribute("d");

    fireWheel(svg as Element, -100);

    const after = svg?.getAttribute("data-view-x-min");
    expect(Number(after)).toBeGreaterThan(Number(before));
    expect(
      container.querySelector("path.stroke-primary")?.getAttribute("d"),
    ).not.toBe(pathBefore);
  });

  it("悬停能读出光标位置的坐标", () => {
    const { container } = render(<FigureView spec={SPEC} computed={COMPUTED} />);
    const svg = container.querySelector("svg");
    expect(screen.getByTestId("figure-cursor")).toHaveTextContent("把鼠标移到图上");

    fireEvent.mouseMove(svg as Element, { clientX: 400, clientY: 200 });

    expect(screen.getByTestId("figure-cursor")).toHaveTextContent("x = ");
    expect(screen.getByTestId("figure-cursor")).toHaveTextContent("y = ");
  });

  it("适应窗口与复位按钮能改变视窗", () => {
    const { container } = render(<FigureView spec={SPEC} computed={COMPUTED} />);
    const svg = container.querySelector("svg");
    expect(svg?.getAttribute("data-view-x-min")).toBe("-10");

    fireEvent.click(screen.getByRole("button", { name: /适应窗口/ }));
    const fitted = Number(svg?.getAttribute("data-view-x-min"));
    const fittedMax = Number(svg?.getAttribute("data-view-x-max"));
    expect(fitted).not.toBe(-10);
    expect(fittedMax - fitted).toBeGreaterThan(20);

    fireEvent.click(screen.getByRole("button", { name: /复位/ }));
    expect(svg?.getAttribute("data-view-x-min")).toBe("-10");
    expect(svg?.getAttribute("data-view-x-max")).toBe("10");
  });
});

describe("可动参数联动", () => {
  const PARAM_SPEC: FigureSpec = {
    kind: "coordinate",
    axes: { x: { min: -5, max: 5 }, y: { min: -5, max: 20 } },
    functions: [
      {
        id: "f1",
        expr: "a*x**2",
        label: "y = a x^2",
        token: "primary",
        domain: [-5, 5],
        params: [{ name: "a", value: 1, min: 0.5, max: 3, step: 0.5, label: "a" }],
      },
    ],
  };

  it("拖动参数滑块后曲线重绘，并通知上层", () => {
    const onParamsChange = vi.fn();
    const { container } = render(
      <FigureView spec={PARAM_SPEC} onParamsChange={onParamsChange} />,
    );
    const pathBefore = container.querySelector("path.stroke-primary")?.getAttribute("d");

    const slider = screen.getByLabelText("a");
    fireEvent.change(slider, { target: { value: "3" } });

    expect(onParamsChange).toHaveBeenCalled();
    expect(onParamsChange.mock.calls[0][0][0]).toEqual(
      expect.objectContaining({ name: "a", value: 3 }),
    );
    expect(
      container.querySelector("path.stroke-primary")?.getAttribute("d"),
    ).not.toBe(pathBefore);
  });

  it("没有参数时不渲染滑块", () => {
    render(<FigureView spec={SPEC} computed={COMPUTED} />);
    expect(screen.queryByTestId("figure-params")).toBeNull();
  });
});
