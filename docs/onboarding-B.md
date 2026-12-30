# B 接手指南（写给 xuhuichen168）

> 这份文档的目标：**你什么时候接入都能直接开工，不需要 A 返工**。
> A 侧已经把"看不见但决定成败"的部分全部定稿并冻结（契约、DDL、types、组件库、工具），
> 你只管按契约把界面做出来。

## 1. 拿到仓库

1. 接受 GitHub 邀请：`https://github.com/TvT210/edu-ai/invitations`（登录 `xuhuichen168` 后点接受）。
2. 克隆：`git clone https://github.com/TvT210/edu-ai.git`（仓库是公开的，不接受邀请也能 clone 看代码）。
3. 建自己的分支：`git checkout -b feat/B-xxx`（**不要**用 `codex/`、`claude/` 之类前缀）。

## 2. 先读这四份（十分钟）

| 文档 | 你要从中拿到什么 |
| --- | --- |
| `docs/api-contract.md` | 所有接口的路径、请求/响应字段、错误码；**这是唯一事实来源** |
| `docs/项目构想总需求.md` | 五大模块、角色、12 条领域红线（你的界面不能违反） |
| `frontend/AGENT.md` | 前端目录约定、mock 规则、动效与样式约定 |
| `docs/plan/B-01-前端与教学工具.md` | 你的任务清单与验收标准 |

## 3. 你的地盘（v3 分工）

| 归属 | 内容 |
| --- | --- |
| **你做** | 批改域后端（判分引擎、评分要点、解析生成、错题本）+ 前端五个主页面（资料工作台、作业提交与批改反馈、错题本、虚拟外教界面、函数图/可动函数图）+ 教学工具域 |
| **A 做** | AI 底座、资料域后端、组卷域后端、学情域后端、外教编排与语音、组卷页前端、共享层（契约/DDL/types/组件库/已冻结工具） |
| **共同** | 虚拟外教界面 ↔ 外教编排接口（W5 一次性对接）、批改结果字段 ↔ 学情域（只读） |

批改域的**判分口径 A 已经冻结**，你照着实现，不要另立口径：

- 规则表：`docs/structured/grading-rules.json`（7 条规则 + 别名表）
- 依据结构与字段：契约 §3「评分依据结构」
- 主观题模型输出结构：`docs/structured/grading-subjective.schema.json`
- 依据条目示例：`docs/structured/grading-details.example.json`
- 回归测试集：`docs/structured/grading-testset.json`（24 客观 + 6 主观）
  - 自洽校验：`python tools/verify_grading_testset.py`（A 侧维护，规则有歧义先改它）

## 4. 开发方式：mock 先行

1. 前端默认走 mock：`NEXT_PUBLIC_USE_MOCK=1`（数据形状严格对齐契约）。
2. 后端起来之后，只改 `src/lib/api.ts` 里这一个开关切到真实接口。
3. **切开关后还要改组件 = 契约与 mock 不一致** → 回来找 A 修契约/seed，不要改组件。

本地起后端（mock 模式，不联网）：

```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000
```

## 5. 提交与评审

- 分支：`feat/B-xxx`；提交信息用中文，格式 `feat(scope): 一句话说明`；
- PR 目标分支是 `dev`（`main` 只在里程碑验收后合并）；
- PR 必须能自证：贴截图或写清"怎么验"；A 会按契约逐条对；
- 冻结层（`frontend/src/components/ui/`、`frontend/src/lib/types.ts`、`docs/api-contract.md`、`docs/sql/`）**只增不改**；
  要改先在 PR 里说明理由。

## 6. 现在能立刻开工的事

- 前端：按 `docs/plan/B-01-前端与教学工具.md` 领任务，全部有 mock 数据；
- 后端：批改域判分引擎（照 `grading-rules.json` 实现，用 `grading-testset.json` 回归，客观题一致率必须 100%）；
- 语音/AI 接口已经可用：`/api/v1/tutor/**`（对话编排 + 语音）、`/api/v1/ai/chat/stream`（SSE）、
  `/api/v1/materials/{id}/chat`（资料问答 SSE）、`/api/v1/papers/compose`（组卷）；
  接真实模型/语音只需改 `config.yaml`，代码不用动。

有问题直接在仓库开 issue 或微信找 A；契约有歧义时**先改契约再改实现**。
