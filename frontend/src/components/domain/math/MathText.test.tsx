import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { MathText } from "./MathText";

/**
 * KaTeX 公式渲染的组件测试：行内公式、独立公式、纯文本、非法公式降级、中文混排。
 */
describe("MathText（KaTeX 公式渲染）", () => {
  it("行内公式渲染成 katex 结构，中文原样保留", () => {
    const { container } = render(<MathText text="求 $x^{2}$ 的值" />);

    expect(container.querySelector(".katex")).not.toBeNull();
    expect(container.textContent).toContain("求");
    expect(container.textContent).toContain("的值");
  });

  it("同一段里可以有多处公式", () => {
    const { container } = render(<MathText text="已知 $a=1$，求 $b$ 的值" />);

    expect(container.querySelectorAll(".katex")).toHaveLength(2);
    expect(container.textContent).toContain("已知");
    expect(container.textContent).toContain("，求");
  });

  it("$$...$$ 独立成行渲染成 katex-display", () => {
    const { container } = render(<MathText text="$$\frac{1}{2}$$" />);

    expect(container.querySelector(".katex-display")).not.toBeNull();
    expect(container.querySelector(".katex")).not.toBeNull();
  });

  it("inline 属性让独立公式也按行内渲染", () => {
    const { container } = render(<MathText text="$$x$$" inline />);

    expect(container.querySelector(".katex-display")).toBeNull();
    expect(container.querySelector(".katex")).not.toBeNull();
  });

  it("纯文本原样输出，不产生任何 katex 结构", () => {
    const { container } = render(<MathText text="下列说法正确的是（多选）" />);

    expect(container.querySelector(".katex")).toBeNull();
    expect(container.textContent).toBe("下列说法正确的是（多选）");
  });

  it("非法 LaTeX 优雅降级：显示原文并给出提示，不白屏", () => {
    const { container } = render(<MathText text="坏公式 $\\frac{1}{$" />);

    expect(container.querySelector(".katex-error")).toBeNull();
    expect(container.textContent).toContain("\\frac{1}{");
    const fallback = container.querySelector("[title]");
    expect(fallback).not.toBeNull();
    expect(fallback?.getAttribute("title")).toContain("公式渲染失败");
  });

  it("用户输入不会被当成 HTML 注入", () => {
    const { container } = render(<MathText text={'<img src="x" onerror="alert(1)">' + " 求 $x$"} />);

    expect(container.querySelector("img")).toBeNull();
    expect(container.textContent).toContain("<img");
  });
});
