import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { GradingResultOut } from "@/lib/types";

import { GradingResultPanel } from "./GradingResultPanel";

const RESULT: GradingResultOut = {
  id: "gres-001",
  assignment_id: "assign-001",
  submission_id: "sub-001",
  task_id: "gtask-001",
  student_id: "student-01",
  subject: "数学",
  total_score: 8,
  full_score: 14,
  degraded: false,
  degrade_reason: "",
  objective: [
    {
      item_no: 1,
      stem: "二次函数 y = x^2 - 4x + 3 的对称轴是（ ）",
      answer: "A",
      student_answer: "B",
      score: 0,
      full_score: 3,
      correct: false,
      rule_id: "R-CHOICE-01",
    },
  ],
  subjective: [
    {
      item_no: 3,
      stem: "求顶点坐标与最小值。",
      reference_score: 5,
      score_range: [3.5, 6.5],
      pending_review: true,
      review: null,
    },
  ],
  review: null,
  created_at: "2026-12-30T02:20:05Z",
};

describe("GradingResultPanel", () => {
  it("客观题显示对错、得分和规则编号", () => {
    render(<GradingResultPanel result={RESULT} />);

    expect(screen.getByText("答错")).toBeInTheDocument();
    expect(screen.getByText("0 / 3 分")).toBeInTheDocument();
    expect(screen.getByText("规则 R-CHOICE-01")).toBeInTheDocument();
    expect(screen.getByText("8 / 14 分")).toBeInTheDocument();
  });

  it("主观题参考分必须标出待复核", () => {
    render(<GradingResultPanel result={RESULT} />);

    // AI 生成的参考分要带"待复核"角标
    expect(screen.getByText("AI 生成 · 待复核")).toBeInTheDocument();
    expect(screen.getByText("参考分 5 分")).toBeInTheDocument();
    expect(screen.getByText("3.5 ~ 6.5 分")).toBeInTheDocument();
    expect(
      screen.getByText("这个分数是模型给的参考分，要等老师复核才是正式成绩。"),
    ).toBeInTheDocument();
  });

  it("降级时说明本次判分降级并给出原因", () => {
    render(
      <GradingResultPanel
        result={{ ...RESULT, degraded: true, degrade_reason: "模型不可用，主观题只给降级规则分" }}
      />,
    );

    expect(screen.getByRole("alert")).toHaveTextContent("本次判分降级");
    expect(screen.getByRole("alert")).toHaveTextContent("模型不可用，主观题只给降级规则分");
  });

  it("没有明细时给出空态", () => {
    render(
      <GradingResultPanel
        result={{ ...RESULT, objective: [], subjective: [] }}
      />,
    );

    expect(screen.getByText("还没有批改明细")).toBeInTheDocument();
  });
});
