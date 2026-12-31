import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { TutorTurnOut } from "@/lib/types";

import { TutorTurnCard } from "./TutorTurnCard";

const BASE_TURN: TutorTurnOut = {
  session_id: "tsess-01",
  turn_idx: 1,
  reply: "Nice to meet you! Tell me about your school day.",
  follow_up: "What subject do you like most?",
  corrections: [
    {
      original: "I go to school by bike every days.",
      corrected: "I go to school by bike every day.",
      error_type: "grammar",
      severity: "must",
      note: "every day 是固定搭配，不加 s",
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

describe("外教一轮对话的渲染", () => {
  it("回复、追问和鼓励都要显示出来", () => {
    render(<TutorTurnCard turn={BASE_TURN} input="Hello, I am Li Ming." />);

    expect(screen.getByText(/Nice to meet you/)).toBeInTheDocument();
    expect(screen.getByText(/What subject do you like most\?/)).toBeInTheDocument();
    expect(screen.getByText("开口就是进步！")).toBeInTheDocument();
  });

  it("纠错按严重程度展示，改前改后都能看到", () => {
    render(<TutorTurnCard turn={BASE_TURN} input="Hello, I am Li Ming." />);

    expect(screen.getByText("必须改")).toBeInTheDocument();
    expect(screen.getByText("语法")).toBeInTheDocument();
    expect(screen.getByText(/every day 是固定搭配/)).toBeInTheDocument();
    expect(screen.getByText("I go to school by bike every days.")).toBeInTheDocument();
    expect(screen.getByText("I go to school by bike every day.")).toBeInTheDocument();
  });

  it("学科问题被转交时要单独说明，不能当成正常回复", () => {
    render(
      <TutorTurnCard
        turn={{
          ...BASE_TURN,
          reply: "",
          follow_up: "",
          corrections: [],
          guard: "subject_question",
        }}
        input="这道数学题怎么做？"
      />,
    );

    expect(screen.getByText("这是学科问题，已转交批改链路")).toBeInTheDocument();
  });

  it("降级时要如实标出来", () => {
    render(
      <TutorTurnCard
        turn={{ ...BASE_TURN, degraded: true, degrade_reason: "模型不可用" }}
        input="Hello!"
      />,
    );

    expect(screen.getByText("本次回答是降级版本")).toBeInTheDocument();
    expect(screen.getByText("模型不可用")).toBeInTheDocument();
  });
});
