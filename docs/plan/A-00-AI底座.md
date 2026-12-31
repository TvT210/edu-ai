# A-00 AI 底座开发计划（负责人 A）

> 关联：`docs/项目构想总需求.md` §4.6 / §6 / §7、`docs/api-contract.md` §7、`docs/sql/02-AI底座.sql`
> 定位：**所有域共用**的模型接入与调用治理层。B 只调用，不修改。

## 已完成

1. **Provider 抽象（不绑定厂商）**
   - [X] 1.1 `LLMProvider` 协议：`complete(messages, json_schema=...)` + `stream(messages)`
   - [X] 1.2 `OpenAICompatibleProvider`：任何兼容 OpenAI 协议的接口都能接入；`base_url / model / api_key` 全来自 `config.yaml`，代码无默认厂商地址
   - [X] 1.3 `MockProvider`：离线确定性返回，单测与本地开发用；入库记录带 `mock` 前缀
   - [X] 1.4 注册表：`get_provider(name)` / `list_providers()`（**不返回密钥**）；未配置时抛 90001
2. **编排层 `Orchestrator`**
   - [X] 2.1 结构化输出：Pydantic 强校验，**失败自动修复重试**（把校验错误回灌给模型）
   - [X] 2.2 降级：Provider 异常 → 有 `fallback` 就走规则版并标 `degraded`，否则抛错，**不静默失败**
   - [X] 2.3 流式：`stream_text` 逐块产出，结束时写一条留痕
   - [X] 2.4 留痕：任务名、模型、Prompt/工具版本、耗时、尝试次数、输入输出快照（截断 2000 字符）
   - [X] 2.5 可注入 Provider（测试与特殊场景）
3. **接口**
   - [X] 3.1 `POST /api/v1/ai/chat/stream`：SSE（progress / delta / done / error）
   - [X] 3.2 `GET /api/v1/ai/runs`：调用留痕查询
   - [X] 3.3 `GET /api/v1/meta/tools`：工具注册表（名称、版本、owner、Schema）
4. **接入方改造**
   - [X] 4.1 资料域 `analyze` 改走编排层（校验 + 重试 + 留痕）；本场景**不降级**——模型不可用直接报 90001
5. **质量**
   - [X] 5.1 编排层单测：成功留痕、校验失败重试、降级、无 fallback 抛错、流式留痕
   - [X] 5.2 接口测试：SSE 事件序列、分析后产生 `model_runs` 记录

## 待办

> 状态说明：`[x]` 已完成；`[ ]` 未完成，「进展」写明已落地到什么程度。

- [X] 6.1 配额与成本：按用户/任务的调用次数与 token 限额（`usage_quotas`）
  - 已落地：编排层上报用量（`usage_sink`）→ 写 `usage_quotas`；调用前检查当日限额，超额返回 90005；
    教师可 `PUT /ai/quotas/{user_id}` 单设限额；`GET /ai/usage/{user_id}` 查用量
  - 口径：调用次数**精确**，token 是**估算**（中文 1 字≈1 token），接口标 `tokens_estimated=true`；
    尚未按班级维度分摊，也未接真实厂商的计费数据
- [x] 6.2 内容安全闸门：上传资料与模型输出双向过滤，命中写 `moderation_logs`
  - `edagent/tools/content_guard.py`：模式来自 `config.yaml` 的 `safety.blocked_patterns`，**不内置词库**；非法正则退化为字面量包含
  - 输入侧 `screen_input`（资料上传、学生输入、通用对话）；输出侧由编排层 `output_guard` 检查，命中一律 90003，**不降级**
  - 命中记录可用 `GET /ai/moderation` 查；流式按块检查，跨块才能拼出的模式拦不住（已在代码与契约里写明）
- [x] 6.3 并发与限流：同一任务的并发上限、超时
  - `edagent/limits.py`：进程内实现（多实例部署换 Redis，接口 `slot(key)` 不变），配置见 `limits.*`
  - 超限返回 90004（HTTP 429）；单次调用超时 `limits.call_timeout` 按模型不可用处理（有 fallback 降级，否则 90001）
- [X] 6.4 Prompt 模板库：按任务集中管理（`prompt_templates`），与留痕里的 `prompt_version` 对应
  - 已落地：`prompt_templates` 表 + `GET /ai/prompts`；资料整理/资料问答/外教轮次/AI 出题四个模板已入库并接入；
    渲染用 `{{变量}}` 占位，缺变量直接报错；库里没有才回落内置模板
  - 未做：B 侧批改域的提示词模板（等 B 的判分口径实现后一起补）
- [X] 6.5 真实模型接入验证：填一个自定义接口，跑通 `/meta/providers/{name}/test` 与一次结构化任务
  - 进展：`tools/local_model_server.py` 提供**本地参考服务**（OpenAI 兼容协议），按 `json_schema` 生成合法 JSON，
    可跑通连通性测试、结构化任务（校验→留痕）与 SSE 流式；`backend/tests/local/` 用**真实 HTTP 调用**验证这条链路
  - 换真实厂商只改 `config.yaml` 的 `base_url`/`model`/`api_key`（`${ENV_VAR}` 注入），代码零改动

## 接入方式（各域必须遵守）

各域不要自己 `Orchestrator(...)`——那样会绕开输出闸门、限流与超时。统一用：

```python
from app.modules.ai.moderation import screen_input
from app.modules.ai.service import ai_call, make_orchestrator

await screen_input(session, text=text, target_type="xxx", target_id=obj_id, task="xxx.yyy")

orchestrator = make_orchestrator(session)  # 留痕 + 输出闸门 + 限流 + 超时
async with ai_call(session, task="xxx.yyy", target_type="xxx", target_id=obj_id):
    result = await orchestrator.run_structured(...)
```

`ai_call` 负责把编排层异常翻译成统一错误：输出被拦 → 90003（并补写 `moderation_logs`）、限流 → 90004、模型不可用 → 90001。

## 验收标准

- 任何入库的模型输出都经过结构化校验，校验失败有重试与记录；
- 模型不可用时行为可预期（降级并标注，或明确报错），不存在静默空结果；
- 每次调用都能在 `/ai/runs` 查到模型、Prompt、工具版本与输入输出快照；
- 代码里搜不到任何厂商默认地址或硬编码密钥。
