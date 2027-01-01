import { describe, expect, it } from "vitest";

import {
  errorMessage,
  isSampleInsufficient,
  masteryLevelText,
  masteryTone,
  remainingSamples,
  toPercent,
  trendMark,
  trendText,
} from "./masteryMeta";

describe("掌握度口径", () => {
  it("比例口径与百分数口径都折算成百分数", () => {
    expect(toPercent(null)).toBeNull();
    expect(toPercent(undefined)).toBeNull();
    expect(toPercent(0.42)).toBe(42);
    expect(toPercent(61)).toBe(61);
    expect(toPercent(0)).toBe(0);
    expect(toPercent(1)).toBe(100);
  });

  it("趋势用箭头表示", () => {
    expect(trendMark("up")).toBe("↑");
    expect(trendMark("down")).toBe("↓");
    expect(trendMark("flat")).toBe("→");
    expect(trendText("up")).toContain("进步");
  });

  it("掌握度分档只做中性描述", () => {
    expect(masteryTone(85)).toBe("success");
    expect(masteryTone(65)).toBe("primary");
    expect(masteryTone(30)).toBe("warning");
    expect(masteryLevelText(85)).toContain("不错");
  });
});

describe("样本不足（60001）单独识别", () => {
  it("只有 60001 才算样本不足", () => {
    expect(isSampleInsufficient({ code: 60001 })).toBe(true);
    expect(isSampleInsufficient({ code: 10001 })).toBe(false);
    expect(isSampleInsufficient(new Error("普通报错"))).toBe(false);
    expect(isSampleInsufficient(null)).toBe(false);
  });

  it("样本不足时告诉学生还差几条", () => {
    expect(remainingSamples(2)).toBe(3);
    expect(remainingSamples(9)).toBe(0);
  });

  it("能从异常里取到可读文案", () => {
    expect(errorMessage(new Error("请求失败"), "兜底")).toBe("请求失败");
    expect(errorMessage({ message: "样本量不足" }, "兜底")).toBe("样本量不足");
    expect(errorMessage(undefined, "兜底")).toBe("兜底");
  });
});
