# 前端模块说明（Next.js）

本文件是前端开发导航与约束源。需求基线见 `docs/项目构想总需求.md`，接口见 `docs/api-contract.md`。

## 定位

前端承载三件事：

1. **学生端 / 教师端页面**：资料工作台、作业提交与批改反馈、错题本、练习组卷、学情看板、批改复核与审题；
2. **教学工具交互**：函数图与**可动函数图**（参数可拖动）、几何示意图、卷面预览；
3. **虚拟外教界面**：对话、录音与播放、难度与音色切换。

## 约定

1. **App Router** 目录：`src/app/(student)/...`、`src/app/(teacher)/...`，按角色分组；
2. 组件分三层：`components/ui/`（无业务）、`components/domain/`（按域）、`features/`（页面级状态与数据获取）；
3. 所有后端调用集中在 `src/lib/api.ts` 与 `src/lib/hooks/`，页面不得直接 fetch；
4. **契约为准**：请求/响应字段以 `docs/api-contract.md` 为准，类型集中在 `src/lib/types.ts`，改接口先改契约再改类型；
5. **AI 生成内容必须标识**：所有来自模型生成的文本渲染时带"AI 生成"标记与"待复核"状态，不与教师内容混排；
6. 图表与函数图用 SVG/Canvas 渲染，**不用图表库**渲染函数图（需要可动参数交互）；
7. 面向未成年的界面：大字号、高对比、少层级；禁止出现排名、标签化评价文案；
8. 测试用 Vitest，组件测试与源码同目录 `*.test.tsx`。

## 目录

```text
frontend/
├─ src/
│  ├─ app/                  # 路由页面
│  ├─ components/           # ui / domain 组件
│  ├─ features/             # 页面级逻辑
│  ├─ lib/                  # api、types、hooks、工具
│  └─ styles/               # 全局样式与主题变量
├─ public/
├─ package.json
└─ AGENT.md
```

## 本地启动

```powershell
cd frontend
pnpm install
pnpm dev --port 3000
```

后端地址通过 `NEXT_PUBLIC_API_BASE`（默认 `http://127.0.0.1:8000`）配置，`.env.example` 为模板。
