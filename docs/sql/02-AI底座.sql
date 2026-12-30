-- AI 底座 DDL（v0.1，与 backend/app/modules/ai/models.py 对应）
-- 每次模型调用写一条：模型、Prompt、工具版本、耗时、尝试次数、输入输出快照。

CREATE TABLE IF NOT EXISTS model_runs (
    id              VARCHAR(32)  PRIMARY KEY,
    task            VARCHAR(64)  NOT NULL DEFAULT '',
    provider        VARCHAR(64)  NOT NULL DEFAULT '',
    model           VARCHAR(128) NOT NULL DEFAULT '',
    prompt_version  VARCHAR(64)  NOT NULL DEFAULT '',
    tool_version    VARCHAR(64)  NOT NULL DEFAULT '',
    status          VARCHAR(32)  NOT NULL DEFAULT 'success',  -- success | degraded | failed
    attempts        INTEGER      NOT NULL DEFAULT 1,
    latency_ms      INTEGER      NOT NULL DEFAULT 0,
    error           TEXT         NOT NULL DEFAULT '',
    input_snapshot  TEXT         NOT NULL DEFAULT '',
    output_snapshot TEXT         NOT NULL DEFAULT '',
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_model_runs_task ON model_runs (task, created_at DESC);
CREATE INDEX IF NOT EXISTS ix_model_runs_status ON model_runs (status);
