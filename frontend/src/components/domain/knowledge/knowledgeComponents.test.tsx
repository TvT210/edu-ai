import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { DiagnosisPanel } from "./DiagnosisPanel";
import { PlanList } from "./PlanCard";
import { KnowledgeMatrixHeatmap } from "./KnowledgeMatrixHeatmap";
import type { DiagnosisItem, KnowledgeCell, PlanItem } from "./types";

const CELL: KnowledgeCell = {
  point_id: "coord",
  name: "平面直角坐标系",
  dimension: "几何",
  mastery: 35,
  samples: 6,
  exercised: 2,
  available: 4,
  progress: 0.5,
  level: "weak",
  tags: ["二次函数", "single_choice"],
  prereq: [],
};

const DIAGNOSIS: DiagnosisItem[] = [
  {
    point_id: "moving",
    name: "二次函数与动点综合",
    level: "weak",
    mastery: 40,
    samples: 6,
    causes: [
      {
        cause_point_id: "coord",
        cause_name: "平面直角坐标系",
        reason: "坐标系理解不牢，设元与取值范围都会出错。",
        confidence: "high",
        rule_id: "DR-001",
      },
    ],
  },
];

const PLAN: PlanItem = {
  type: "review",
  title: "先补前置「平面直角坐标系」",
  reason: "它卡着二次函数与动点综合",
  point_ids: ["coord"],
  point_names: ["平面直角坐标系"],
  actions: ["重做 3 道基础题", "把象限符号默写一遍"],
  priority: "high",
  due_hint: "建议 2 天内",
};

describe("知识矩阵热力图", () => {
  it("显示知识点、等级、掌握度与样本量", () => {
    render(<KnowledgeMatrixHeatmap cells={[CELL]} />);

    expect(screen.getByText("平面直角坐标系")).toBeInTheDocument();
    expect(screen.getByText("薄弱")).toBeInTheDocument();
    expect(screen.getByText(/掌握度 35%/)).toBeInTheDocument();
    expect(screen.getByText(/样本 6 条/)).toBeInTheDocument();
  });

  it("样本不足时提示还差几条，不编掌握度", () => {
    render(
      <KnowledgeMatrixHeatmap
        cells={[{ ...CELL, mastery: null, samples: 2, level: "insufficient" }]}
      />,
    );

    expect(screen.getByText("样本不足")).toBeInTheDocument();
    expect(screen.getByText(/还差 3 条作答/)).toBeInTheDocument();
    expect(screen.queryByText(/掌握度 null%/)).not.toBeInTheDocument();
  });
});

describe("归因卡", () => {
  it("展示人话解释、置信度与规则编号", () => {
    render(<DiagnosisPanel items={DIAGNOSIS} />);

    expect(
      screen.getByText("二次函数与动点综合 ← 平面直角坐标系"),
    ).toBeInTheDocument();
    expect(screen.getByText(/坐标系理解不牢/)).toBeInTheDocument();
    expect(screen.getByText("有把握")).toBeInTheDocument();
    expect(screen.getByText("规则 DR-001")).toBeInTheDocument();
  });

  it("低置信度明确提示先补样本", () => {
    render(
      <DiagnosisPanel
        items={[
          {
            ...DIAGNOSIS[0],
            causes: [
              {
                cause_point_id: "thin",
                cause_name: "分式与方程应用",
                reason: "目前只有 2 条作答，样本不足。",
                confidence: "low",
              },
            ],
          },
        ]}
      />,
    );

    expect(screen.getByText("先补样本")).toBeInTheDocument();
    expect(screen.getByText(/先把这个知识点多练几道题/)).toBeInTheDocument();
  });
});

describe("计划卡", () => {
  it("给出可执行动作、优先级与建议时限", () => {
    render(<PlanList kind="review" items={[PLAN]} />);

    expect(screen.getByText("先补前置「平面直角坐标系」")).toBeInTheDocument();
    expect(screen.getByText("重做 3 道基础题")).toBeInTheDocument();
    expect(screen.getByText("把象限符号默写一遍")).toBeInTheDocument();
    expect(screen.getByText("优先做")).toBeInTheDocument();
    expect(screen.getByText("建议 2 天内")).toBeInTheDocument();
  });

  it("没有计划时给空态而不是空白", () => {
    render(<PlanList kind="preview" items={[]} />);

    expect(screen.getByText("暂时没有预习建议")).toBeInTheDocument();
  });
});
