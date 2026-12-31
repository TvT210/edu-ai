-- AI 底座 DDL（v0.1，与 backend/app/modules/ai/models.py 对应）
-- 每次模型调用写一条：模型、Prompt、工具版本、耗时、尝试次数、输入输出快照。

CREATE TABLE IF NOT EXISTS model_runs (
    id              VARCHAR(32)  PRIMARY KEY,
    task            VARCHAR(64)  NOT NULL DEFAULT '',
    provider        VARCHAR(64)  NOT NULL DEFAULT '',
    model           VARCHAR(128) NOT NULL DEFAULT '',
    prompt_version  VARCHAR(64)  NOT NULL DEFAULT '',
    tool_version    VARCHAR(64)  NOT NULL DEFAULT '',
    status          VARCHAR(32)  NOT NULL DEFAULT 'success',  -- success | degraded | failed | blocked
    attempts        INTEGER      NOT NULL DEFAULT 1,
    latency_ms      INTEGER      NOT NULL DEFAULT 0,
    error           TEXT         NOT NULL DEFAULT '',
    input_snapshot  TEXT         NOT NULL DEFAULT '',
    output_snapshot TEXT         NOT NULL DEFAULT '',
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_model_runs_task ON model_runs (task, created_at DESC);
CREATE INDEX IF NOT EXISTS ix_model_runs_status ON model_runs (status);

-- 内容安全闸门命中记录：输入（上传资料、学生输入）与模型输出双向
CREATE TABLE IF NOT EXISTS moderation_logs (
    id           VARCHAR(32) PRIMARY KEY,
    direction    VARCHAR(16) NOT NULL DEFAULT 'input',   -- input | output
    target_type  VARCHAR(32) NOT NULL DEFAULT '',        -- material | material_analysis | tutor_turn | chat
    target_id    VARCHAR(64) NOT NULL DEFAULT '',
    task         VARCHAR(64) NOT NULL DEFAULT '',
    hits         TEXT        NOT NULL DEFAULT '',        -- 命中的模式（JSON 数组）
    excerpt      TEXT        NOT NULL DEFAULT '',        -- 命中内容片段（截断 500 字符）
    tool_version VARCHAR(64) NOT NULL DEFAULT '',
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_moderation_logs_created ON moderation_logs (created_at DESC);
CREATE INDEX IF NOT EXISTS ix_moderation_logs_target ON moderation_logs (target_type, target_id);

-- 提示词模板：集中管理，按版本留痕（与 model_runs.prompt_version 对应）
CREATE TABLE IF NOT EXISTS prompt_templates (
    id            VARCHAR(32) PRIMARY KEY,
    name          VARCHAR(64)  NOT NULL,
    version       VARCHAR(64)  NOT NULL DEFAULT 'v1',
    system_prompt TEXT         NOT NULL DEFAULT '',
    user_prompt   TEXT         NOT NULL DEFAULT '',
    owner         VARCHAR(32)  NOT NULL DEFAULT 'A',
    tool_version  VARCHAR(64)  NOT NULL DEFAULT '',
    created_at    TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_prompt_templates_name ON prompt_templates (name, created_at DESC);

-- 用户当日用量与限额（period = YYYY-MM-DD，UTC 自然日）
-- 调用次数是精确计数；token 是估算值（见 edagent/usage.py），接口里会标明 estimated
CREATE TABLE IF NOT EXISTS usage_quotas (
    id          VARCHAR(64) PRIMARY KEY,          -- user_id:period
    user_id     VARCHAR(64)  NOT NULL,
    period      VARCHAR(16)  NOT NULL,
    limit_calls INTEGER      NOT NULL DEFAULT 0, -- 0 = 不限
    limit_tokens INTEGER     NOT NULL DEFAULT 0, -- 0 = 不限
    used_calls  INTEGER      NOT NULL DEFAULT 0,
    used_tokens INTEGER      NOT NULL DEFAULT 0,
    updated_at  TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_usage_quotas_user ON usage_quotas (user_id, period DESC);
