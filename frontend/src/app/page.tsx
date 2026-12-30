import { HealthBadge } from "@/components/domain/HealthBadge";

const MODULES = [
  {
    key: "materials",
    title: "资料",
    desc: "原件上传、解析切块、AI 整理与跨资料问答，结论带出处定位。",
    owner: "A",
    status: "已打通最小链路",
  },
  {
    key: "grading",
    title: "批改与解析",
    desc: "客观题规则判分、主观题参考分与评分要点、解析生成、错题本。",
    owner: "A",
    status: "待开发",
  },
  {
    key: "papers",
    title: "智能组卷",
    desc: "题库、难度配比抽题、AI 出题（生成→自检→审题）、卷面导出。",
    owner: "A",
    status: "待开发",
  },
  {
    key: "tools",
    title: "教学工具",
    desc: "函数图生成、可动函数图、几何示意图、英语虚拟外教（难度/音色切换）。",
    owner: "B",
    status: "待开发",
  },
  {
    key: "analytics",
    title: "学生分析",
    desc: "学习事件采集、知识点掌握度、个人与班级画像、干预建议。",
    owner: "B",
    status: "待开发",
  },
];

export default function HomePage() {
  return (
    <main className="mx-auto max-w-5xl px-6 py-10">
      <header className="mb-8">
        <h1 className="text-3xl font-bold">中学 AI 学习平台</h1>
        <p className="mt-2 text-base text-slate-600">
          AI 驱动层负责理解、生成与表达；标准化工具层负责确定性处理。两者分层，是内容可信与系统稳定的前提。
        </p>
        <div className="mt-4">
          <HealthBadge />
        </div>
      </header>

      <section className="grid gap-4 sm:grid-cols-2">
        {MODULES.map((m) => (
          <article key={m.key} className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="flex items-center justify-between">
              <h2 className="text-xl font-semibold">{m.title}</h2>
              <span className="rounded-full bg-brand-soft px-2 py-0.5 text-xs text-brand">
                主线 {m.owner}
              </span>
            </div>
            <p className="mt-2 text-base leading-relaxed text-slate-600">{m.desc}</p>
            <p className="mt-3 text-sm text-slate-400">{m.status}</p>
          </article>
        ))}
      </section>

      <footer className="mt-10 border-t border-slate-200 pt-6 text-sm text-slate-500">
        <p>需求基线：docs/项目构想总需求.md ｜ 接口契约：docs/api-contract.md ｜ 分工：docs/plan/00-立项与分工.md</p>
      </footer>
    </main>
  );
}
