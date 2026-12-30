# 接口契约（API Contract）v0.1

> 契约先行：**任何一方改接口，必须先改本文件并经另一方确认**，实现随后跟进。
> 基础路径：`/api/v1`｜认证：`Authorization: Bearer <token>`｜内容类型：`application/json`（文件上传用 `multipart/form-data`）
> 状态：草案，A 起草 / B 认可中。`✅ 已实现` `🟡 开发中` `⛔ 待评审` `📌 预留`

---

## 0. 通用约定

**统一响应体**

```json
{ "code": 0, "message": "ok", "data": { }, "request_id": "uuid" }
```

**错误码段**

| 段 | 含义 | 示例 |
| --- | --- | --- |
| 1xxxx | 通用/参数错误 | 10001 参数缺失，10002 资源不存在，10003 无权限 |
| 2xxxx | 资料域 | 20001 解析失败，20002 文件超限，20003 引用定位丢失 |
| 3xxxx | 批改域 | 30001 提交重复，30002 题量不匹配，30003 待复核 |
| 4xxxx | 组卷域 | 40001 题目未审题，40002 配比不足，40003 出题自检失败 |
| 5xxxx | 教学工具域 | 50001 表达式无法解析，50002 音色不可用 |
| 6xxxx | 学情域 | 60001 样本量不足 |
| 9xxxx | 平台 | 90001 模型不可用，90002 触发降级，90003 触发安全拦截 |

**流式（SSE）**：`GET /api/v1/{domain}/stream?...` 或 `POST` 带 `Accept: text/event-stream`，事件类型：

| 事件 | 载荷 | 说明 |
| --- | --- | --- |
| `progress` | `{"stage":"parse","percent":40}` | 阶段与进度 |
| `delta` | `{"text":"..."}` | 文本增量（对话、解析生成） |
| `done` | `{"result_ref":"..."}` | 完成，结果走普通接口取 |
| `error` | `{"code":90001,"message":"..."}` | 失败 |

---

## 1. 认证与用户

| 方法 | 路径 | 说明 | 状态 |
| --- | --- | --- | --- |
| POST | `/auth/register` | 注册学生账号（含监护人同意留痕） | 📌 |
| POST | `/auth/login` | 登录，返回 token | 📌 |
| GET | `/auth/me` | 当前用户与角色 | 📌 |
| POST | `/auth/consents` | 监护人知情同意/撤回记录 | 📌 |

## 2. 资料域

| 方法 | 路径 | 请求要点 | 响应要点 | 状态 |
| --- | --- | --- | --- | --- |
| POST | `/materials/upload` | multipart：file、title、subject、scope | `material_id`、解析任务 ID | 🟡 |
| GET | `/materials` | 分页、学科、可见范围过滤 | 列表 | 🟡 |
| GET | `/materials/{id}` | — | 资料详情 + 版本 | 🟡 |
| GET | `/materials/{id}/blocks` | 页码/字符区间 | 版面块（引用定位用） | ⛔ |
| POST | `/materials/{id}/analyze` | `type: summarize\|annotate\|analyze` | 任务 ID（异步） | ⛔ |
| GET | `/materials/{id}/analyses` | — | 整理/分析结果列表（含模型与 Prompt 版本） | ⛔ |
| POST | `/materials/{id}/chat` | 问题、是否带引用 | 流式回答 + 引用片段 | ⛔ |
| GET | `/materials/search` | q、subject、top_k | 片段 + 出处定位 | ⛔ |
| POST | `/materials/{id}/share` | scope: class\|subject | 权限结果 | ⛔ |
| DELETE | `/materials/{id}` | — | 软删除结果 | ⛔ |

## 3. 作业与批改域

> 归属：**B**（后端实现 + 前端页面）；A 提供 AI 底座、评分规则模板与依据数据结构（见 `docs/plan/A-03-批改域支持.md`）。

| 方法 | 路径 | 请求要点 | 响应要点 | 状态 |
| --- | --- | --- | --- | --- |
| POST | `/assignments` | 班级、题目列表、满分 | 作业 ID | ⛔ |
| POST | `/assignments/{id}/submissions` | multipart：作答文件/答案 JSON、幂等键 | 提交 ID、批改任务 ID | ⛔ |
| GET | `/grading-tasks/{id}` | — | 状态、进度、是否降级 | ⛔ |
| GET | `/grading-tasks/{id}/result` | — | 总分、客观题明细、主观题参考分与区间、解析 | ⛔ |
| GET | `/grading-tasks/{id}/details` | — | 逐步评分依据（评分要点 + 命中证据） | ⛔ |
| POST | `/grading-results/{id}/review` | 教师复核：修正分、评语 | 复核后结果（留痕） | ⛔ |
| GET | `/error-book` | 知识点、状态过滤 | 错题列表 | ⛔ |
| POST | `/error-book/{id}/redo` | — | 重做记录 | ⛔ |

## 4. 组卷与题库域

| 方法 | 路径 | 请求要点 | 响应要点 | 状态 |
| --- | --- | --- | --- | --- |
| GET/POST | `/questions` | 筛选/入库 | 题库列表 | ⛔ |
| GET | `/questions/{id}` | — | 题目详情（含解析、知识点、难度、审题状态） | ⛔ |
| POST | `/questions/generate` | 知识点、难度、数量、题型 | 任务 ID（生成→自检→待审） | ⛔ |
| GET | `/questions/{id}/selfcheck` | — | 自检结果（答案自洽/查重/难度） | ⛔ |
| POST | `/questions/{id}/review` | 审核结论、修改 | 审题记录 | ⛔ |
| POST | `/papers/compose` | 知识点范围、难度配比、题型配比、来源 | 试卷草稿（题号、分值） | ⛔ |
| POST | `/papers/{id}/export` | 格式 docx\|pdf | 下载链接 | ⛔ |

## 5. 教学工具域

> 归属：函数图/几何图/可动函数图 → **B**（前端渲染 + 工具接口扩展；`function_graph` 工具已冻结在 A 侧共享）；虚拟外教的**对话编排与语音（TTS/ASR）→ A**，外教**界面 → B**（见 `docs/plan/A-02-虚拟外教编排与语音.md`）。

| 方法 | 路径 | 请求要点 | 响应要点 | 状态 |
| --- | --- | --- | --- | --- |
| POST | `/tools/function-graph` | 表达式/题目 ID、标注选项 | `graph_spec`（可直接渲染的结构） | 🟡 |
| POST | `/tools/geometry-figure` | 题目 ID 或结构化参数 | `graph_spec` | ⛔ |
| POST | `/tutor/sessions` | subject、level、voice | 会话 ID | 🟡 |
| GET | `/tutor/sessions/{id}` | — | 会话状态、话题、难度、音色 | 🟡 |
| POST | `/tutor/sessions/{id}/turns` | 文本或音频 | 回复、纠错明细、流式 | 🟡 |
| POST | `/tutor/sessions/{id}/voice` | voice_id | 可用音色列表 | 🟡 |

## 6. 学情域

> 归属：后端（掌握度算法、事件采集）→ **A**；前端个人页与班级看板 → **B**。A 只读批改域（B）产出的结果字段。

| 方法 | 路径 | 请求要点 | 响应要点 | 状态 |
| --- | --- | --- | --- | --- |
| POST | `/learning-events` | 事件列表（批量） | 接收条数 | ⛔ |
| GET | `/students/me/mastery` | 知识点范围 | 掌握度、样本量、趋势 | ⛔ |
| GET | `/students/me/profile` | — | 优势/薄弱/建议 | ⛔ |
| GET | `/classes/{id}/mastery` | — | 班级掌握度、薄弱知识点 Top-N | ⛔ |
| GET | `/classes/{id}/errors` | 归因维度 | 错因分布 | ⛔ |
| POST | `/classes/{id}/interventions` | 建议、班级 | 教师确认后下发 | ⛔ |

## 7. 平台配置

| 方法 | 路径 | 说明 | 状态 |
| --- | --- | --- | --- |
| GET | `/meta/providers` | 已启用 Provider（不含密钥） | ✅ 已实现 |
| POST | `/meta/providers/{id}/test` | 连通性测试 | ✅ 已实现 |
| GET | `/meta/tools` | 工具注册表（名称、版本、owner、Schema） | ✅ 已实现 |
| GET | `/meta/health` | 服务与依赖健康度 | ✅ 已实现 |
| POST | `/ai/chat/stream` | 通用流式对话（SSE：progress / delta / done / error） | ✅ 已实现 |
| GET | `/ai/runs` | 模型调用留痕（模型、Prompt、工具版本、耗时、尝试次数、输入输出快照） | ✅ 已实现 |

---

## 8. 变更记录

| 版本 | 日期 | 变更 | 提出/确认 |
| --- | --- | --- | --- |
| v0.1 | 2026-12-30 | 初版契约，覆盖五大域与底座 | A 起草 / 待 B 确认 |
| v0.1.1 | 2026-12-30 | 标注各域归属（v3 分工）：批改域与外教界面归 B，外教编排与语音归 A，学情后端归 A | A 起草 / 待 B 确认 |
| v0.1.2 | 2026-12-30 | AI 底座落地：`/ai/chat/stream`（SSE）与 `/ai/runs`（调用留痕）转已实现；工具注册表增加 owner 字段 | A |
