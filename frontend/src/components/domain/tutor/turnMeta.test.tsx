import { describe, expect, it } from "vitest";

import {
  degradedMeta,
  errorTypeMeta,
  guardMeta,
  levelLabel,
  severityMeta,
  strictnessLabel,
  voiceSelectable,
  voiceStatusMeta,
} from "./turnMeta";

describe("纠错展示口径", () => {
  it("严重程度分成三档，语气递进", () => {
    expect(severityMeta("must")).toEqual({ label: "必须改", tone: "danger" });
    expect(severityMeta("suggest")).toEqual({ label: "建议改", tone: "warning" });
    expect(severityMeta("minor")).toEqual({ label: "小提示", tone: "neutral" });
  });

  it("错误类型给出中文名", () => {
    expect(errorTypeMeta("grammar")).toBe("语法");
    expect(errorTypeMeta("vocabulary")).toBe("词汇");
    expect(errorTypeMeta("word_order")).toBe("语序");
    expect(errorTypeMeta("pronunciation")).toBe("发音");
  });
});

describe("难度与音色展示口径", () => {
  it("难度档位有中文名", () => {
    expect(levelLabel("basic")).toBe("入门");
    expect(levelLabel("zhongkao")).toBe("中考");
    expect(levelLabel("gaokao")).toBe("高考");
    expect(levelLabel("custom")).toBe("custom");
  });

  it("纠错严格程度统一显示中文", () => {
    expect(strictnessLabel("lenient")).toBe("宽松");
    expect(strictnessLabel("normal")).toBe("适中");
    expect(strictnessLabel("strict")).toBe("严格");
    expect(strictnessLabel("宽松")).toBe("宽松");
  });

  it("克隆音色要标出来，没就绪时不能选", () => {
    expect(voiceStatusMeta("ready")?.label).toContain("克隆音色");
    expect(voiceStatusMeta(undefined)).toBeNull();
    expect(voiceSelectable(true, "ready")).toBe(true);
    expect(voiceSelectable(true, "pending")).toBe(false);
    expect(voiceSelectable(true, "failed")).toBe(false);
    expect(voiceSelectable(false)).toBe(true);
  });
});

describe("边界守卫与降级提示", () => {
  it("guard 为空就没有转交提示", () => {
    expect(guardMeta("")).toBeNull();
    expect(guardMeta("   ")).toBeNull();
  });

  it("学科问题被转交时要单独讲清楚", () => {
    const meta = guardMeta("subject_question");
    expect(meta?.title).toContain("转交");
    expect(meta?.description.length).toBeGreaterThan(0);
  });

  it("降级时给出原因，没有原因也有兜底说明", () => {
    expect(degradedMeta("模型不可用").description).toBe("模型不可用");
    expect(degradedMeta("").description.length).toBeGreaterThan(0);
  });
});
