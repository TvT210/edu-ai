-- 资料域 DDL（v0.1 草案，与 backend/app/modules/materials/models.py 对应）
-- 约定：时间统一 UTC；主键用应用生成的 uuid hex；派生数据可重建，原件只增不改。

CREATE TABLE IF NOT EXISTS materials (
    id          VARCHAR(32)  PRIMARY KEY,
    title       VARCHAR(255) NOT NULL,
    subject     VARCHAR(64)  NOT NULL DEFAULT '通用',
    filename    VARCHAR(255) NOT NULL,
    stored_path VARCHAR(512) NOT NULL,
    sha256      VARCHAR(64)  NOT NULL,
    size        INTEGER      NOT NULL DEFAULT 0,
    visibility  VARCHAR(32)  NOT NULL DEFAULT 'private',   -- private | class | subject | deleted
    created_by  VARCHAR(64)  NOT NULL DEFAULT 'dev',
    status      VARCHAR(32)  NOT NULL DEFAULT 'parsed',
    deleted_at  TIMESTAMPTZ,                                -- 软删除时间（原件不删）
    deleted_by  VARCHAR(64)  NOT NULL DEFAULT '',
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_materials_sha256 ON materials (sha256);
CREATE INDEX IF NOT EXISTS ix_materials_subject ON materials (subject);

-- 共享记录：谁、何时、共享给谁（只增不改，可追溯）
CREATE TABLE IF NOT EXISTS material_shares (
    id          VARCHAR(32) PRIMARY KEY,
    material_id VARCHAR(32) NOT NULL REFERENCES materials (id) ON DELETE CASCADE,
    scope       VARCHAR(32) NOT NULL DEFAULT 'private',   -- private | class | subject
    target_id   VARCHAR(64) NOT NULL DEFAULT '',          -- 班级 id 或学科名
    shared_by   VARCHAR(64) NOT NULL DEFAULT 'dev',
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_material_shares_material ON material_shares (material_id, created_at DESC);

-- 解析出的版面块：AI 结论的引用定位单位
CREATE TABLE IF NOT EXISTS material_blocks (
    id          SERIAL PRIMARY KEY,
    material_id VARCHAR(32) NOT NULL REFERENCES materials (id) ON DELETE CASCADE,
    idx         INTEGER     NOT NULL DEFAULT 0,
    page        INTEGER     NOT NULL DEFAULT 1,
    text        TEXT        NOT NULL,
    char_start  INTEGER     NOT NULL DEFAULT 0,
    char_end    INTEGER     NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS ix_material_blocks_material ON material_blocks (material_id, idx);

-- AI 整理/分析结果：带模型与 Prompt 版本留痕
CREATE TABLE IF NOT EXISTS material_analyses (
    id             VARCHAR(32) PRIMARY KEY,
    material_id    VARCHAR(32) NOT NULL REFERENCES materials (id) ON DELETE CASCADE,
    type           VARCHAR(32) NOT NULL DEFAULT 'summarize',
    provider       VARCHAR(64) NOT NULL DEFAULT '',
    model          VARCHAR(128) NOT NULL DEFAULT '',
    prompt_version VARCHAR(64) NOT NULL DEFAULT '',
    tool_version   VARCHAR(64) NOT NULL DEFAULT '',
    status         VARCHAR(32) NOT NULL DEFAULT 'done',
    result         TEXT        NOT NULL DEFAULT '',
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_material_analyses_material ON material_analyses (material_id);
