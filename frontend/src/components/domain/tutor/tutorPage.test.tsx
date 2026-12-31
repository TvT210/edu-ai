import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "@/lib/api";
import type { TutorLevelOut, TutorSessionOut, TutorTurnOut, VoiceOut } from "@/lib/types";

import TutorPage from "../../../app/(student)/tutor/page";

vi.mock("next/navigation", () => ({ usePathname: () => "/tutor" }));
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

const VOICES: VoiceOut[] = [
  {
    voice_id: "voice-female-01",
    name: "Emma",
    gender: "female",
    speed: 1,
    pitch: 1,
    levels: ["basic"],
    description: "标准美式女声",
  },
  {
    voice_id: "voice-clone-01",
    name: "我的声音",
    gender: "female",
    speed: 1,
    pitch: 1,
    levels: ["basic"],
    description: "克隆音色",
    cloned: true,
    status: "ready",
  },
];

const LEVELS: TutorLevelOut[] = [
  { level: "basic", name: "入门", max_sentence_words: 12, strictness: "宽松", topics: ["自我介绍", "家庭"] },
  { level: "gaokao", name: "高考", max_sentence_words: 25, strictness: "严格", topics: ["社会议题"] },
];

const SESSION: TutorSessionOut = {
  id: "tsess-01",
  level: "basic",
  level_name: "入门",
  voice_id: "voice-female-01",
  topic: "自我介绍",
  topic_index: 0,
  topics: ["自我介绍", "家庭"],
  turns_count: 0,
  max_turns: 20,
  status: "active",
};

const TURN: TutorTurnOut = {
  session_id: "tsess-01",
  turn_idx: 1,
  reply: "Nice to meet you!",
  follow_up: "What is your name?",
  corrections: [
    {
      original: "I go to school by bike every days.",
      corrected: "I go to school by bike every day.",
      error_type: "grammar",
      severity: "must",
      note: "every day 不加 s",
    },
  ],
  topic: "自我介绍",
  topic_index: 0,
  level: "basic",
  voice_id: "voice-female-01",
  audio_ref: null,
  degraded: false,
  degrade_reason: "",
  guard: "",
  encourage: "开口就是进步！",
  tts_tool_version: "tts@1.0.0",
};

describe("虚拟外教页", () => {
  const getMock = vi.mocked(api.get);
  const postMock = vi.mocked(api.post);

  beforeEach(() => {
    getMock.mockReset();
    postMock.mockReset();

    getMock.mockImplementation((path) => {
      if (path.includes("/tutor/voices")) return Promise.resolve(VOICES);
      if (path.includes("/tutor/levels")) return Promise.resolve(LEVELS);
      return Promise.reject(new Error(`未预期的请求：${path}`));
    });

    postMock.mockImplementation((path) => {
      if (path.endsWith("/turns")) return Promise.resolve(TURN);
      if (path.endsWith("/voice")) return Promise.resolve(SESSION);
      if (path.endsWith("/level")) return Promise.resolve(SESSION);
      return Promise.resolve(SESSION);
    });
  });

  it("没开始会话时给出空态提示", async () => {
    render(<TutorPage />);

    expect(await screen.findByText("还没开始会话")).toBeInTheDocument();
  });

  it("开始会话后显示当前难度、音色和话题进度", async () => {
    render(<TutorPage />);

    fireEvent.click(await screen.findByRole("button", { name: "开始会话" }));

    expect(await screen.findByText("当前会话")).toBeInTheDocument();
    expect(screen.getByText("入门")).toBeInTheDocument();
    // "Emma" 同时出现在音色下拉和会话徽标里
    expect(screen.getAllByText("Emma").length).toBeGreaterThan(0);
    expect(screen.getByText("自我介绍")).toBeInTheDocument();
  });

  it("发一轮对话后展示回复、追问和纠错", async () => {
    render(<TutorPage />);

    fireEvent.click(await screen.findByRole("button", { name: "开始会话" }));
    await screen.findByText("当前会话");

    fireEvent.change(screen.getByPlaceholderText("用英语写一句（不超过 400 字）"), {
      target: { value: "Hello!" },
    });
    fireEvent.click(screen.getByRole("button", { name: "发送" }));

    expect(await screen.findByText(/Nice to meet you/)).toBeInTheDocument();
    expect(screen.getByText(/What is your name\?/)).toBeInTheDocument();
    expect(screen.getByText("必须改")).toBeInTheDocument();
  });

  it("切换音色和难度都调用服务端接口（即时生效）", async () => {
    render(<TutorPage />);

    fireEvent.click(await screen.findByRole("button", { name: "开始会话" }));
    await screen.findByText("当前会话");

    fireEvent.change(screen.getByDisplayValue("Emma"), { target: { value: "voice-clone-01" } });
    await vi.waitFor(() => {
      expect(
        postMock.mock.calls.some((call) => String(call[0]).endsWith("/voice")),
      ).toBe(true);
    });

    fireEvent.change(screen.getByDisplayValue("入门（宽松）"), { target: { value: "gaokao" } });
    await vi.waitFor(() => {
      expect(
        postMock.mock.calls.some((call) => String(call[0]).endsWith("/level")),
      ).toBe(true);
    });
  });

  it("克隆音色要标出来，让学生知道这不是真人外教", async () => {
    render(<TutorPage />);

    const select = await screen.findByDisplayValue("Emma");
    fireEvent.change(select, { target: { value: "voice-clone-01" } });

    expect(await screen.findByText(/克隆音色，不是真人外教/)).toBeInTheDocument();
    expect(screen.getByRole("option", { name: /我的声音（克隆音色）/ })).toBeInTheDocument();
  });
});
