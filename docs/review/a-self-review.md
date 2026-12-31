# A 端自审记录（2026-12-31）

> 自审人：A（`TvT210`）　范围：A 侧后端全部域 + 共享层 + 组卷页前端 + 契约与 DDL。
> 依据：`docs/项目构想总需求.md` §7 十二条领域红线、`docs/api-contract.md`、`docs/plan/*`。
> 结论：**A 侧可交付**。已知缺口见 `docs/defects.md` 的未解决项（O-xx），已全部登记、不藏。

## 1. 自动化校验结果（可复跑）

| 检查 | 命令 | 结果 |
| --- | --- | --- |
| 后端单测 | `backend\.venv\Scripts\python.exe -m pytest -q` | **88 passed** |
| DDL ↔ ORM 一致 | `python tools/verify_ddl.py` | 一致（19 张表） |
| 契约 ↔ 实现一致 | `python tools/verify_contract.py` | 一致（契约 60 条接口全部对齐） |
| 判分测试集自洽 | `python tools/verify_grading_testset.py` | 通过（7 条规则全覆盖） |
| 前端构建 | `cd frontend; pnpm build` | 通过（首页 + `/papers`） |
| 真实 HTTP 链路 | `backend/tests/local/`（起本地参考服务跑真网络） | 5 项通过 |
| 端到端冒烟 | `python tools/seed_demo.py --all` | 题库 → 资料 → 整理 → 组卷 → docx 导出全通 |

## 2. 十二条领域红线逐条核对

| # | 红线 | 落地方式 | 结论 |
| --- | --- | --- | --- |
| 1 | 资料不臆造 | `citation` 工具逐字校验 evidence；无法定位的要点**直接剔除**并记入 `citation_check.dropped_points` | ✅ |
| 2 | 原件不可改 | 原件只增不改；`DELETE /materials/{id}` 是**软删**（原件与解析结果都保留，可 `restore`） | ✅ |
| 3 | AI 判分需复核 | 判分口径冻结在 `docs/structured/`，主观题 `pending_review=true`，正式成绩以教师复核为准（B 侧实现） | ✅（口径已冻结，实现归 B） |
| 4 | 依据可回溯 | 每条得分/结论都带依据结构（`grading_details`）与原文区间（`citations`） | ✅ |
| 5 | 题目先审后用 | 题目入库即 `draft`；只有 `reviewed` 能进组卷；缺答案的草稿**审题时会拒** | ✅ |
| 6 | 工具优先于模型 | 切题、查重、自检、组卷配比、引用校验全部确定性工具；模型只做生成 | ✅ |
| 7 | 不绑定单一厂商 | Provider/语音服务走可插拔协议，地址与密钥全在 `config.yaml`（`${ENV}` 注入），代码无厂商默认地址 | ✅ |
| 8 | 结构化输出强制校验 | 编排层 Pydantic 校验 + 失败修复重试 + 留痕；未通过不入库 | ✅ |
| 9 | 内容安全必过 | `content_guard` 输入/输出双向过滤，命中写 `moderation_logs` 并返 90003，**不降级** | ✅ |
| 10 | 未成年人保护 | 共享范围只给 private/class/subject（**无公开选项**）；学情只面向本人与教师、**不做排名**；采集最小必要 | ⚠️ 监护人同意留痕待认证域落地 |
| 11 | 隐私与导出 | 当前用户只看本人数据；导出（docx/md）不含密钥与个人信息，留痕 `paper_exports` | ⚠️ 敏感字段加密待做 |
| 12 | 版本留痕 | `model_runs` 记模型/Prompt 版本/工具版本/耗时/输入输出快照；Prompt 版本对应模板库 | ✅ |

## 3. 五个域的 A 侧完成度

| 域 | A 侧交付 | 状态 |
| --- | --- | --- |
| AI 底座 | Provider 抽象、编排层（校验/重试/降级/留痕/闸门/限流/配额）、模板库、本地参考服务 | ✅ |
| 资料域 | 上传解析、整理（引用逐字校验）、检索、问答 SSE、共享权限、软删、切题 | ✅ |
| 组卷域 | 题库、AI 出题（自检不过不入库）、审题、配比抽题、docx/md 导出、组卷页前端 | ✅（前端无自动化测试） |
| 学情域 | 事件采集（幂等去重）、掌握度、画像、班级看板、错因分布、干预建议 | ✅ |
| 外教编排与语音 | 对话状态机、难度自适应、纠错、守卫、HTTP 语音协议、参考服务 | ✅（SSE 流式与 Web Speech 兜底未做） |

## 4. 自审中发现并已修的问题（摘要）

详见 `docs/defects.md`：参数校验破坏统一响应体、分块区间偏 1 字符、旧库缺列 500、难度配比过刚、
样本不足也给掌握度、切题把大题标题当第一题、alembic 配置中文注释读崩。

## 5. 给 B 的接入提示

1. 接口以 `docs/api-contract.md` 为准；`python tools/verify_contract.py` 保证契约与实现不漂移。
2. 判分口径**不要另立**：`docs/structured/` 三个文件 + 契约 §3 就是准绳。
3. 前端只用 `src/lib/api.ts` 的 `USE_MOCK` 开关切换；切了还要改组件 = 契约与 mock 不一致，回来找 A。
4. 冻结层（契约、DDL、types、`components/ui/`、已冻结工具）**只增不改**。
5. B 端评审位：`docs/review/a-self-review.md` 的"结论"栏由 B 填写；缺陷由 B 追加到 `docs/defects.md`。
