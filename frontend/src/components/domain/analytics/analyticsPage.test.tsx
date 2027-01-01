import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "@/lib/api";
import type { MasteryOut, ProfileOut } from "@/lib/types";

import AnalyticsPage from "../../../app/(student)/analytics/page";

vi.mock("next/navigation", () => ({ usePathname: () => "/analytics" }));
vi.mock("next/link", () => ({
  default: ({
    href,
    children,
    ...rest
  }: {
    href: string;
    children: React.ReactNode;
  }) => (
    <a href={href} {...rest}>
      {children}
    </a>
  ),
}));

vi.mock("@/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api")>();
  return { ...actual, api: { get: vi.fn(), post: vi.fn() } };
});

const MASTERY: MasteryOut = {
  student_id: "student-01",
  subject: "数学",
  sample_size: 12,
  items: [
    { knowledge_point: "二次函数", mastery: 0.42, sample_size: 6, trend: "down", recent_accuracy: 0.5 },
    { knowledge_point: "样本不足的知识点", mastery: null, sample_size: 2, trend: "flat", recent_accuracy: 0.5 },
  ],
};

const PROFILE: ProfileOut = {
  student_id: "student-01",
  subject: "数学",
  strengths: [MASTERY.items[0]],
  weaknesses: [],
  suggestions: ["多做 3 道同类题"],
};

describe("我的学情页", () => {
  const getMock = vi.mocked(api.get);

  beforeEach(() => {
    getMock.mockReset();
  });

  it("加载完成后展示掌握度、趋势和样本量", async () => {
    getMock.mockImplementation((path) => {
      if (path.includes("/mastery")) return Promise.resolve(MASTERY);
      if (path.includes("/profile")) return Promise.resolve(PROFILE);
      return Promise.reject(new Error(`未预期的请求：${path}`));
    });

    render(<AnalyticsPage />);

    // "二次函数" 同时出现在掌握度列表和画像的优势里
    expect((await screen.findAllByText("二次函数")).length).toBeGreaterThan(0);
    expect(screen.getByText("↓ 最近有点下滑")).toBeInTheDocument();
    expect(screen.getByText(/样本量 6 条/)).toBeInTheDocument();
    expect(screen.getByText("多做 3 道同类题")).toBeInTheDocument();  });

  it("掌握度为空的知识点显示样本不足，不编数字", async () => {
    getMock.mockImplementation((path) => {
      if (path.includes("/mastery")) return Promise.resolve(MASTERY);
      return Promise.resolve(PROFILE);
    });

    render(<AnalyticsPage />);

    expect(await screen.findByText(/样本不足，暂不计算掌握度/)).toBeInTheDocument();
  });

  it("样本不足（60001）单独说明，不当成普通错误", async () => {
    getMock.mockImplementation((path) => {
      if (path.includes("/mastery")) {
        return Promise.reject(
          Object.assign(new Error("样本量不足：数学 还没有足够的学习记录"), { code: 60001 }),
        );
      }
      return Promise.resolve(PROFILE);
    });

    render(<AnalyticsPage />);

    expect(await screen.findByText("样本不足，暂不计算掌握度")).toBeInTheDocument();
    // 普通错误的文案不应该出现
    expect(screen.queryByText("学情数据没取到")).not.toBeInTheDocument();
  });

  it("普通错误给出可重试的错误态", async () => {
    getMock.mockImplementation((path) => {
      if (path.includes("/mastery")) return Promise.reject(new Error("请求失败：500"));
      return Promise.resolve(PROFILE);
    });

    render(<AnalyticsPage />);

    expect(await screen.findByText("学情数据没取到")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "重试" })).toBeInTheDocument();
  });

  it("页面写明只面向本人、不做排名", async () => {
    getMock.mockImplementation((path) =>
      path.includes("/profile") ? Promise.resolve(PROFILE) : Promise.resolve(MASTERY),
    );

    render(<AnalyticsPage />);

    await screen.findAllByText("共 12 条作答");
    expect(screen.getByText(/不做班级排名，也不显示同学的分数/)).toBeInTheDocument();
  });
});
