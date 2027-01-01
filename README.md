# 中学 AI 学习平台（edu-ai）

面向中学的 AI 学习平台：**资料 → 批改解析 → 智能组卷 → 教学工具 → 学情分析** 五条主线，
外加"**AI 驱动层 + 标准化工具层**"的双层架构。

- 需求基线：[`docs/项目构想总需求.md`](docs/项目构想总需求.md)
- 接口契约：[`docs/api-contract.md`](docs/api-contract.md)
- 立项与分工：[`docs/plan/00-立项与分工.md`](docs/plan/00-立项与分工.md)
- 工程约定：[`AGENT.md`](AGENT.md)

## 五条主线

| 主线 | 能力 |
| --- | --- |
| 资料 | 原件上传、解析切块、AI 整理与跨资料问答（结论带出处定位） |
| 批改与解析 | 客观题规则判分、主观题参考分与评分要点、解析生成、错题本 |
| 智能组卷 | 题库、难度配比抽题、AI 出题（生成→自检→审题）、卷面导出 |
| 教学工具 | 函数图生成、**可动函数图**、几何示意图、英语虚拟外教（难度/音色切换） |
| 学情分析 | 学习事件采集、知识点掌握度、个人与班级画像、干预建议 |

## 架构要点

- **AI 驱动层**负责理解、生成、表达（资料整理、出题、解析、陪练、诊断）；
- **标准化工具层**负责确定性处理（解析、切分、判分、检索、组卷、绘图指令、导出）；
- **不绑定任何模型厂商**：LLM 通过可插拔 Provider 接口接入，`config.yaml` 自行填写地址与密钥；
- **契约先行**：接口以 `docs/api-contract.md` 为准，先改契约再改代码。

## 快速开始

```powershell
# 1. 后端
Copy-Item config.example.yaml config.yaml
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000

# 2. 前端
cd ..\frontend
pnpm install
pnpm dev --port 3000
```

后端文档：<http://127.0.0.1:8000/docs>；健康检查：`GET /api/v1/meta/health`。

## 没有真实模型/语音接口时怎么验链路

仓库自带两个**本地参考服务**（协议与真实服务一致，只是不做推理），
用来在没有厂商接口时把"真实 HTTP 调用"这条链路先跑通：

```powershell
# 本地参考模型服务（OpenAI 兼容协议，按 json_schema 生成合法 JSON）
backend\.venv\Scripts\python.exe tools\local_model_server.py --port 8020

# 本地参考语音服务（TTS 返回真实 WAV；ASR 回显并标注"参考"）
backend\.venv\Scripts\python.exe tools\local_voice_server.py --port 8030
```

在 `config.yaml` 里指过去即可（不绑定任何厂商）：

```yaml
default_provider: local-http
providers:
  - name: local-http
    protocol: openai_compatible
    base_url: http://127.0.0.1:8020/v1
    model: local-reference
    api_key: null
    enabled: true
tutor:
  voice_provider: http
  voice_base_url: http://127.0.0.1:8030/v1
  tts_reference: true      # 参考服务：响应会标注"占位音频"
  asr_provider: http
  asr_base_url: http://127.0.0.1:8030/v1
  asr_reference: true      # 参考服务：回显结果不直接采信
```

换真实厂商只改 `config.yaml` 的 `base_url`/`model`/`api_key`（密钥用 `${ENV_VAR}` 注入），代码零改动。
端到端测试见 `backend/tests/local/`（跑的是真实网络调用）。

## 目录

```text
backend/    FastAPI 后端（AI 编排 + 标准化工具箱 + 业务模块）
frontend/   Next.js 前端（学生端 / 教师端 / 教学工具）
docs/       需求、契约、计划、DDL、审查与缺陷记录
deploy/     安装与部署手册
tools/      校验、演示与本地参考服务脚本
```

## 接入大模型（AI 批改）

批改域的**主观题参考分**由真实大模型给出（证据必须逐字来自学生作答，正式成绩仍以教师复核为准）。
接入层不绑厂商：协议 / 地址 / 模型 / 密钥都写在 `config.yaml`，密钥只从环境变量读。

```yaml
default_provider: minimax
providers:
  - name: minimax            # 批改这类结构化任务：首轮合规、3~6s
    protocol: openai_compatible
    base_url: https://api.minimaxi.com/v1
    model: MiniMax-M3.1-Flash
    api_key: ${MINIMAX_API_KEY}
    requires_key: true
  - name: minimax-m4         # 推理更强：出题、资料整理
    model: MiniMax-M4
    api_key: ${MINIMAX_API_KEY}
    requires_key: true
```

```powershell
$env:MINIMAX_API_KEY = "你的 key"      # 或 export MINIMAX_API_KEY=...
backend\.venv\Scripts\python.exe tools\smoke_grading_minimax.py   # 真跑一次 AI 批改（正例 + 反例）
```

- 没配 key → 自动退回 mock，批改结果标 `degraded` 并写明原因，不假装是 AI 判的；
- 结果里留痕 `ai_provider` / `ai_model`，界面写明"AI 判分 · 模型名"；
- 配置模板见 `config.example.yaml`，验证记录见 `docs/review/2027-01-01-MiniMax接入与AI批改验证记录.md`。

## 图片批改（拍照上传 + 讲解解析，2027-01-01）

学生拍照上传作业 → 多模态模型识别题目与作答 → **判分打分 + 讲解解析 + 举一反三**（形态参考作业帮 / 学而思）。

- 页面：`/assignments/photo`（导航里的「拍照批改」）
- 接口：`POST /api/v1/grading/images`（multipart：`image`/`subject`/`grade`）、`GET /api/v1/grading/images/{id}`、`GET /api/v1/grading/images`
- 每题给：题干、标准答案、你的作答、得分、**讲解**（解题思路 + 关键步骤 + 易错点）、**错因**；整体给：评语、下一步怎么练、举一反三
- 模型：MiniMax 多模态（`minimax-m4`），参考分仍需教师复核
- 隐私：图片只属于本人；图片不入模型留痕（留痕里以 `[图片]` 占位）
- 样例作业图（本地生成，不联网）：`backend\.venv\Scripts\python.exe tools\make_sample_homework.py`
- 真实链路冒烟：`backend\.venv\Scripts\python.exe tools\smoke_image_grading.py`

## 三大新能力（2027-01-01）

1. **制图**：`POST /api/v1/tools/figure` 把一份图形规格（坐标系 + 多函数 + 点/线段/多边形/圆 + 标注）
   算成可渲染的图（采样、零点、关键点、函数交点、刻度建议）；`/tools/figure/from-text` 能从题干推出图。
   题目可带图（`questions.figure`），**图过不了确定性校验就不配图**。
   前端 `FigureView` 支持缩放、平移、悬停读坐标、图例开关与参数滑块。
2. **理科 LaTeX**：理科题目的公式一律 `$...$`、`\frac{}`、`\sqrt{}`、`x^{2}`；裸公式会被确定性校验拦下
   并指出位置；题干另存 `stem_plain` 供检索与朗读；前端用 KaTeX 渲染（`MathText`）。
3. **知识矩阵**：`/knowledge`（学生）与 `/classes/knowledge`（教师）。矩阵 = 做题情况 + 学习进度 +
   考点/知识点 + 多标签题库；由矩阵**归因**（"动点题做不动 → 坐标系没吃透"）并生成
   **预习 / 复习 / 习惯调整**三类计划。口径见 `docs/structured/knowledge-graph.json`。

口径与计划：`docs/plan/2027-01-01-制图升级与知识矩阵.md` ·
验证记录：`docs/review/2027-01-01-制图与知识矩阵验证记录.md`

## 一致性自检（提交前跑一遍）

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q          # 176 项单测
cd ..
python tools\verify_contract.py                   # 契约 ↔ 实现逐条对照
python tools\verify_ddl.py                        # DDL ↔ ORM 对照
python tools\verify_grading_testset.py            # 判分测试集自洽
python tools\verify_theme_contrast.py            # 4 套配色对比度（WCAG）
cd frontend
pnpm exec vitest run                              # 63 项前端用例
```

## 设计系统

整站 UI 已按设计系统 v2 重做：**语义令牌 + 4 套配色（2 深 2 浅）+ 组件库 + 应用外壳 + 全局背景**。

- 说明文档：[`docs/design-system.md`](docs/design-system.md)
- 预览页：`/design`（所有组件 + 4 套配色取样，改样式先看这一页）
- 配色切换：顶栏调色板按钮；深色默认「星夜紫金」，浅色「晨雾青 / 松林纸」，深色另有「暖炭琥珀」
- 业务代码**只准用语义令牌类**（`bg-surface` / `text-fg` / `bg-primary` …），不准写死颜色

## 演示数据与自审材料

```powershell
# 一键灌演示数据：题库（已审）+ 3 份资料 + AI 整理 + 组卷 + 导出 docx
backend\.venv\Scripts\python.exe tools\seed_demo.py --base http://127.0.0.1:8000 --all

# 批改域演示数据：布置作业 → 学生提交 → 判分 → 教师复核 → 错题本
backend\.venv\Scripts\python.exe tools\seed_grading_demo.py --base http://127.0.0.1:8000

# 批改域真实链路冒烟（打真实 HTTP，逐步打印实测结果）
backend\.venv\Scripts\python.exe tools\smoke_grading.py
```

- A 端自审记录（含十二条红线逐条核对）：[`docs/review/a-self-review.md`](docs/review/a-self-review.md)
- B 线代做验证记录（2026-12-31，批改域 + 前端页面 + 教学工具）：[`docs/review/2026-12-31-B线代做验证记录.md`](docs/review/2026-12-31-B线代做验证记录.md)
- 缺陷登记（已修 D-xx / 未解决 O-xx）：[`docs/defects.md`](docs/defects.md)
- B 接入指南（十分钟上手）：[`docs/onboarding-B.md`](docs/onboarding-B.md)

> **当前身份是临时方案**：认证域（契约 §1）尚未落地，登录是本地会话，
> 后端按 `X-Student-Id` / `X-Role` 请求头识别身份（见 `backend/app/core/auth.py`）。
> 监护人知情同意留痕因此仍缺（红线 10），已登记为未解决项 O-02 / O-09。

## 分工与并行开发

| 人 | 主线 |
| --- | --- |
| A | AI 底座（Provider/编排/工具箱）、资料域、组卷域、学情域后端；**虚拟外教对话编排与 TTS/ASR**；组卷页；共享层（契约、DDL、types、ui 组件库） |
| B | **批改与解析域后端**（判分引擎、评分要点、解析生成、错题本）；前端资料/批改/错题/学情/虚拟外教/函数图页面；教学工具全栈（几何图、可动函数图）；演示与答辩材料 |

并行机制三条（详见 `docs/plan/00-立项与分工.md`）：

1. **契约冻结**：`docs/api-contract.md` v1.0 定死字段，只允许向后兼容新增；
2. **mock 先行**：后端未就绪时，前端用 `NEXT_PUBLIC_USE_MOCK=1` 走本地假数据开发，接口就绪后只关开关，**组件代码零改动**；
3. **归属唯一**：每个后端域、每个前端路由有且只有一个主人，改他人文件必须走 PR。

```powershell
# 后端没起来也能开发前端
cd frontend
$env:NEXT_PUBLIC_USE_MOCK = "1"
pnpm dev --port 3000
```

## 开发流程

需求确认 → 从 `dev` 拉 `feat/A-xxx` / `feat/B-xxx` 分支 → 开发 + 测试 → PR 互审（A 审 B 前端，B 审 A 后端）→ 合并 `dev` → 里程碑验收后并入 `main`。
