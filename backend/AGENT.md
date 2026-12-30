# 后端模块说明（FastAPI）

本文件是后端开发导航与约束源。需求基线见 `docs/项目构想总需求.md`，接口见 `docs/api-contract.md`。

## 定位

后端承载三件事：

1. **业务服务**：资料、批改、组卷、教学工具、学情的接口与数据落库；
2. **AI 编排层**（`app/packages/edagent/`）：任务分解、结构化输出校验、重试与降级、调用留痕；
3. **标准化工具箱**：`app/packages/edagent/tools/`，确定性处理单元（解析、切分、判分、检索、组卷、绘图指令、导出）。

## 约定

1. 路由统一挂在 `/api/v1` 下，响应体统一 `{"code":0,"message":"ok","data":{...},"request_id":"..."}`；
2. 业务错误统一抛 `AppError`（`app/core/errors.py`），由全局异常处理器转成统一响应；
3. **AI 输出必须经结构化校验**：`Pydantic` 模型校验通过才允许入库；
4. **调模型统一走底座工厂**：`make_orchestrator(session)` + `async with ai_call(...)`（`app/modules/ai/service.py`），
   输入侧先 `screen_input(...)`；不要自己 `Orchestrator(...)`，否则会绕开输出安全闸门、限流与超时；
5. **Provider 不绑定厂商**：`config.yaml` 里配置协议、base_url、model、api_key；代码不得出现默认厂商地址；
6. 长任务走 `BackgroundTasks`（轻量）或 Celery（重任务），进度以 SSE 事件（`progress`/`delta`/`done`/`error`）推送；
7. 所有落库记录必须带 `provider / model / prompt_version / tool_version` 之一，用于留痕；
8. 测试用 `pytest` + `httpx.AsyncClient`，新功能必须补测试。

## 目录

```text
backend/
├─ app/
│  ├─ main.py               # 应用装配、路由注册、异常处理
│  ├─ core/                 # 配置、错误、日志、存储
│  ├─ modules/              # 业务模块（一个域一个包：router/schemas/service）
│  └─ packages/edagent/     # AI 编排 + 工具箱（import: edagent.*）
├─ tests/
├─ data/                    # 本地存储（上传原件、生成产物），git 忽略
├─ requirements.txt
└─ AGENT.md
```

## 关键约定

- **数据层**：SQLAlchemy 2（async）+ Alembic；开发默认 SQLite（`sqlite+aiosqlite`），部署切 PostgreSQL；DDL 先在 `docs/sql/` 落稿再写迁移。
- **模型层**：`edagent.llm` 提供 `LLMProvider` 协议 + `OpenAICompatibleProvider`（兼容 OpenAI 协议的任意自定义接口）+ `MockProvider`（离线自测）；`registry.get_provider(name)` 按配置取实例。
- **降级**：模型超时或不可用 → 退回规则版能力（如固定难度配比抽题），并在结果里标注 `degraded=true`，不得静默失败。
- **安全与限流**：输入与模型输出双向过内容安全闸门（模式来自 `safety.blocked_patterns`，代码不内置词库），命中写 `moderation_logs` 并返回 90003，**不降级**；同一任务的并发与频率由 `limits.*` 控制，超限 90004。
- **敏感信息**：密钥只从 `config.yaml`/环境变量读取，禁止写入日志与提交记录；日志中的 Authorization 头一律脱敏。

## 本地启动

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

健康检查：`GET /api/v1/meta/health`；契约清单：`GET /api/v1/meta/tools`。
