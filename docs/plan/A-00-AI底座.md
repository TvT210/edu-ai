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

- [ ] 6.1 配额与成本：按用户/任务的调用次数与 token 限额（`usage_quotas`）
- [ ] 6.2 内容安全闸门 `content_guard`：上传资料与模型输出双向过滤，命中写 `moderation_logs`
- [ ] 6.3 并发与限流：同一任务的并发上限、超时重试策略
- [ ] 6.4 Prompt 模板库：按任务集中管理（`prompt_templates`），与留痕里的 `prompt_version` 对应
- [ ] 6.5 真实模型接入验证：填一个自定义接口，跑通 `/meta/providers/{name}/test` 与一次结构化任务

## 验收标准

- 任何入库的模型输出都经过结构化校验，校验失败有重试与记录；
- 模型不可用时行为可预期（降级并标注，或明确报错），不存在静默空结果；
- 每次调用都能在 `/ai/runs` 查到模型、Prompt、工具版本与输入输出快照；
- 代码里搜不到任何厂商默认地址或硬编码密钥。
