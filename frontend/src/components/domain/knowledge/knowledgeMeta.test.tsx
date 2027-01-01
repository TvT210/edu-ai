import { describe, expect, it } from "vitest";

import {
  cellLevel,
  confidenceLabel,
  flattenDiagnoses,
  groupByDimension,
  levelOf,
  normalizeClassMatrix,
  remainingSamples,
  sortPlanItems,
  summarize,
  toPercent,
} from "./knowledgeMeta";
import type { DiagnosisItem, KnowledgeCell, PlanItem } from "./types";

function cell(overrides: Partial<KnowledgeCell> = {}): KnowledgeCell {
  return {
    point_id: "p1",
    name: "知识点",
    dimension: "几何",
    mastery: 70,
    samples: 6,
    exercised: 3,
    available: 6,
    progress: 0.5,
    level: "basic",
    tags: [],
    prereq: [],
    ...overrides,
  };
}

describe("等级分档", () => {
  it("按掌握度阶梯分档：≥85 熟练 / ≥60 入门 / >0 薄弱 / 0 未开始 / null 样本不足", () => {
    expect(levelOf(90)).toBe("proficient");
    expect(levelOf(85)).toBe("proficient");
    expect(levelOf(65)).toBe("basic");
    expect(levelOf(30)).toBe("weak");
    expect(levelOf(0)).toBe("not_started");
    expect(levelOf(null)).toBe("insufficient");
  });

  it("比例口径与百分数口径都折算成百分数", () => {
    expect(toPercent(null)).toBeNull();
    expect(toPercent(0.42)).toBe(42);
    expect(toPercent(61)).toBe(61);
    expect(toPercent(0)).toBe(0);
  });

  it("单元格优先用后端给的等级，缺失时才自己算", () => {
    expect(cellLevel(cell({ level: "weak", mastery: 90 }))).toBe("weak");
    expect(cellLevel({ mastery: 90, samples: 6 } as KnowledgeCell)).toBe("proficient");
  });

  it("样本不足时告诉学生还差多少条", () => {
    expect(remainingSamples(2)).toBe(3);
    expect(remainingSamples(9)).toBe(0);
  });
});

describe("矩阵汇总", () => {
  it("算覆盖率、薄弱点数、优势点数与平均掌握度", () => {
    const cells = [
      cell({ point_id: "a", mastery: 90, samples: 6, level: "proficient" }),
      cell({ point_id: "b", mastery: 30, samples: 6, level: "weak" }),
      cell({ point_id: "c", mastery: null, samples: 2, level: "insufficient" }),
      cell({ point_id: "d", mastery: null, samples: 0, level: "insufficient" }),
    ];
    const summary = summarize(cells);

    expect(summary.total_points).toBe(4);
    expect(summary.covered_points).toBe(3);
    expect(summary.coverage).toBeCloseTo(0.75);
    expect(summary.weak_points).toBe(1);
    expect(summary.strong_points).toBe(1);
    expect(summary.average_mastery).toBe(60);
  });

  it("薄弱点数按「掌握度低且样本足」算，不按等级标签算", () => {
    // 样本不足但掌握度低 → 不算薄弱点
    const cells = [cell({ mastery: 10, samples: 2, level: "insufficient" })];
    expect(summarize(cells).weak_points).toBe(0);
  });

  it("矩阵按维度分组", () => {
    const groups = groupByDimension([
      cell({ point_id: "a", dimension: "几何" }),
      cell({ point_id: "b", dimension: "几何" }),
      cell({ point_id: "c", dimension: "函数" }),
    ]);
    expect(groups).toHaveLength(2);
    expect(groups.find((g) => g.dimension === "几何")?.cells).toHaveLength(2);
  });
});

describe("归因展示含置信度", () => {
  const items: DiagnosisItem[] = [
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
        {
          cause_point_id: "thin",
          cause_name: "分式与方程应用",
          reason: "样本不足，先补样本再判断。",
          confidence: "low",
        },
      ],
    },
  ];

  it("置信度有中文说法，低置信度提示先补样本", () => {
    expect(confidenceLabel("high")).toBe("有把握");
    expect(confidenceLabel("medium")).toBe("大概率");
    expect(confidenceLabel("low")).toBe("先补样本");
  });

  it("归因摊平后按置信度排序，高置信度在前", () => {
    const rows = flattenDiagnoses(items);
    expect(rows).toHaveLength(2);
    expect(rows[0].cause.confidence).toBe("high");
    expect(rows[1].cause.confidence).toBe("low");
  });
});

describe("计划排序", () => {
  const base: PlanItem = {
    type: "review",
    title: "复习某知识点",
    reason: "理由",
    point_ids: ["p1"],
    actions: ["重做 3 道基础题"],
    priority: "medium",
    due_hint: "建议本周内",
  };

  it("优先级高的排前面", () => {
    const sorted = sortPlanItems([
      { ...base, priority: "low", title: "低" },
      { ...base, priority: "high", title: "高" },
      { ...base, priority: "medium", title: "中" },
    ]);
    expect(sorted.map((item) => item.priority)).toEqual(["high", "medium", "low"]);
  });

  it("同优先级下前置点数多的排前面", () => {
    const sorted = sortPlanItems([
      { ...base, prereq_count: 1, title: "一个前置" },
      { ...base, prereq_count: 3, title: "三个前置" },
    ]);
    expect(sorted[0].prereq_count).toBe(3);
  });
});

describe("班级矩阵载荷归一", () => {
  it("接住顶层 summary 的完整口径", () => {
    const view = normalizeClassMatrix({
      class_id: "cls-01",
      student_count: 42,
      summary: {
        total_points: 32,
        covered_points: 18,
        coverage: 0.56,
        average_mastery: 61,
        weak_points: [
          {
            point_id: "math.coordinate.system",
            name: "平面直角坐标系",
            dimension: "几何",
            mastery: 42,
            samples: 6,
            student_count: 12,
            level: "weak",
          },
        ],
        weak_point_count: 1,
        error_total: 92,
        error_dimensions: [{ dimension: "审题不清", count: 34, percent: 37 }],
      },
    });

    expect(view.coverage).toBe(0.56);
    expect(view.averageMastery).toBe(61);
    expect(view.weakPoints[0].name).toBe("平面直角坐标系");
    expect(view.weakPoints[0].studentCount).toBe(12);
    expect(view.errorDimensions[0].percent).toBe(37);
  });

  it("也接住顶层扁平口径（演示数据）", () => {
    const view = normalizeClassMatrix({
      class_id: "class-01",
      student_count: 42,
      average_mastery: 61,
      coverage: 0.56,
      weak_points: [{ knowledge_point: "平面直角坐标系", mastery: 42, samples: 6 }],
      error_dimensions: [
        { dimension: "审题不清", count: 34 },
        { dimension: "计算失误", count: 28 },
      ],
    });

    expect(view.coverage).toBe(0.56);
    expect(view.averageMastery).toBe(61);
    expect(view.weakPoints[0].name).toBe("平面直角坐标系");
    expect(view.errorTotal).toBe(62);
    expect(view.errorDimensions[0].percent).toBeCloseTo(54.84, 1);
  });
});
