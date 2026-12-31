# 安装与启动手册

适用：Windows 11 + PowerShell 5.1。命令逐条执行，失败先停下排查，不要盲目重试。

## 0. 前置

| 依赖 | 版本 | 检查 |
| --- | --- | --- |
| Python | 3.11+ | `python --version` |
| Node.js | 18+ | `node --version` |
| pnpm | 8+ | `pnpm --version` |
| Git | 2.30+ | `git --version` |
| PostgreSQL（部署） | 14+ | `psql --version`；开发阶段用 SQLite，可不装 |

## 1. 配置

```powershell
cd <仓库根目录>
Copy-Item config.example.yaml config.yaml
```

`config.yaml` 不入库，按需修改：

- `db_url`：开发保持 `sqlite+aiosqlite:///./data/edu_ai.db`；部署改 PostgreSQL（`postgresql+asyncpg://...`）；
- `default_provider` 与 `providers`：**本项目不预置任何厂商地址**，自行填写 `protocol / base_url / model / api_key`；
- `api_key` 可写 `${LLM_API_KEY}`，由环境变量注入，密钥不落库、不入库。

环境变量（可选）：

```powershell
$env:LLM_API_KEY = "你的密钥"
$env:EDU_AI_CONFIG = "D:\path\to\config.yaml"   # 需要用别的配置时
```

## 2. 后端

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

### 2.1 数据库迁移（部署必做，开发可跳过）

生产用 **Alembic 迁移**，不用 `create_all` 建表；数据库地址同样来自 `config.yaml`：

```powershell
cd backend
.\.venv\Scripts\python.exe -m alembic upgrade head        # 应用到最新版本
.\.venv\Scripts\python.exe -m alembic current               # 看当前版本
.\.venv\Scripts\python.exe -m alembic revision --autogenerate -m "说明"   # 改了 ORM 后生成新版本
```

- 迁移目录：`backend/migrations/`（`env.py` 读 `config.yaml`，含 `${ENV_VAR}` 展开）；
- 当前版本：`0001_initial_schema`（19 张表，一次建齐）；
- 开发期 `create_all` 仍可用，并会在启动时给旧库**自动补列**（只增列，不改结构）；
- DDL 草案与 ORM 的对照检查：`python tools/verify_ddl.py`（两处不一致会直接报出来）。

自检：

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/meta/health | ConvertTo-Json
```

接口文档：<http://127.0.0.1:8000/docs>

测试：

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q
```

> 测试使用临时 SQLite 与离线 Mock Provider，不联网、不污染开发库。

## 3. 前端

```powershell
cd frontend
pnpm install
pnpm dev --port 3000
```

首页：<http://127.0.0.1:3000>，页面右上角的徽标会显示后端连接状态。

## 4. Docker（可选，部署用）

```powershell
docker compose up -d
```

需要 `docker-compose.yml`（postgres + backend + frontend 三服务）由 A 在 M1 补齐。

## 5. 常见问题

| 现象 | 原因 | 处理 |
| --- | --- | --- |
| `未配置可用的模型 Provider` | `config.yaml` 未配 `default_provider` 或该 provider 未启用 | 补配置；开发期可用 `protocol: mock` |
| `Provider 调用失败：连接被拒绝` | 自定义接口未启动或地址/端口不对 | 用 `POST /api/v1/meta/providers/{name}/test` 验证 |
| `模型输出未通过结构化校验` | 模型未按 JSON Schema 返回 | 检查接口是否支持 `response_format`，或收紧 Prompt |
| 前端徽标显示“后端未连接” | 后端未启动或端口不是 8000 | 检查 `NEXT_PUBLIC_API_BASE` |
| 端口被占用 | 上次调试进程未退出 | `Get-NetTCPConnection -LocalPort 8000` 找到 PID 后结束 |

## 6. 收尾

任务结束前确认前后端进程已停止，避免占用 3000 / 8000 端口影响 IDE 手动调试：

```powershell
Get-Process | Where-Object { $_.ProcessName -match 'python|node' } | Select-Object Id, ProcessName
```
