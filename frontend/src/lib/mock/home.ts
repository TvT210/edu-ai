/**
 * 主页演示数据（mock 模式使用，形状对齐契约）。
 * 真实接口就绪后替换为 api.get 调用，组件不变。
 */

export const homeStats = {
  todayGoalPercent: 68,
  studyMinutes: 46,
  streakDays: 7,
  pendingRedo: 3,
  masteryPercent: 62,
};

export const todayTasks = [
  {
    id: "t1",
    title: "二次函数练习 10 题",
    subtitle: "数学 · 基础巩固",
    progress: 60,
    done: false,
  },
  {
    id: "t2",
    title: "订正昨日错题 3 道",
    subtitle: "数学 · 错题本",
    progress: 33,
    done: false,
  },
  {
    id: "t3",
    title: "Unit 3 单词听写",
    subtitle: "英语 · 虚拟外教",
    progress: 100,
    done: true,
  },
  {
    id: "t4",
    title: "函数图像观察实验",
    subtitle: "数学 · 教学工具",
    progress: 0,
    done: false,
  },
];

export const homeTiles = [
  {
    tileId: "materials",
    icon: "📚",
    title: "资料",
    subtitle: "上传 · 整理 · 问答",
    tone: "blue" as const,
    href: "/materials",
  },
  {
    tileId: "assignments",
    icon: "✍️",
    title: "作业批改",
    subtitle: "提交 · 解析 · 依据",
    tone: "orange" as const,
    href: "/assignments",
  },
  {
    tileId: "error-book",
    icon: "📕",
    title: "错题本",
    subtitle: "归集 · 重做",
    tone: "pink" as const,
    href: "/error-book",
  },
  {
    tileId: "papers",
    icon: "🧾",
    title: "智能组卷",
    subtitle: "抽题 · 审题 · 导出",
    tone: "purple" as const,
    href: "/papers",
  },
  {
    tileId: "tools",
    icon: "📈",
    title: "函数图",
    subtitle: "标准图 · 可动图",
    tone: "green" as const,
    href: "/tools/function-graph",
  },
  {
    tileId: "tutor",
    icon: "🎧",
    title: "虚拟外教",
    subtitle: "口语陪练 · 纠错",
    tone: "yellow" as const,
    href: "/tutor",
  },
];

export const navItems = [
  { key: "home", label: "首页", icon: "🏠" },
  { key: "study", label: "学习", icon: "📖" },
  { key: "tools", label: "工具", icon: "🧰" },
  { key: "me", label: "我的", icon: "🙂" },
];
