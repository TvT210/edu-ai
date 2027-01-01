import { fireEvent, render, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError, api } from "@/lib/api";
import { mockQuestions } from "@/lib/mock/papers";
import type { ExportOut, PaperOut } from "@/lib/types";

import PapersPage from "../../../app/papers/page";

vi.mock("next/navigation", () => ({ usePathname: () => "/papers" }));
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

const PAPER: PaperOut = {
  id: "paper-01",
  title: "期中测试卷（数学）",
  subject: "数学",
  status: "draft",
  total_score: 18,
  items: [
    {
      item_no: 1,
      question_id: "q-mock-001",
      score: 3,
      question_type: "single_choice",
      difficulty: "基础",
      knowledge_point: "一元二次方程",
      stem: "方程 x^2 - 3x + 2 = 0 的两根是（ ）",
    },
    {
      item_no: 2,
      question_id: "q-mock-003",
      score: 4,
      question_type: "fill_blank",
      difficulty: "基础",
      knowledge_point: "概率初步",
      stem: "同时抛掷两枚均匀硬币，恰好出现一正一反的概率是 ______。",
    },
  ],
  difficulty_actual: { 基础: 2 },
  difficulty_target: { 基础: 60, 提高: 30, 挑战: 10 },
  created_at: "2026-12-22T10:00:00Z",
};

const EXPORT_INFO: ExportOut = {
  paper_id: PAPER.id,
  format: "docx",
  filename: "paper-01.docx",
  download_url: "/api/v1/exports/paper-01.docx",
  include_answers: true,
};

describe("智能组卷页", () => {
  const getMock = vi.mocked(api.get);
  const postMock = vi.mocked(api.post);

  beforeEach(() => {
    getMock.mockReset();
    postMock.mockReset();
    getMock.mockResolvedValue(mockQuestions);
  });

  it("组卷成功后展示预览、分值占比与可下载的导出结果", async () => {
    postMock.mockImplementation((path) => {
      if (path.includes("/compose")) return Promise.resolve(PAPER);
      if (path.includes("/export")) return Promise.resolve(EXPORT_INFO);
      return Promise.reject(new Error(`未预期的请求：${path}`));
    });

    render(<PapersPage />);
    fireEvent.click(screen.getByRole("button", { name: "生成试卷草稿" }));

    expect(await screen.findByText("试卷预览 · 期中测试卷（数学）")).toBeInTheDocument();
    expect(screen.getByText("分值占比")).toBeInTheDocument();
    expect(screen.getByText("导出 Word（含答案）")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "导出 Word（含答案）" }));
    const download = await screen.findByRole("link", { name: "下载 paper-01.docx" });
    expect(download).toHaveAttribute("href", "/api/v1/exports/paper-01.docx");
  });

  it("配比不足时如实展示服务端缺口并给出重试", async () => {
    postMock.mockRejectedValue(new ApiError(40002, "配比不足：单选需要 2 题，题库只有 1 题"));

    render(<PapersPage />);
    fireEvent.click(screen.getByRole("button", { name: "生成试卷草稿" }));

    expect(await screen.findByText("组卷没成功")).toBeInTheDocument();
    expect(screen.getByText("配比不足：单选需要 2 题，题库只有 1 题")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "重试" })).toBeInTheDocument();
  });

  it("题库可按审题状态、题型和难度筛选", async () => {
    render(<PapersPage />);
    expect(await screen.findByText(/的两根是/)).toBeInTheDocument();
    expect(screen.getByText(/求它的顶点坐标与最小值/)).toBeInTheDocument();

    const statusGroup = screen.getByRole("group", { name: "审题状态筛选" });
    fireEvent.click(within(statusGroup).getByRole("button", { name: "待审" }));
    expect(screen.getByText(/求它的顶点坐标与最小值/)).toBeInTheDocument();
    expect(screen.queryByText(/的两根是/)).not.toBeInTheDocument();

    const difficultyGroup = screen.getByRole("group", { name: "难度筛选" });
    fireEvent.click(within(statusGroup).getByRole("button", { name: "全部" }));
    fireEvent.click(within(difficultyGroup).getByRole("button", { name: "提高" }));
    expect(screen.getByText(/的对称轴是/)).toBeInTheDocument();
    expect(screen.queryByText(/的两根是/)).not.toBeInTheDocument();
    expect(screen.queryByText(/求它的顶点坐标与最小值/)).not.toBeInTheDocument();

    const typeGroup = screen.getByRole("group", { name: "题型筛选" });
    fireEvent.click(within(difficultyGroup).getByRole("button", { name: "全部" }));
    fireEvent.click(within(typeGroup).getByRole("button", { name: "填空" }));
    expect(screen.getByText(/恰好出现一正一反的概率是/)).toBeInTheDocument();
    expect(screen.queryByText(/的两根是/)).not.toBeInTheDocument();
  });
});

