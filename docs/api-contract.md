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

所有接口（含参数校验失败）都返回这个结构：请求体/查询参数没通过校验时返回 `code=10001`、HTTP 422，
`data.errors` 为 `[{ "field": "text", "message": "..." }]`，前端统一按 `code` 判断成败，不要解析 `detail`。

**错误码段**

| 段 | 含义 | 示例 |
| --- | --- | --- |
| 1xxxx | 通用/参数错误 | 10001 参数缺失，10002 资源不存在，10003 无权限 |
| 2xxxx | 资料域 | 20001 解析失败，20002 文件超限，20003 引用定位丢失 |
| 3xxxx | 批改域 | 30001 提交重复，30002 题量不匹配，30003 待复核 |
| 4xxxx | 组卷域 | 40001 题目未审题，40002 配比不足，40003 出题自检失败 |
| 5xxxx | 教学工具域 | 50001 表达式无法解析，50002 音色不可用 |
| 6xxxx | 学情域 | 60001 样本量不足 |
| 9xxxx | 平台 | 90001 模型不可用，90002 触发降级，90003 触发安全拦截，90004 触发限流/并发上限 |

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
| POST | `/materials/upload` | multipart：file、title、subject、visibility | 资料 ID、文件名、大小、sha256、解析状态 | ✅ 已实现 |
| GET | `/materials` | subject、limit | 列表 | ✅ 已实现 |
| GET | `/materials/{id}` | — | 资料详情 | ✅ 已实现 |
| GET | `/materials/{id}/blocks` | — | 文本块：`idx`/`page`（**PDF 的真实页码**）/`text`/`char_start`/`char_end` | ✅ 已实现 |
| POST | `/materials/{id}/analyze` | `type`、`provider` | 整理结果（含 `citation_check`，见下） | ✅ 已实现 |
| GET | `/materials/{id}/analyses` | — | 历史整理结果（含模型与 Prompt 版本） | ✅ 已实现 |
| POST | `/materials/{id}/chat` | `question`、`top_k`、`provider` | SSE：`progress` / `delta` / `done`（含 `sources`/`citations`）/ `error` | ✅ 已实现 |
| GET | `/materials/search` | q、subject、top_k | 片段 + 出处定位 | ✅ 已实现 |
| POST | `/materials/search` | JSON：`q`/`subject`/`top_k` | 同上（与 GET 等价） | ✅ 已实现 |
| POST | `/materials/{id}/split-questions` | `import_to_bank`（是否直接入库为待审草稿） | 切出的题目列表（题号/题干/选项/分值/题型）与入库的题目 id | ✅ 已实现 |
| POST | `/materials/{id}/share` | `scope`(private\|class\|subject)、`target_id`（班级 id 或学科名） | 共享结果（可见范围、共享人、记录 id） | ✅ 已实现 |
| GET | `/materials/{id}/shares` | — | 共享历史（谁、何时、共享给谁） | ✅ 已实现 |
| DELETE | `/materials/{id}` | — | 软删除结果（原件与解析保留，可恢复） | ✅ 已实现 |
| POST | `/materials/{id}/restore` | — | 恢复结果 | ✅ 已实现 |

**共享与删除约定**

- **未成年人保护**：共享范围只有 `private` / `class` / `subject`，**不提供"公开到互联网"的选项**；
  共享记录只增不改，可追溯"这份资料被谁共享给了谁"。
- **原件不可改**：软删除只标记 `deleted_at` + `visibility=deleted`，原件文件与解析结果都保留，
  `POST /materials/{id}/restore` 可恢复；列表默认过滤已删除的，`GET /materials?include_deleted=1` 才看得到。
- 权限：只有**上传者本人或教师**能分享/删除他人资料，越权返回 `code=10003`（HTTP 403）。
- 当前用户（**临时方案**，认证域落地后只改 `backend/app/core/auth.py` 一处）：
  请求头 `X-Student-Id`（用户标识，缺省 `dev`）、`X-Role`（`student` / `teacher`，缺省 `student`）。

**切题（`POST /materials/{id}/split-questions`）**

- 切分规则是确定性的（`edagent/tools/question_splitter.py`）：题号（`1.` `1、` `（1）` `第1题`）、
  选项（`A.` `A、`）、分值（`（5分）`）、题型（有选项 → 单选/多选，含空 → 填空，否则解答）；
  大题标题（如"一、选择题（每题 3 分）"）不当成题目；
- 切出来的题**原文里没有答案**：`import_to_bank=true` 时入库为 `draft` 草稿（允许缺答案），
  但**审题通过前必须补齐答案**（`POST /questions/{id}/review` 会拒），补齐并审过后才能进卷。

**引用逐字校验（资料不臆造红线）**

- 文本块的 `text` 是原文的精确切片：`original[char_start:char_end] == text`，检索出处与引用定位都以此为准。
- 整理结果里每条知识点/疑难点的 `evidence` 必须能在原文逐字找到（允许空白差异，区间仍指向原文真实位置）；
  **找不到原文依据的要点直接剔除**，不允许"意思差不多"就保留。
- 保留的要点带 `citations[]`（`quote`/`block_index`/`char_start`/`char_end`）；被剔除的要点记在 `citation_check.dropped_points`
  （`field`/`name`/`reason=evidence_not_in_source`/`quotes`），界面应展示剔除数量与原因。
- 已知局限：引用必须落在单个文本块内，跨块引用按"无法定位"剔除。

**基于资料问答（`POST /materials/{id}/chat`，SSE）**

| 事件 | 载荷 | 说明 |
| --- | --- | --- |
| `progress` | `{"stage":"retrieve","percent":40,"hits":n}` | 检索完成，进入生成 |
| `delta` | `{"text":"..."}` | 回答增量 |
| `done` | `{"ok":true,"answer":"...","sources":[...],"citations":[...],"unverified_quotes":[...]}` | 完成；`sources` 是检索命中片段（带 `char_start`/`char_end`），`citations` 是模型引用且逐字校验通过的原文 |
| `error` | `{"code":90001,"message":"..."}` | 失败（内容拦截 90003、限流 90004 同理） |

- 检索无命中时**不调模型**：`delta` + `done` 直接返回兜底回答，`sources` 为空。
- 模型引用必须逐字来自原文：定位不到的引用不给出处，只在 `unverified_quotes` 里列出原句。

## 3. 作业与批改域

> 归属：**B**（后端实现 + 前端页面）；A 提供 AI 底座、评分规则模板与依据数据结构（见 `docs/plan/A-03-批改域支持.md`）。
> 2026-12-31 起 B 线暂由 A 代做，接口与字段仍按本节执行。

| 方法 | 路径 | 请求要点 | 响应要点 | 状态 |
| --- | --- | --- | --- | --- |
| POST | `/assignments` | 班级、题目列表、满分 | 作业 ID | ✅ 已实现 |
| GET | `/assignments` | 可选 `class_id`、`subject`、`limit` | 作业列表（摘要，不含标准答案） | ✅ 已实现 |
| GET | `/assignments/{id}` | — | 作业与题目（**不含标准答案**，学生端不外泄答案） | ✅ 已实现 |
| POST | `/assignments/{id}/submissions` | JSON：`answers`（题号 → 作答）、可选 `idempotency_key` | 提交 ID、批改任务 ID | ✅ 已实现 |
| GET | `/grading-tasks/{id}` | — | 状态、进度、是否降级 | ✅ 已实现 |
| GET | `/grading-tasks/{id}/result` | — | 总分、客观题明细、主观题参考分与区间、解析 | ✅ 已实现 |
| GET | `/grading-tasks/{id}/details` | — | 逐步评分依据（评分要点 + 命中证据） | ✅ 已实现 |
| POST | `/grading-results/{id}/review` | 教师复核：修正分、评语 | 复核后结果（留痕） | ✅ 已实现 |
| GET | `/error-book` | 知识点、状态过滤 | 错题列表 | ✅ 已实现 |
| POST | `/error-book/{id}/redo` | — | 重做记录 | ✅ 已实现 |

**批改域行为约定**

- **幂等提交**：`POST /assignments/{id}/submissions` 带 `idempotency_key` 时，重复提交返回 `code=30001`
  （并带上已存在的 `submission_id`），不会重复批改、也不会把样本量刷高。
- **判分分层**：客观题走确定性工具（`app/modules/grading/grader.py`，规则编号见
  `docs/structured/grading-rules.json`）；主观题走 AI 参考分，**模型不可用时降级为规则分并标
  `degraded=true`**，不给"看起来像 AI 判的"假结果。
- **证据必须逐字**：模型给的命中证据要能在学生作答里逐字找到，否则该要点按**未命中**处理
  （宁可少给分，也不留下查无出处的依据）。
- **复核不覆盖**：教师复核以**新增**一条 `source=teacher` 记录留痕，原 `rule`/`ai` 记录保留；
  `GET /grading-tasks/{id}/details` 返回 `details`（汇总口径，同一题同一要点只取一条，
  优先级 teacher > ai > rule）与 `history`（全部记录）。
- **学情联动**：批改完成后按题写入学习事件（幂等键 `grading:{结果ID}:{题号}`），
  学情域据此计算掌握度。

**评分依据结构（`grading_details`，A 冻结，B 照此实现）**

每一条得分都必须能回溯到依据，不允许只给总分。

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `item_no` | int | 题号 |
| `point` | string | 评分要点（如"写出对称轴公式"） |
| `hit` | bool | 该要点是否命中 |
| `evidence` | string | 命中证据：**必须逐字来自学生作答文本**；未命中时为空 |
| `score` / `full_score` | number | 该要点得分与满分 |
| `rule_id` | string | 规则编号（对应 `docs/structured/grading-rules.json`） |
| `source` | string | `rule`（规则判分）\| `ai`（模型参考分）\| `teacher`（教师复核） |

**批改结果关键字段（`grading-results`）**

| 字段 | 说明 |
| --- | --- |
| `total_score` / `full_score` | 总分与满分 |
| `objective` | 客观题明细（题号、答案、判分规则、得分） |
| `subjective` | 主观题：`reference_score`（参考分）、`score_range`（区间）、`pending_review`（**必须为 true**） |
| `review` | 教师复核：修正分、评语、复核人、复核时间；**正式成绩以复核为准** |
| `degraded` | 模型不可用时为 true，并说明降级原因 |
| `ai_provider` / `ai_model` | 参考分出自哪个 provider 与模型（**留痕**，界面要写明"AI 判分 · 模型名"） |

### 3.1 图片批改（拍照上传作业，2027-01-01 新增）

> 形态参考作业帮 / 学而思：**拍照上传 → 识别题目与作答 → 判分打分 + 讲解解析 + 举一反三**。
> 模型用多模态（MiniMax M4 实测：首轮合规、6.6s），参考分仍需教师复核。

| 方法 | 路径 | 请求要点 | 响应要点 | 状态 |
| --- | --- | --- | --- | --- |
| POST | `/grading/images` | multipart：`image`（必填）、`subject`、`grade` | `{id, status}`（立刻返回，后台批改） | ✅ 已实现 |
| GET | `/grading/images/{id}` | — | `{id, status, result}`（result 见下） | ✅ 已实现 |
| GET | `/grading/images` | limit | 本人的图片批改列表 | ✅ 已实现 |

**结果结构（`result`）**

| 字段 | 说明 |
| --- | --- |
| `total_score` / `full_score` / `score_rate` | 总分、满分、得分率 |
| `questions[]` | 每题：`item_no`/`stem`（题干）/`knowledge_point`/`answer`（标准答案）/`student_answer`（识别出的学生作答）/`score`/`full_score`/`correct`/`analysis`（**讲解**：解题思路 + 易错点）/`error_type`（错因，取值同 `grading-rules.json`） |
| `summary` | 整体表现评语 |
| `suggestions[]` | 下一步怎么练（可执行建议） |
| `practice[]` | **举一反三**：同类变式题建议（`title`/`hint`） |
| `degraded` / `ai_provider` / `ai_model` / `degrade_reason` | 是否降级、参考分出自哪个模型 |
| `recognition_warning` | 图片识别可能不准的提醒（**必须展示**，让学生核对原图） |

**约定**

- 图片**只属于本人**：列表与详情都按 `student_id` 过滤，他人访问一律 404；
- 图片本身**不入模型留痕**（`model_runs.input_snapshot` 里以 `[图片]` 占位），避免 base64 把库撑爆；
- 识别不到题目时如实返回 `status=failed` 与原因，不编题；
- 判分口径与文字批改一致：客观题按规则判分、主观题给参考分且**证据要来自图片识别出的作答原文**。

## 4. 组卷与题库域

| 方法 | 路径 | 请求要点 | 响应要点 | 状态 |
| --- | --- | --- | --- | --- |
| GET/POST | `/questions` | 筛选（学科/状态/题型/知识点）或录入（题干、选项、答案、分值、难度、知识点） | 题库列表 | ✅ 已实现 |
| GET | `/questions/{id}` | — | 题目详情（含解析、知识点、难度、审题状态、**`figure` 配图**、`images` 原图路径数组） | ✅ 已实现 |
| POST | `/questions/extract-pdf` | multipart：`file`(PDF)、`subject`、`use_ai`(默认 true) | 提取预览（不落库）：规则切题 + AI 结构化整理（题干/选项/答案/知识点）+ 审计；返回 `items[]`、`images[]`、`ai{used,fallback,degraded}` | ✅ 已实现 |
| POST | `/questions/import-pdf` | multipart：`file`(PDF)、`subject`、`material_id`、`created_by`、`use_ai`(默认 false) | 一次导入：切题 → AI 标准化（`use_ai=true`，失败自动回退规则）→ 去重 → PDF 原图**无损**抽取与题号绑定；返回 `imported`/`rejected`/`duplicates`/`images`/`audits[]`/`ai` | ✅ 已实现 |
| POST | `/questions/import-docx` | multipart：`file`(DOCX)、`subject`、`material_id`、`created_by` | 一次导入 DOCX：切题 → 标准化 → 去重 → `word/media` 原字节流无损抽取与段落题号绑定 | ✅ 已实现 |
| GET | `/questions/matrix` | — | 题库矩阵统计（学科/题型/难度/知识点/状态/配图数），组卷直查、零模型调用 | ✅ 已实现 |
| GET | `/questions/audit` | `subject`、`limit` | 题库错误校验巡检：`by_code`（MISSING_FORMULA/MISSING_OPTIONS/MISSING_FIGURE/FIGURE_BINDING）、`items[]` 逐题 `issues` | ✅ 已实现 |
| GET | `/questions/{id}/images` | — | 题目原图资产列表（原格式、原字节数、原像素宽高、`sha256`、下载地址） | ✅ 已实现 |
| GET | `/question-images/{id}/raw` | — | 下载题库原图（按原始字节流返回，不缩放、不重编码） | ✅ 已实现 |
| POST | `/questions/generate` | 知识点、难度、数量、题型、`provider`、`with_figure`（是否配图）、`figure_mode`(auto\|coordinate\|geometry) | `questions[]`（入库待审）、`rejected[]`（自检未过，**不入库**）、`figure_rejected[]`（图没过校验，**去掉图但题目入库**） | ✅ 已实现 |
| GET | `/questions/{id}/selfcheck` | — | 自检结果（答案自洽/查重/难度/分值） | ✅ 已实现 |
| POST | `/questions/{id}/review` | `reviewer`、`conclusion`(pass\|reject)、`comment`、可选修改 | 题目 + 审题记录 | ✅ 已实现 |
| POST | `/questions/{id}/explain` | 可选 query `with_figure`(默认 true) | 题目解析：`answer`/`summary`/`steps[]`/`pitfalls[]`/`knowledge[]` + `figure`（`spec` 与 `computed`，figure-spec@2.0 `kind=diagram`）；配图经 `figure.engine` 校验不过则 `figure=null` 且 `degraded=true` + `reason` | ✅ 已实现 |
| POST | `/papers/compose` | `title`、`subject`、`blueprint`（题型配额、难度配比、知识点范围） | 试卷草稿（题号、分值） | ✅ 已实现 |
| GET | `/papers` | subject、limit | 试卷草稿列表 | ✅ 已实现 |
| GET | `/papers/{id}` | — | 试卷草稿预览 | ✅ 已实现 |
| POST | `/papers/{id}/export` | `format`(docx\|md)、`include_answers` | 文件名与下载地址 | ✅ 已实现 |
| GET | `/exports/{filename}` | — | 导出文件下载 | ✅ 已实现 |

**组卷域行为约定**

- **题目先审后用**：题目入库即 `draft`，只有 `reviewed` 的题能被组卷抽到；审题记录只增不改。
- **工具优先于模型**：AI 出题走结构化输出 + 逐题确定性自检（答案与选项自洽、分值、难度、查重），
  不合格的题**不入库**，只在 `rejected[]` 里给出原因。
- **配比不足不凑数**：可用题不够时返回 `code=40002`，`data.shortfall` 列出每个题型缺多少。
- **难度配比**用最大余数法分配到各难度档，总题数守恒；某难度的题不够时从其他难度补齐
  （小题数下比例很难卡死），实际分布见 `difficulty_actual`，目标比例见 `difficulty_target`；
  同一题型内按知识点轮转取题，尽量覆盖不同知识点。
- 导出格式当前支持 `docx`、`md`（`pdf` 需要外部转换器，暂不支持）；导出留痕写 `paper_exports`。
  **当前限制**：导出件里 LaTeX 以源码形式保留（`md` 可读；`docx` 尚未转 Word 公式），
  **配图暂不进导出件**（图只在 Web 端渲染），这两条已登记在缺陷表。

**理科题目的 LaTeX 约定（2026-12-31 起）**

- 理科（数学/物理/化学）题目的**题干、选项、答案、解析**里，数学表达式必须写成 LaTeX：
  行内 `$...$`、独立成行 `$$...$$`；分数用 `\frac{a}{b}`，根号用 `\sqrt{x}`，
  上下标用 `x^{2}`、`a_{1}`，函数名写 `\sin`、`\log`（斜体不写）。
- 后端出题提示词已强制该口径，并有**确定性校验**：理科题出现"裸公式"（如 `x^2`、`1/2`、
  `√2`、未包裹的字母+数字组合）时判不合格并说明原因；
- 题目同时保留 `stem_plain`（去 LaTeX 的纯文本），用于检索、朗读与纯文本导出；
- 前端用 KaTeX 渲染 `$...$`；**docx/md 导出保留 LaTeX 源码**（`md` 直接可读，
  `docx` 里是 LaTeX 文本，尚未转 Word 公式——见缺陷登记）。

**题目配图（figure）**

- 题目可带一张图，字段 `figure`（结构见 `docs/structured/figure-spec.json`）：
  坐标系 + 多条函数 + 点/线段/多边形/圆 + 标注，全部是**确定性计算**的结果；
- 出题时模型可以给出图的意图（表达式、点坐标、几何描述），但**必须过确定性校验**
  （表达式可解析、坐标在视窗内、答案与标注自洽）才允许带图；校验不过就**去掉图**
  （题目照常入库），并在响应的 `figure_rejected[]` 里说明原因——宁可没图，也不要图与题不符；
- 带图题目在组卷、预览、批改反馈与错题本里都要渲染出来。

## 5. 教学工具域

> 归属：函数图/几何图/可动函数图 → **B**（前端渲染 + 工具接口扩展；`function_graph` 工具已冻结在 A 侧共享）；虚拟外教的**对话编排与语音（TTS/ASR）→ A**，外教**界面 → B**（见 `docs/plan/A-02-虚拟外教编排与语音.md`）。

| 方法 | 路径 | 请求要点 | 响应要点 | 状态 |
| --- | --- | --- | --- | --- |
| POST | `/tools/function-graph` | `expr`、`xmin`、`xmax`、`label`、`samples`、可选 `params`（可调参数：名字/值/区间/步长） | `graph_spec`（`points`/`zeros`/`key_points`/`axes`/`tool_version`）+ `params` + `evaluated_expr` | ✅ 已实现 |
| POST | `/tools/geometry-figure` | `kind`（triangle/rectangle/circle/angle/line）+ 结构化参数 | `graph_spec`（`points`/`edges`/`labels`/`axes`） | ✅ 已实现 |
| POST | `/tools/figure` | **统一图形规格**（见 `docs/structured/figure-spec.json`）：`kind`、`axes`、`functions[]`、`points[]`、`segments[]`、`polygons[]`、`circles[]`、`annotations[]`、`marks[]` | 算好的图：`functions[].points/zeros/key_points`、`intersections`、`ticks`、`tool_version` | ✅ 已实现 |
| POST | `/tools/figure/from-text` | 题干文本、`subject`、`figure_mode`(auto\|coordinate\|geometry) | 推断出的图 spec（含 `degraded`/`reason`）；推不出来就返回 `code=10002` | ✅ 已实现 |
| GET | `/tutor/voices` | — | 音色表：`voice_id`/`name`/`gender`/`speed`/`pitch`/`levels`/`description`；本人克隆音色带 `cloned=true`/`status` | ✅ 已实现 |
| POST | `/tutor/voices/clone` | multipart：`sample`（声音样本）、`name`、`consent`（**必填为真**）、`consent_note`、`prompt_text`（样本转写文本，可选） | 克隆档案：`id`/`voice_id`/`status`(pending\|ready\|failed)/`sample_seconds`/`degraded`/`reason` | ✅ 已实现 |
| GET | `/tutor/voices/{id}` | — | 克隆音色状态（仅本人可见） | ✅ 已实现 |
| DELETE | `/tutor/voices/{id}` | — | 删除克隆音色（连同样本文件） | ✅ 已实现 |
| GET | `/tutor/levels` | — | 难度档位：`level`(`basic`/`zhongkao`/`gaokao`)/`name`/`max_sentence_words`/`strictness`/`topics` | ✅ 已实现 |
| POST | `/tutor/sessions` | `subject`(默认 english)、`level`、`voice_id` | 会话：`id`/`level`/`level_name`/`voice_id`/`topic`/`topic_index`/`topics`/`turns_count`/`max_turns`/`status` | ✅ 已实现 |
| GET | `/tutor/sessions/{id}` | — | 同上（会话状态） | ✅ 已实现 |
| POST | `/tutor/sessions/{id}/turns` | `text` 或 `audio_ref`（二选一） | 见下方「一轮对话响应」 | ✅ 已实现 |
| POST | `/tutor/sessions/{id}/turns/stream` | 同上 | SSE：`progress` / `delta` / `done` / `error` | ✅ 已实现 |
| POST | `/tutor/sessions/{id}/voice` | `voice_id` | 切换后的会话状态（**即时生效**） | ✅ 已实现 |
| POST | `/tutor/sessions/{id}/level` | `level` | 切换后的会话状态（手动切完**锁定**，不再自动升降） | ✅ 已实现 |
| POST | `/tutor/sessions/{id}/finish` | — | 结束后的会话状态（`status=finished`，结束后不可再发轮次） | ✅ 已实现 |
| GET | `/tutor/audio/{filename}` | — | 取回语音合成的音频文件（只允许音频目录内的文件） | ✅ 已实现 |

**教学工具域行为约定**

- **可动函数图**：表达式里可带参数（`a*x**2 + b*x + c`），`params` 给出名字/当前值/区间/步长；
  服务端把参数代入后再采样，响应同时给回**符号表达式** `expr`、代入式 `evaluated_expr`
  与参数表 `params`，前端滑块拖动时只改参数值再取一次图。
- **几何示意图**：前端只渲染不计算，服务端把图形算成 `points` / `edges` / `labels` / `axes`；
  不支持的图形返回 `code=10001`。
- **复合图（`/tools/figure`）**：一张图里可以有坐标系、多条函数、点、线段、多边形、圆、
  标注与直角标记；服务端负责采样、零点、关键点、**函数两两交点**与刻度建议，
  前端只按算好的数据画 SVG。函数颜色用**语义色名**（`primary`/`accent`/…），
  由前端映射到当前主题令牌——同一张图在四套配色下都协调。
- **从题干推图（`/tools/figure/from-text`）**：先按确定性规则抽表达式与几何描述，
  抽不到再问模型；模型给的结果**必须**再过一遍确定性校验才能返回，
  失败则如实返回降级原因（`degraded=true`），不返回半成品图。

**难度自适应（确定性规则，不交给模型拍板）**

- 连续 2 轮出现 `severity=must` 的纠错 → 降一档；连续 3 轮没有任何纠错 → 升一档（`basic` ⇄ `zhongkao` ⇄ `gaokao`）。
- 被边界守卫拦截的轮次（如学科问题转交）**不计入**升降信号。
- 手动调过难度（`/level`）后锁定为手动模式，不再自动升降；每次升降写一条 `tutor_level_events`（`reason`：`manual` / `error_streak` / `clean_streak`）。

**一轮对话响应（`data`）**

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `session_id` / `turn_idx` | string / int | 会话与轮次序号（从 1 起） |
| `reply` | string | 外教英文回复（**先自然回应，纠错放最后**） |
| `follow_up` | string | 一句自然追问，把对话接下去（自然交流的关键，界面要显示） |
| `corrections` | array | 纠错项：`original`/`corrected`/`error_type`(`grammar`\|`vocabulary`\|`word_order`\|`pronunciation`)/`severity`(`must`\|`suggest`\|`minor`)/`note`（中文说明） |
| `topic` / `topic_index` | string / int | 当前话题与序号（话题清单驱动，聊够自动推进） |
| `level` / `voice_id` | string | 当前难度与音色（可能被自动调整） |
| `audio_ref` | string \| null | 语音合成结果；**未接入语音服务时为 null** |
| `degraded` / `degrade_reason` | bool / string | 降级标注（模型降级或无语音服务），界面必须展示 |
| `guard` | string | 边界守卫命中说明：`subject_question` 表示学科问题被转交批改链路 |
| `encourage` | string | 一句中文鼓励 |
| `tts_tool_version` | string | 工具版本留痕 |

**边界与错误**

| 场景 | 行为 |
| --- | --- |
| 学科问题（如"这道数学题怎么做"） | **不调模型**，返回 `guard=subject_question` 与转交提示，`corrections` 为空 |
| 空输入 / 超过 400 字 | 10001 参数错误 |
| 命中配置的拦截模式 | 90003 内容安全拦截 |
| 语音识别置信度不足 | 50002，提示改用文字输入 |
| 音色不存在 | 50002 |
| 会话满 20 轮 | 会话置为 `finished`，返回 10001 提示新建会话 |
| 会话已结束（`finished`）后再发轮次或再结束一次 | 10001，提示新建会话 |
| 克隆音色不属于本人 / 未就绪 | 50002（音色不可用） |

**声音克隆约定（未成年人保护优先）**

- 克隆前必须确认 `consent=true`：**只允许克隆本人声音或已获授权的素材**，授权声明随档案留痕；
- 克隆音色**只属于本人**，不随班级共享；别人的会话引用该音色 → 50002；
- 样本音频落盘在本地，`DELETE /tutor/voices/{id}` **连同样本一起删**；
- 样本太短（默认 < 3 秒）直接拒（10001）；
- 没接入克隆服务时**不假装成功**：档案 `status=failed` 并写明原因，界面如实展示；
- 界面必须把克隆音色标出来（`cloned=true` + 名称），让学生知道这不是"真人外教"。

**流式外教对话（`POST /tutor/sessions/{id}/turns/stream`）**

| 事件 | 载荷 | 说明 |
| --- | --- | --- |
| `progress` | `{"stage":"thinking"}` | 外教正在组织回答 |
| `delta` | `{"text":"..."}` | 回复文本分片（**已通过结构校验**的内容，保证与最终响应一致） |
| `done` | 一轮对话响应（见上表） | 完成；`corrections` 随 `done` 一起给（先答后纠错，不打断学生） |
| `error` | `{"code":90001,"message":"..."}` | 失败 |

- 刻意**不做"边生成边说"**：外教回复是结构化输出，先校验再出声，避免说错话；
- `delta` 拼起来应等于 `done.reply`（可作为前端断言）。
| 模型不可用 | 退回**规则版追问**（只追问不纠错）并标 `degraded=true`；无 fallback 时 90001 |

## 6. 学情域

> 归属：后端（掌握度算法、事件采集）→ **A**；前端个人页与班级看板 → **B**。A 只读批改域（B）产出的结果字段。

| 方法 | 路径 | 请求要点 | 响应要点 | 状态 |
| --- | --- | --- | --- | --- |
| POST | `/learning-events` | 事件列表（批量）：学生、班级、知识点、题型、对错、难度、错因维度、发生时间、`idempotency_key`（可选） | `accepted`（写入条数）与 `skipped`（幂等键重复被跳过的条数） | ✅ 已实现 |
| GET | `/students/me/mastery` | 学科、学生 | 知识点掌握度、样本量、趋势 | ✅ 已实现 |
| GET | `/students/me/profile` | 学科、学生 | 优势/薄弱/建议 | ✅ 已实现 |
| GET | `/classes/{id}/mastery` | 学科、Top-N | 班级掌握度、薄弱知识点 Top-N | ✅ 已实现 |
| GET | `/classes/{id}/errors` | 学科、归因维度 | 错因分布 | ✅ 已实现 |
| POST | `/classes/{id}/interventions` | 建议、知识点、确认人 | 干预记录（写入即确认） | ✅ 已实现 |
| GET | `/classes/{id}/interventions` | 状态 | 干预建议列表 | ✅ 已实现 |

### 6.1 知识矩阵与学习计划（核心域，2026-12-31 新增）

> 目标：把「做题情况 + 学习进度 + 考点/知识点 + 多标签题库」合成一张**个性化知识矩阵**，
> 再由矩阵推出**预习 / 复习 / 习惯调整**三类计划。
> 口径见 `docs/structured/knowledge-graph.json`（知识点体系、前置关系、归因规则、习惯规则）。

| 方法 | 路径 | 请求要点 | 响应要点 | 状态 |
| --- | --- | --- | --- | --- |
| GET | `/knowledge/points` | `subject`、`stage` | 知识点列表：`id`/`name`/`dimension`/`prereq[]`/`aliases`/`importance` | ✅ 已实现 |
| GET | `/knowledge/graph` | `subject` | 前置关系图：`nodes[]`（含掌握度、样本量、进度）、`edges[]`（前置 → 后继） | ✅ 已实现 |
| GET | `/knowledge/class-matrix` | `class_id`、`subject` | 班级维度矩阵：覆盖率、平均掌握度、薄弱知识点、错因分布（**不含学生个人分数，不做排名**） | ✅ 已实现 |
| GET | `/knowledge/matrix` | `student_id`、`subject`、`dimension` | 矩阵：`cells[]`（`point_id`/`mastery`/`samples`/`progress`/`level`/`tags`）、`summary`（覆盖率、薄弱点、优势） | ✅ 已实现 |
| GET | `/knowledge/diagnoses` | `student_id`、`subject` | 归因：`items[]`（`point_id`/`level`/`causes[]`（`cause_point_id`/`reason`/`confidence`/`rule_id`）） | ✅ 已实现 |
| POST | `/knowledge/plans` | `student_id`、`subject`、`kind`(preview\|review\|habit) | 计划：`items[]`（`type`/`title`/`reason`/`point_ids[]`/`actions[]`/`priority`/`due_hint`） | ✅ 已实现 |
| GET | `/knowledge/plans` | `student_id`、`kind` | 已生成的计划列表 | ✅ 已实现 |
| GET | `/knowledge/mastery-cache` | `student_id`、`subject`、`ttl_seconds` | 看板直读缓存：`cells[]`（掌握度/样本/进度/等级）、`summary`、`cache_hit`；缺失或过期自动回算并刷新 | ✅ 已实现 |

**矩阵怎么算（确定性，可复算）**

- **掌握度**沿用学情域口径（同一套公式，不另立一套）：时效衰减 × 难度系数，样本 < 5 不给数；
- **进度** = 该知识点下**多标签题库**里已练题数 / 有效题数（题库侧的覆盖度，不是学生自己说的）；
- **标签**来自题目的多标签（`question_tags`）：一个知识点带 `标签 = 关联知识点 + 题型 + 难度 + 错因维度`，
  矩阵单元格里带 `tags[]`，供前端筛选与聚类；
- **等级** `level`：`mastery ≥ 85` 熟练 / `≥ 60` 入门 / `> 0` 薄弱 / `null` 样本不足 / `0` 未开始。

**归因怎么判（"做不动点题 → 坐标系没吃透"）**

1. 先定位**失分知识点**（掌握度低且样本足）；
2. 沿 `prereq` 边**向上回溯 2 层**，找同样薄弱的**前置知识点**；
3. 用错因维度交叉验证：该维度命中 `diagnosis_rules` 的 `error_dimensions` 时，
   对应 `suspect_points` 的优先级提升；
4. 输出 `causes[]`：每个候选前置点给出 `reason`（人话解释）、`confidence`（样本量决定）、
   `rule_id`（命中的归因规则编号）；
5. **样本不足的前置点不下结论**（标 `confidence=low` 并提示"先补样本"），不硬编原因。

**三类计划怎么排**

- **预习**（`preview`）：面向还没开始或样本不足、但后面要学的知识点 → 给出它的**前置链**与
  预计前置点数；用于"下节课要学 X，先把 Y、Z 补上"；
- **复习**（`review`）：面向薄弱点与其归因出的前置缺口 → 按「前置优先、薄弱优先、遗忘加权」排序，
  每条给出要复习的知识点与建议动作（重做哪类题、看哪种图）；
- **习惯调整**（`habit`）：由**错因维度分布**驱动（不是知识点），命中 `habit_rules` 给出具体可执行建议，
  例如"审题不清占比高 → 读题两遍并圈条件"。

**掌握度算法（确定性，可复算，不调模型）**

- 只用**作答类**事件（`answer`/`homework`）算掌握度，复习事件不计入样本量，避免刷次数刷分；
- 每条作答权重 = 时效衰减 `0.5 ** (天数/30)` × 难度系数（基础 1.0 / 提高 1.2 / 挑战 1.5）；
  掌握度 = `100 × Σ(正确×权重) / Σ权重`；
- **样本量不足**（某知识点有效作答 < 5 条）时**不给掌握度**（`mastery` 为 null）；
  全部知识点都不足时返回 `code=60001`；
- 趋势 = 最近 3 次作答正确率 − 更早正确率，差 > 15 分记上升、< −15 分记下降；
- **幂等上报**：事件可带 `idempotency_key`，同一个键重复上报会被跳过（响应 `skipped` 计数），
  样本量不会被重复上报虚高——否则掌握度就不可信了；
- 隐私：**不做排名**——输出只面向学生本人与任课教师，不提供班级之间的公开排名。

## 7. 平台配置

| 方法 | 路径 | 说明 | 状态 |
| --- | --- | --- | --- |
| GET | `/meta/providers` | 已启用 Provider（不含密钥） | ✅ 已实现 |
| POST | `/meta/providers/{id}/test` | 连通性测试 | ✅ 已实现 |
| GET | `/meta/tools` | 工具注册表（名称、版本、owner、Schema） | ✅ 已实现 |
| GET | `/meta/health` | 服务与依赖健康度 | ✅ 已实现 |
| POST | `/ai/chat/stream` | 通用流式对话（SSE：progress / delta / done / error） | ✅ 已实现 |
| GET | `/ai/runs` | 模型调用留痕（模型、Prompt、工具版本、耗时、尝试次数、输入输出快照） | ✅ 已实现 |
| GET | `/ai/moderation` | 内容安全命中记录（`direction`=input\|output、命中模式、片段） | ✅ 已实现 |
| GET | `/ai/prompts` | 提示词模板库（名称、版本、归属、工具版本、正文） | ✅ 已实现 |
| GET | `/ai/usage/{user_id}` | — | 当日用量：调用次数（精确）与估算 token | ✅ 已实现 |
| PUT | `/ai/quotas/{user_id}` | `limit_calls`、`limit_tokens`（0 = 该维度不限） | 设置后的用量与限额（**教师权限**） | ✅ 已实现 |

**底座行为约定（各域通用）**

- 触发限流或并发上限：返回 `code=90004`、HTTP 429，`data.kind` 为 `rate` 或 `concurrency`；
- 内容安全：输入与模型输出双向过滤，命中写 `moderation_logs` 并返回 `code=90003`，**不降级**；
- 单次模型调用超时（`limits.call_timeout`）按模型不可用处理：有 fallback 走降级并标注，否则 90001；
- 留痕 `model_runs.status`：`success` | `degraded` | `failed` | `blocked`（输出被安全策略拦截）。

**配额与成本**

- 调用次数是**精确**计数（每次模型调用记 1 次，含失败与降级）；**token 是估算值**
  （中文 1 字 ≈ 1 token、英文数字 4 字符 ≈ 1 token），接口返回 `tokens_estimated=true`；
- 限额默认取 `config.yaml` 的 `quota.daily_calls_per_user` / `daily_tokens_per_user`（0 = 不限），
  教师可用 `PUT /ai/quotas/{user_id}` 给单个用户单独设置；
- 自然日按 UTC 计；超额时返回 `code=90005`（HTTP 429），`data.kind` 为 `calls` 或 `tokens`，
  **不静默截断**——宁可明确告诉学生"今天用完了"，也不要偷偷少答一题。

**提示词模板库**

- 提示词集中存放在 `prompt_templates`（名称 + 版本 + 正文），启动时自动写入内置版本；
  各域调用前从库里取模板，**库里没有才回落内置模板**（开箱即用）。
- 模板用 `{{变量}}` 占位；渲染时缺变量直接报 10001（宁可不发请求，也不把占位符原样发给模型）。
- `model_runs.prompt_version` 记录的就是模板版本号，因此"当时用的哪版提示词"可追溯（当前版本：
  `materials-summary@v1`、`materials-chat@v1`、`tutor-turn@v1`、`question-generate@v1`）。

**模型接口协议（OpenAI 兼容，不绑定厂商）**

- `POST {base_url}/chat/completions`，请求体 `model`/`messages`/`stream`/可选 `response_format`；
- 结构化任务用 `response_format={"type":"json_schema","json_schema":{"name":"response","schema":{...},"strict":true}}`；
- 流式按 `data: {...}` 分块返回，`data: [DONE]` 结束；`choices[0].message.content` 取文本；
- 地址、模型名、密钥全在 `config.yaml` 里填，密钥支持 `${ENV_VAR}`；代码里没有任何厂商默认地址。

**语音服务协议（A 自定义，不绑定厂商）**

| 用途 | 请求 | 响应 |
| --- | --- | --- |
| 语音合成 TTS | `POST {base_url}/tts`，`{"text","voice_id","speed"}` | 二进制 `audio/wav`（落盘后返回 `audio_ref`）或 JSON `{"audio_ref":"..."}` |
| 语音识别 ASR | `POST {base_url}/asr`，`{"audio_ref"}` | JSON `{"text","confidence"}`（0~1） |
| 声音克隆 | `POST {base_url}/voices/clone`，`{"sample_ref","name","voice_id","prompt_text"}` | JSON `{"voice_id","status":"ready\|pending\|failed","seconds","error"}` |

- 克隆得到的 `voice_id` 直接用于 `POST {base_url}/tts`；
- **`prompt_text`（样本转写文本）** 建议传：有它引擎能走"参考音频+文本"的克隆（相似度明显更好），没有就退回只靠参考音频的跨语种克隆；
- 已实现适配器：`tools/voice_adapter_cosyvoice.py`（把本协议翻译成 CosyVoice 的 `/inference_zero_shot` /
  `/inference_cross_lingual`，并把上游返回的**裸 int16 PCM** 包成 WAV）；部署见 `deploy/voice-service.md`；
- 合成失败 → 降级为纯文本并在响应里标 `degraded` + 原因；识别置信不足 → 50002 提示改用文字输入，**不猜内容**；
- 接入本地参考服务（`tools/local_voice_server.py`）时把 `tutor.tts_reference` / `tutor.asr_reference` 打开，
  响应会明确标注"占位音频 / 回显输入"，不会让人误以为是真实识别与合成。

**本地参考服务（用于在没有真实接口时验证真实 HTTP 链路）**

| 脚本 | 协议 | 用途 |
| --- | --- | --- |
| `tools/local_model_server.py` | OpenAI 兼容 | 按 `json_schema` 生成合法 JSON，可跑通结构化任务与 SSE |
| `tools/local_voice_server.py` | 上面的语音协议 | 返回真实可播放 WAV；ASR 回显并标注 |

启动：`backend\.venv\Scripts\python.exe tools/local_model_server.py --port 8020`；
`config.yaml` 里把 `providers[].base_url` 指向 `http://127.0.0.1:8020/v1` 即可。
端到端测试见 `backend/tests/local/`，跑的是真实网络调用。

---

## 8. 变更记录

| 版本 | 日期 | 变更 | 提出/确认 |
| --- | --- | --- | --- |
| v0.1 | 2026-12-30 | 初版契约，覆盖五大域与底座 | A 起草 / 待 B 确认 |
| v0.1.1 | 2026-12-30 | 标注各域归属（v3 分工）：批改域与外教界面归 B，外教编排与语音归 A，学情后端归 A | A 起草 / 待 B 确认 |
| v0.1.2 | 2026-12-30 | AI 底座落地：`/ai/chat/stream`（SSE）与 `/ai/runs`（调用留痕）转已实现；工具注册表增加 owner 字段 | A |
| v0.1.3 | 2026-12-30 | 外教补 `POST /tutor/sessions/{id}/finish`；写明难度自适应规则（连续 2 轮 must 降档 / 连续 3 轮无纠错升档 / 守卫轮次不计）；参数校验失败统一返回 `code=10001`（HTTP 422） | A |
| v0.1.4 | 2026-12-30 | 内容安全闸门（输入/输出双向 + `moderation_logs` + `GET /ai/moderation`）、并发与限流（90004）、单次调用超时；`model_runs.status` 增加 `blocked` | A |
| v0.1.5 | 2026-12-30 | 资料域接口状态更新为实际实现；新增引用逐字校验约定（`citations` / `citation_check`，无原文依据的要点剔除）；分块器保证区间为原文精确切片 | A |
| v0.1.6 | 2026-12-30 | 资料域补 `POST /materials/{id}/chat`（SSE 流式问答 + 两层引用：`sources` 检索命中 / `citations` 逐字校验通过） | A |
| v0.1.7 | 2026-12-30 | 组卷与题库域落地：题库 CRUD、AI 出题（自检不过不入库）、自检、审题（先审后用）、组卷配比、docx/md 导出 | A |
| v0.1.8 | 2026-12-30 | 学情域落地：事件采集、掌握度算法（样本不足不给数）、个人画像、班级看板与错因分布、干预建议（教师确认后下发） | A |
| v0.1.9 | 2026-12-30 | 写明模型接口协议（OpenAI 兼容）与语音服务协议（TTS/ASR）；补本地参考服务（`tools/local_model_server.py`、`tools/local_voice_server.py`）与真实 HTTP 端到端测试 | A |
| v0.1.10 | 2026-12-30 | 资料域补共享与软删除：`POST /materials/{id}/share`、`GET /materials/{id}/shares`、`DELETE /materials/{id}`（软删）、`POST /materials/{id}/restore`；写明当前用户临时方案（`X-Student-Id` / `X-Role`）与"无公开范围"的未成年人保护约定 | A |
| v0.1.11 | 2026-12-30 | 提示词模板库：新增 `prompt_templates` 表与 `GET /ai/prompts`；资料/外教/组卷三域改用模板渲染，`model_runs.prompt_version` 与模板版本一一对应 | A |
| v0.1.12 | 2026-12-30 | 配额与成本：新增 `usage_quotas` 表、`GET /ai/usage/{user_id}`、`PUT /ai/quotas/{user_id}`（教师权限）；超额返回 90005；token 为估算值并在接口标明 | A |
| v0.1.13 | 2026-12-30 | 题目切分工具（`question_splitter`，A 冻结共享件）+ `POST /materials/{id}/split-questions`（入库为待补答案的草稿，审题通过前必须补答案）；学情事件支持 `idempotency_key` 去重上报 | A |
| v0.1.14 | 2026-12-30 | 声音克隆（`voice_profiles` + 四个接口 + 克隆协议 + 授权留痕与仅本人可用）；外教回复 SSE（`turns/stream`）；自然交流（`follow_up` + 提示词 v2：先答后纠错/追问/少打断）；PDF 按 layout 提取并带真实页码 | A |
| v0.1.15 | 2026-12-31 | 克隆协议补 `prompt_text`（样本转写文本，提升克隆相似度）；新增 CosyVoice 适配器 `tools/voice_adapter_cosyvoice.py` 与 GPU 部署文档 `deploy/voice-service.md` | A |
| v0.1.16 | 2026-12-31 | 批改域落地（原属 B 线，B 暂由 A 代做）：作业布置/详情/提交（幂等键）、批改任务、结果、逐步依据（details+history）、教师复核留痕、错题本与重做；主观题参考分一律待复核，证据必须逐字来自作答 | A |
| v0.1.17 | 2027-01-01 | 补 `GET /assignments`（可选 `class_id`/`subject`/`limit`），返回作业摘要列表（不含标准答案），闭环 O-13；新增 `GET /knowledge/mastery-cache`（看板直读缓存，缺失/过期自动回算），闭环 O-17 | A |
| v0.1.18 | 2027-01-02 | 题库搭建（一次读题、组卷零重复读题）：新增 `POST /questions/import-pdf`（切题→标准化→去重校验→PDF 内嵌图片原始字节流无损抽取与题号绑定）、`GET /questions/matrix`（题库矩阵直查）、`GET /questions/{id}/images`、`GET /question-images/{id}/raw`；`questions` 增 `source_hash`/`image_paths`，新增 `question_images` 表 | A |
| v0.1.19 | 2027-01-02 | 题库批量导入：新增 `POST /questions/import-docx`（DOCX 内嵌图片原始字节流无损抽取与段落题号绑定）、`edagent/tools/docx_images.py` 与批量导入脚本 `tools/import_papers_batch.py`；从百度网盘导入数学、物理各 10 套原始试卷（20 份） | A |
| v0.1.20 | 2027-01-02 | 题目解析（图文结合）：新增 `POST /questions/{id}/explain`（结构化讲解 + 自动配图）；`figure-spec` 升 2.0.0：新增 `diagram` 类型与 `arrows`/`ellipses`/`polylines`/`fulcrums` 图元、`axes.show`；补静态渲染器 `tools/figure_svg.py` 与效果图脚本 `tools/render_explain_cards.py` | A |
| v0.1.21 | 2027-01-02 | 题干提取与题库校验增强：新增 `POST /questions/extract-pdf`（规则切题 + AI 结构化标准化预览）与 `GET /questions/audit`（漏公式/漏选项/漏图/题图绑定巡检）；`POST /questions/import-pdf` 支持 `use_ai`；`GET /questions/{id}/selfcheck` 增加 `issues` 与三项内容完整性检查；`POST /questions/{id}/explain` 配图改用「确定性构图模板 → 原图叠加 → 模型兜底」三级策略，返回 `figure.mode` | A |
