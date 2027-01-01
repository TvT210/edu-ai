import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { ImageGradingResultOut } from "@/lib/types";

import { ImageGradingResultCard } from "./ImageGradingResultCard";

const RESULT: ImageGradingResultOut = {
  total_score: 6,
  full_score: 10,
  score_rate: 60,
  questions: [
    {
      item_no: 1,
      stem: "求二次函数 $y = x^{2} - 4x + 3$ 的最小值。",
      knowledge_point: "二次函数的图像与性质",
      answer: "最小值是 $-1$",
      student_answer: "最小值是 $1$",
      score: 1,
      full_score: 5,
      correct: false,
      analysis: "思路：先配方成 $y = (x-2)^{2} - 1$。\n易错点：符号写反了。",
      error_type: "计算失误",
    },
  ],
  summary: "第 1 题的配方思路没问题，但结论的符号写反了。",
  suggestions: ["先重做 3 道分数混合运算的基础题"],
  practice: [
    { title: "变式一：把常数项换成 8，再求一次最小值。", hint: "提示：还是先配方。" },
  ],
  degraded: false,
  ai_provider: "minimax",
  ai_model: "MiniMax-M4",
  degrade_reason: "",
  recognition_warning: "图片识别可能有误，请对照原图核对题目与你的作答。",
};

describe("ImageGradingResultCard", () => {
  it("显示总分、得分率与判分模型", () => {
    render(<ImageGradingResultCard result={RESULT} />);

    expect(screen.getByText("6")).toBeInTheDocument();
    expect(screen.getByText("/ 10 分")).toBeInTheDocument();
    expect(screen.getByText(/得分率 60%/)).toBeInTheDocument();
    expect(screen.getByText("AI 判分 · MiniMax-M4")).toBeInTheDocument();
  });

  it("逐题渲染题干、答案、讲解与错因", () => {
    render(<ImageGradingResultCard result={RESULT} />);

    expect(screen.getByText("第 1 题")).toBeInTheDocument();
    expect(screen.getByText("二次函数的图像与性质")).toBeInTheDocument();
    expect(screen.getByText("答错")).toBeInTheDocument();
    expect(screen.getByText("1 / 5 分")).toBeInTheDocument();

    expect(screen.getByText("题目")).toBeInTheDocument();
    expect(screen.getByText("标准答案")).toBeInTheDocument();
    expect(screen.getByText("你的作答")).toBeInTheDocument();

    // 讲解要拆成带小标题的段落，而不是一行灰字
    expect(screen.getByText("讲解")).toBeInTheDocument();
    expect(screen.getByText("思路")).toBeInTheDocument();
    expect(screen.getByText("易错点")).toBeInTheDocument();

    expect(screen.getByText("错因")).toBeInTheDocument();
    expect(screen.getByText("计算失误")).toBeInTheDocument();
  });

  it("展示识别提醒与降级提示", () => {
    const { unmount } = render(<ImageGradingResultCard result={RESULT} />);
    expect(
      screen.getByText("图片识别可能有误，请对照原图核对题目与你的作答。"),
    ).toBeInTheDocument();
    unmount();

    render(
      <ImageGradingResultCard
        result={{ ...RESULT, degraded: true, degrade_reason: "模型不可用，已改用规则判分" }}
      />,
    );
    expect(screen.getByText("这次没走 AI 判分，用的是规则兜底")).toBeInTheDocument();
    expect(screen.getByText("模型不可用，已改用规则判分")).toBeInTheDocument();
  });

  it("没有举一反三时整块不渲染", () => {
    render(<ImageGradingResultCard result={{ ...RESULT, practice: [] }} />);

    expect(screen.queryByText("举一反三")).not.toBeInTheDocument();
    // 其他板块照常显示
    expect(screen.getByText("整体评语")).toBeInTheDocument();
    expect(screen.getByText("下一步怎么练")).toBeInTheDocument();
  });

  it("有举一反三时显示题目与提示", () => {
    render(<ImageGradingResultCard result={RESULT} />);

    expect(screen.getByText("举一反三")).toBeInTheDocument();
    expect(screen.getByText("变式一：把常数项换成 8，再求一次最小值。")).toBeInTheDocument();
    expect(screen.getByText("提示：还是先配方。")).toBeInTheDocument();
  });
});
