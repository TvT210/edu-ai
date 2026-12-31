/**
 * 批改域 / 学情域 / 外教域的演示数据（mock 模式使用）。
 *
 * 形状严格对齐 docs/api-contract.md §3 / §5 / §6：
 * 切到真实接口时组件代码零改动。
 */

import type {
  AssignmentOut,
  ClassErrorsOut,
  ClassMasteryOut,
  ErrorBookItemOut,
  GradingDetailsOut,
  GradingResultOut,
  GradingTaskOut,
  InterventionOut,
  MasteryOut,
  ProfileOut,
  TutorLevelOut,
  TutorSessionOut,
  TutorTurnOut,
  VoiceOut,
} from "@/lib/types";

export const mockAssignment: AssignmentOut = {
  id: "assign-mock-001",
  title: "第一章检测（数学）",
  subject: "数学",
  class_id: "class-01",
  full_score: 14,
  status: "published",
  created_at: "2026-12-30T02:10:00Z",
  items: [
    {
      item_no: 1,
      question_type: "single_choice",
      stem: "二次函数 y = x^2 - 4x + 3 的对称轴是（ ）",
      options: [
        { key: "A", text: "x = 2" },
        { key: "B", text: "x = -2" },
        { key: "C", text: "x = 1" },
      ],
      full_score: 3,
      knowledge_point: "二次函数的图像与性质",
      difficulty: "基础",
    },
    {
      item_no: 2,
      question_type: "numeric",
      stem: "2 的 3 次方是 ______",
      options: [],
      full_score: 3,
      knowledge_point: "乘方运算",
      difficulty: "基础",
    },
    {
      item_no: 3,
      question_type: "subjective",
      stem: "求二次函数 y = x^2 - 4x + 3 的顶点坐标与最小值。",
      options: [],
      full_score: 8,
      knowledge_point: "二次函数的图像与性质",
      difficulty: "提高",
    },
  ],
};

export const mockTask: GradingTaskOut = {
  id: "gtask-mock-001",
  submission_id: "sub-mock-001",
  assignment_id: mockAssignment.id,
  student_id: "student-01",
  status: "done",
  progress: 100,
  degraded: false,
  degrade_reason: "",
  created_at: "2026-12-30T02:20:00Z",
  finished_at: "2026-12-30T02:20:05Z",
};

export const mockResult: GradingResultOut = {
  id: "gres-mock-001",
  assignment_id: mockAssignment.id,
  submission_id: "sub-mock-001",
  task_id: mockTask.id,
  student_id: "student-01",
  subject: "数学",
  total_score: 11,
  full_score: 14,
  degraded: false,
  degrade_reason: "",
  created_at: "2026-12-30T02:20:05Z",
  objective: [
    {
      item_no: 1,
      stem: "二次函数 y = x^2 - 4x + 3 的对称轴是（ ）",
      answer: "A",
      student_answer: "A",
      score: 3,
      full_score: 3,
      correct: true,
      rule_id: "R-CHOICE-01",
    },
    {
      item_no: 2,
      stem: "2 的 3 次方是 ______",
      answer: "8",
      student_answer: "8",
      score: 3,
      full_score: 3,
      correct: true,
      rule_id: "R-NUM-01",
    },
  ],
  subjective: [
    {
      item_no: 3,
      stem: "求二次函数 y = x^2 - 4x + 3 的顶点坐标与最小值。",
      reference_score: 5,
      score_range: [3.5, 6.5],
      pending_review: true,
      review: null,
    },
  ],
  review: null,
};

export const mockDetails: GradingDetailsOut = {
  result_id: mockResult.id,
  details: [
    {
      item_no: 1,
      point: "选项与标准答案一致（grading-rules@1.0.0）",
      hit: true,
      evidence: "A",
      score: 3,
      full_score: 3,
      rule_id: "R-CHOICE-01",
      source: "rule",
    },
    {
      item_no: 2,
      point: "数值在容差内（grading-rules@1.0.0）",
      hit: true,
      evidence: "8",
      score: 3,
      full_score: 3,
      rule_id: "R-NUM-01",
      source: "rule",
    },
    {
      item_no: 3,
      point: "写出对称轴公式或配方过程",
      hit: true,
      evidence: "对称轴 x = -b/(2a) = 2",
      score: 2,
      full_score: 2,
      rule_id: "R-SUBJ-01",
      source: "ai",
    },
    {
      item_no: 3,
      point: "求出顶点坐标 (2, -1)",
      hit: true,
      evidence: "顶点是 (2, -1)",
      score: 3,
      full_score: 3,
      rule_id: "R-SUBJ-01",
      source: "ai",
    },
    {
      item_no: 3,
      point: "说明最小值为 -1",
      hit: false,
      evidence: "",
      score: 0,
      full_score: 2,
      rule_id: "R-SUBJ-01",
      source: "ai",
    },
  ],
  history: [],
};

export const mockErrorBook: ErrorBookItemOut[] = [
  {
    id: "err-mock-001",
    student_id: "student-01",
    subject: "数学",
    knowledge_point: "二次函数的图像与性质",
    question: "已知二次函数 y = x^2 - 4x + 3，求顶点坐标与最小值。",
    answer: "(2, -1)；最小值 -1",
    source: "第一章检测 / 第 3 题",
    wrong_reason: "顶点坐标代入公式时符号写错",
    difficulty: "基础",
    status: "待订正",
    redo_count: 0,
    created_at: "2026-12-30T02:20:05Z",
  },
  {
    id: "err-mock-002",
    student_id: "student-01",
    subject: "数学",
    knowledge_point: "三角函数的诱导公式",
    question: "sin 150° 的值是多少？",
    answer: "1/2",
    source: "第一章检测 / 第 7 题",
    wrong_reason: "把 150° 当成第一象限角处理",
    difficulty: "基础",
    status: "订正中",
    redo_count: 1,
    created_at: "2026-12-30T02:20:05Z",
  },
];

export const mockMastery: MasteryOut = {
  student_id: "student-01",
  subject: "数学",
  sample_size: 24,
  items: [
    {
      knowledge_point: "二次函数的图像与性质",
      mastery: 0.42,
      sample_size: 6,
      trend: "down",
      recent_accuracy: 0.5,
    },
    {
      knowledge_point: "一次函数与反比例函数",
      mastery: 0.78,
      sample_size: 8,
      trend: "up",
      recent_accuracy: 0.875,
    },
    {
      knowledge_point: "乘方运算",
      mastery: 0.9,
      sample_size: 10,
      trend: "flat",
      recent_accuracy: 0.9,
    },
  ],
};

export const mockProfile: ProfileOut = {
  student_id: "student-01",
  subject: "数学",
  strengths: [mockMastery.items[2], mockMastery.items[1]],
  weaknesses: [mockMastery.items[0]],
  suggestions: [
    "二次函数顶点公式建议重做 3 道同类题",
    "错题本里还有 2 道题没订正",
  ],
};

/** mock 模式按学科给不同的掌握度（真实后端按学科过滤，演示时也要跟着变）。 */
export function masteryFor(subject: string): MasteryOut {
  if (subject === mockMastery.subject) return mockMastery;
  if (subject === "英语") {
    return {
      student_id: "student-01",
      subject,
      sample_size: 12,
      items: [
        {
          knowledge_point: "一般现在时",
          mastery: 0.74,
          sample_size: 6,
          trend: "up",
          recent_accuracy: 0.83,
        },
        {
          knowledge_point: "词汇与短语搭配",
          mastery: 0.55,
          sample_size: 6,
          trend: "flat",
          recent_accuracy: 0.5,
        },
      ],
    };
  }
  if (subject === "物理") {
    return {
      student_id: "student-01",
      subject,
      sample_size: 5,
      items: [
        {
          knowledge_point: "受力分析",
          mastery: 0.48,
          sample_size: 5,
          trend: "down",
          recent_accuracy: 0.4,
        },
      ],
    };
  }
  return {
    student_id: "student-01",
    subject,
    sample_size: 0,
    items: [],
  };
}

export const mockClassMastery: ClassMasteryOut = {
  class_id: "class-01",
  subject: "数学",
  student_count: 42,
  average_mastery: 0.61,
  weak_points: [
    { knowledge_point: "二次函数的图像与性质", mastery: 0.42, samples: 68 },
    { knowledge_point: "三角函数的诱导公式", mastery: 0.55, samples: 51 },
  ],
};

export const mockClassErrors: ClassErrorsOut = {
  class_id: "class-01",
  subject: "数学",
  total: 128,
  dimensions: [
    { dimension: "公式记错", count: 46 },
    { dimension: "计算失误", count: 38 },
    { dimension: "审题不清", count: 27 },
    { dimension: "思路偏差", count: 17 },
  ],
};

export const mockInterventions: InterventionOut[] = [
  {
    id: "int-mock-001",
    class_id: "class-01",
    student_id: "",
    knowledge_point: "二次函数的图像与性质",
    suggestion: "布置 5 道顶点坐标专项练习，下节课讲评",
    source: "rule",
    status: "confirmed",
    confirmed_by: "teacher-01",
    confirmed_at: "2026-12-30T09:00:00Z",
    created_at: "2026-12-30T09:00:00Z",
  },
];

export const mockVoices: VoiceOut[] = [
  {
    voice_id: "voice-female-01",
    name: "Emma",
    gender: "female",
    speed: 1,
    pitch: 1,
    levels: ["basic", "zhongkao", "gaokao"],
    description: "标准美式女声，语速适中",
  },
  {
    voice_id: "voice-male-01",
    name: "Jack",
    gender: "male",
    speed: 1,
    pitch: 1,
    levels: ["basic", "zhongkao"],
    description: "清晰男声，适合语法讲解",
  },
];

export const mockLevels: TutorLevelOut[] = [
  {
    level: "basic",
    name: "入门",
    max_sentence_words: 12,
    strictness: "宽松",
    topics: ["自我介绍", "家庭", "学校生活", "兴趣爱好"],
  },
  {
    level: "zhongkao",
    name: "中考",
    max_sentence_words: 18,
    strictness: "适中",
    topics: ["校园活动", "学科学习", "旅行", "健康生活"],
  },
  {
    level: "gaokao",
    name: "高考",
    max_sentence_words: 25,
    strictness: "严格",
    topics: ["社会议题", "科技与生活", "阅读讨论"],
  },
];

export const mockTutorSession: TutorSessionOut = {
  id: "tsess-mock-001",
  level: "basic",
  level_name: "入门",
  voice_id: "voice-female-01",
  topic: "自我介绍",
  topic_index: 0,
  topics: ["自我介绍", "家庭", "学校生活", "兴趣爱好"],
  turns_count: 0,
  max_turns: 20,
  status: "active",
};

export const mockTutorTurn: TutorTurnOut = {
  session_id: mockTutorSession.id,
  turn_idx: 1,
  reply: "Nice to meet you! Tell me a little about your school day.",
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
