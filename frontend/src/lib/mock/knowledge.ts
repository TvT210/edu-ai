/**
 * 知识矩阵域的演示数据（mock 模式使用，形状对齐契约 §6.1）。
 * 真实后端就绪后只需把 mock 开关关掉，组件代码零改动。
 */

export type MockKnowledgePoint = {
  id: string;
  name: string;
  subject: string;
  stage: string;
  dimension: string;
  aliases: string[];
  keywords: string[];
  importance: number;
  prereq: string[];
};

export type MockMatrixCell = {
  point_id: string;
  name: string;
  dimension: string;
  mastery: number | null;
  samples: number;
  correct: number;
  exercised: number;
  available: number;
  progress: number;
  level: string;
  trend: string;
  tags: string[];
  prereq: string[];
  dependents: string[];
};

export const mockKnowledgePoints: MockKnowledgePoint[] = [
  {
    id: "math.coordinate.system",
    name: "平面直角坐标系",
    subject: "数学",
    stage: "初中",
    dimension: "几何",
    aliases: ["坐标系", "直角坐标系"],
    keywords: ["坐标系", "象限", "横坐标"],
    importance: 1,
    prereq: [],
  },
  {
    id: "math.func.graph",
    name: "函数图象与性质",
    subject: "数学",
    stage: "初中",
    dimension: "数形结合",
    aliases: ["函数图像"],
    keywords: ["图象", "对称轴", "顶点"],
    importance: 1,
    prereq: ["math.coordinate.system"],
  },
  {
    id: "math.func.quadratic",
    name: "二次函数",
    subject: "数学",
    stage: "初中",
    dimension: "函数",
    aliases: ["抛物线"],
    keywords: ["抛物线", "顶点", "对称轴"],
    importance: 1,
    prereq: ["math.func.graph"],
  },
  {
    id: "math.func.quadratic.moving_point",
    name: "二次函数与动点综合",
    subject: "数学",
    stage: "初中",
    dimension: "数形结合",
    aliases: ["二次函数动点题"],
    keywords: ["动点", "最值", "线段长"],
    importance: 1,
    prereq: ["math.func.quadratic", "math.coordinate.system"],
  },
  {
    id: "math.geometry.dynamic",
    name: "几何动点与轨迹",
    subject: "数学",
    stage: "初中",
    dimension: "数形结合",
    aliases: ["动点问题"],
    keywords: ["动点", "轨迹"],
    importance: 0.9,
    prereq: ["math.coordinate.system"],
  },
  {
    id: "math.model.dynamic",
    name: "动点问题的建模思路",
    subject: "数学",
    stage: "初中",
    dimension: "数形结合",
    aliases: ["建模"],
    keywords: ["建模", "参数化", "取值范围"],
    importance: 1,
    prereq: ["math.func.quadratic.moving_point", "math.geometry.dynamic"],
  },
];

export const mockKnowledgeMatrix: {
  cells: MockMatrixCell[];
  summary: {
    total_points: number;
    covered_points: number;
    coverage: number;
    weak_points: number;
    strong_points: number;
    average_mastery: number | null;
  };
} = {
  cells: [
    {
      point_id: "math.coordinate.system",
      name: "平面直角坐标系",
      dimension: "几何",
      mastery: 42,
      samples: 6,
      correct: 3,
      exercised: 4,
      available: 12,
      progress: 0.33,
      level: "weak",
      trend: "down",
      tags: ["几何", "基础", "审题不清"],
      prereq: [],
      dependents: ["math.func.graph", "math.func.quadratic.moving_point"],
    },
    {
      point_id: "math.func.graph",
      name: "函数图象与性质",
      dimension: "数形结合",
      mastery: 68,
      samples: 8,
      correct: 6,
      exercised: 5,
      available: 14,
      progress: 0.36,
      level: "ok",
      trend: "flat",
      tags: ["函数", "提高"],
      prereq: ["math.coordinate.system"],
      dependents: ["math.func.quadratic"],
    },
    {
      point_id: "math.func.quadratic",
      name: "二次函数",
      dimension: "函数",
      mastery: 55,
      samples: 7,
      correct: 4,
      exercised: 5,
      available: 15,
      progress: 0.33,
      level: "weak",
      trend: "up",
      tags: ["函数", "公式记错"],
      prereq: ["math.func.graph"],
      dependents: ["math.func.quadratic.moving_point"],
    },
    {
      point_id: "math.func.quadratic.moving_point",
      name: "二次函数与动点综合",
      dimension: "数形结合",
      mastery: 30,
      samples: 5,
      correct: 2,
      exercised: 3,
      available: 8,
      progress: 0.38,
      level: "weak",
      trend: "down",
      tags: ["数形结合", "挑战", "思路偏差"],
      prereq: ["math.func.quadratic", "math.coordinate.system"],
      dependents: ["math.model.dynamic"],
    },
    {
      point_id: "math.geometry.dynamic",
      name: "几何动点与轨迹",
      dimension: "数形结合",
      mastery: null,
      samples: 3,
      correct: 1,
      exercised: 2,
      available: 7,
      progress: 0.29,
      level: "insufficient",
      trend: "flat",
      tags: ["几何", "提高"],
      prereq: ["math.coordinate.system"],
      dependents: ["math.model.dynamic"],
    },
    {
      point_id: "math.model.dynamic",
      name: "动点问题的建模思路",
      dimension: "数形结合",
      mastery: null,
      samples: 0,
      correct: 0,
      exercised: 0,
      available: 6,
      progress: 0,
      level: "not_started",
      trend: "flat",
      tags: ["数形结合", "挑战"],
      prereq: ["math.func.quadratic.moving_point", "math.geometry.dynamic"],
      dependents: [],
    },
  ],
  summary: {
    total_points: 32,
    covered_points: 18,
    coverage: 0.56,
    weak_points: 5,
    strong_points: 6,
    average_mastery: 51.5,
  },
};

export const mockDiagnoses = {
  items: [
    {
      point_id: "math.func.quadratic.moving_point",
      name: "二次函数与动点综合",
      dimension: "数形结合",
      level: "weak",
      mastery: 30,
      samples: 5,
      causes: [
        {
          cause_point_id: "math.coordinate.system",
          cause_name: "平面直角坐标系",
          reason:
            "二次函数动点题要求能在坐标系里表示动点坐标、线段长度；坐标系理解或线段比例不牢时，设元与取值范围都会出错。",
          confidence: "high",
          rule_id: "DR-001",
        },
        {
          cause_point_id: "math.model.dynamic",
          cause_name: "动点问题的建模思路",
          reason: "把动点参数化属于动态思维训练不足，需要专项练习而不是刷同类题。",
          confidence: "low",
          rule_id: "DR-003",
        },
      ],
    },
    {
      point_id: "math.func.quadratic",
      name: "二次函数",
      dimension: "函数",
      level: "weak",
      mastery: 55,
      samples: 7,
      causes: [
        {
          cause_point_id: "math.func.graph",
          cause_name: "函数图象与性质",
          reason: "顶点公式、判别式用错，多半是二次函数图象性质没过关。",
          confidence: "medium",
          rule_id: "DR-002",
        },
      ],
    },
  ],
};

export const mockPlans = {
  preview: {
    id: "plan-mock-preview",
    student_id: "student-01",
    subject: "数学",
    kind: "preview",
    items: [
      {
        type: "prereq",
        title: "先把「平面直角坐标系」补上",
        reason: "「动点问题的建模思路」还没开始练，而它依赖平面直角坐标系。",
        point_ids: ["math.coordinate.system"],
        point_names: ["平面直角坐标系"],
        actions: ["重做 3 道坐标定位题", "把坐标系复习卡看一遍"],
        priority: "high",
        due_hint: "建议 2 天内",
        confidence: "high",
      },
    ],
    created_at: "2027-01-01T03:00:00Z",
  },
  review: {
    id: "plan-mock-review",
    student_id: "student-01",
    subject: "数学",
    kind: "review",
    items: [
      {
        type: "prereq",
        title: "复习「平面直角坐标系」",
        reason: "「二次函数与动点综合」做不动，前置的坐标系理解不牢是主因（规则 DR-001）。",
        point_ids: ["math.coordinate.system"],
        point_names: ["平面直角坐标系"],
        actions: ["重做 5 道动点题并画图", "专项练坐标与线段长度"],
        priority: "high",
        due_hint: "建议今天",
        confidence: "high",
      },
      {
        type: "weak",
        title: "巩固「二次函数」",
        reason: "掌握度 55%，属于薄弱；顶点公式错得多。",
        point_ids: ["math.func.quadratic"],
        point_names: ["二次函数"],
        actions: ["默写顶点公式 3 遍", "做 5 道对称轴题"],
        priority: "medium",
        due_hint: "建议本周内",
        confidence: "medium",
      },
    ],
    created_at: "2027-01-01T03:00:00Z",
  },
  habit: {
    id: "plan-mock-habit",
    student_id: "student-01",
    subject: "数学",
    kind: "habit",
    items: [
      {
        type: "habit",
        title: "读题两遍并圈条件",
        reason: "近 20 道题的错因里「审题不清」占比最高（8 道）。",
        point_ids: [],
        point_names: [],
        actions: ["把已知 / 所求 / 隐含条件分三行写在草稿纸上，再动笔"],
        priority: "high",
        due_hint: "从下一份作业开始",
        confidence: "high",
      },
      {
        type: "habit",
        title: "画图优先",
        reason: "「思路偏差」集中在几何与函数题上。",
        point_ids: [],
        point_names: [],
        actions: ["几何与函数题先画草图并标出已知量，再决定用代数还是几何"],
        priority: "medium",
        due_hint: "本周开始",
        confidence: "medium",
      },
    ],
    created_at: "2027-01-01T03:00:00Z",
  },
};
