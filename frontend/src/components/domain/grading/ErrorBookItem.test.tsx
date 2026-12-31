import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import type { ErrorBookItemOut } from "@/lib/types";

import { ErrorBookItem } from "./ErrorBookItem";

const ITEM: ErrorBookItemOut = {
  id: "err-001",
  student_id: "student-01",
  subject: "数学",
  knowledge_point: "二次函数的图像与性质",
  question: "已知二次函数 y = x^2 - 4x + 3，求顶点坐标与最小值。",
  answer: "(2, -1)；最小值 -1",
  source: "第一章检测 / 第 3 题",
  wrong_reason: "顶点坐标代入公式时符号写错",
  difficulty: "基础",
  status: "待订正",
  redo_count: 0,
  created_at: "2026-12-30T02:20:05Z",
};

describe("ErrorBookItem", () => {
  it("展开后可以填答案并重做", async () => {
    const onRedo = vi.fn(async () => ({ correct: true }));
    render(<ErrorBookItem item={ITEM} onRedo={onRedo} />);

    expect(screen.getByText("待订正")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "我要重做" }));

    const input = screen.getByLabelText("重做答案");
    fireEvent.change(input, { target: { value: "(2, -1)" } });
    fireEvent.click(screen.getByRole("button", { name: "提交重做" }));

    await waitFor(() => {
      expect(onRedo).toHaveBeenCalledWith("err-001", "(2, -1)");
    });
    await waitFor(() => {
      expect(screen.getByText("已订正，这道题过了。")).toBeInTheDocument();
    });
    expect(screen.getByText("已订正")).toBeInTheDocument();
  });

  it("答错时状态变成订正中并提示再想想", async () => {
    const onRedo = vi.fn(async () => ({ correct: false }));
    render(<ErrorBookItem item={ITEM} onRedo={onRedo} />);

    fireEvent.click(screen.getByRole("button", { name: "我要重做" }));
    fireEvent.change(screen.getByLabelText("重做答案"), { target: { value: "(1, 2)" } });
    fireEvent.click(screen.getByRole("button", { name: "提交重做" }));

    await waitFor(() => {
      expect(screen.getByText("再想想，对照答案看看差在哪。")).toBeInTheDocument();
    });
    expect(screen.getByText("订正中")).toBeInTheDocument();
  });

  it("重做失败时提示而不是静默失败", async () => {
    const onRedo = vi.fn(async () => {
      throw new Error("网络不好");
    });
    render(<ErrorBookItem item={ITEM} onRedo={onRedo} />);

    fireEvent.click(screen.getByRole("button", { name: "我要重做" }));
    fireEvent.change(screen.getByLabelText("重做答案"), { target: { value: "(2, -1)" } });
    fireEvent.click(screen.getByRole("button", { name: "提交重做" }));

    await waitFor(() => {
      expect(screen.getByText("这次没提交上，稍后再试一次。")).toBeInTheDocument();
    });
  });
});
