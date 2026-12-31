-- 学情域 DDL（v0.1，与 backend/app/modules/analytics/models.py 对应）
-- 约定：时间统一 UTC；事件只追加不修改（学习轨迹是原始记录）。
-- 隐私：只面向学生本人与任课教师，不做班级之间的公开排名。

CREATE TABLE IF NOT EXISTS learning_events (
    id              SERIAL PRIMARY KEY,
    student_id      VARCHAR(64) NOT NULL,
    class_id        VARCHAR(64) NOT NULL DEFAULT '',
    subject         VARCHAR(64) NOT NULL DEFAULT '数学',
    knowledge_point VARCHAR(128) NOT NULL DEFAULT '',
    question_id     VARCHAR(64) NOT NULL DEFAULT '',
    event_type      VARCHAR(32) NOT NULL DEFAULT 'answer',   -- answer | review | homework
    correct         INTEGER     NOT NULL DEFAULT 0,          -- 1 对 / 0 错
    idempotency_key VARCHAR(64),                            -- 上报幂等键，重复上报会被跳过
    difficulty      VARCHAR(16) NOT NULL DEFAULT '基础',
    dimension       VARCHAR(64) NOT NULL DEFAULT '',          -- 错因维度
    duration_sec    INTEGER     NOT NULL DEFAULT 0,
    score           DOUBLE PRECISION NOT NULL DEFAULT 0,
    occurred_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_learning_events_student ON learning_events (student_id, subject, occurred_at DESC);
CREATE INDEX IF NOT EXISTS ix_learning_events_class ON learning_events (class_id, subject, occurred_at DESC);
CREATE INDEX IF NOT EXISTS ix_learning_events_point ON learning_events (knowledge_point);
-- 幂等键唯一（NULL 不受限），重复上报同一条只入库一次
ALTER TABLE learning_events ADD CONSTRAINT ux_learning_events_idem UNIQUE (idempotency_key);

-- 干预建议：教师确认后下发（写入即 confirmed，留痕）
CREATE TABLE IF NOT EXISTS interventions (
    id              VARCHAR(32) PRIMARY KEY,
    class_id        VARCHAR(64)  NOT NULL DEFAULT '',
    student_id      VARCHAR(64)  NOT NULL DEFAULT '',
    knowledge_point VARCHAR(128) NOT NULL DEFAULT '',
    suggestion      TEXT         NOT NULL DEFAULT '',
    source          VARCHAR(32)  NOT NULL DEFAULT 'rule',      -- rule | ai
    status          VARCHAR(32)  NOT NULL DEFAULT 'proposed',   -- proposed | confirmed
    confirmed_by    VARCHAR(64)  NOT NULL DEFAULT '',
    confirmed_at    TIMESTAMPTZ,
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_interventions_class ON interventions (class_id, created_at DESC);
CREATE INDEX IF NOT EXISTS ix_interventions_status ON interventions (status);
