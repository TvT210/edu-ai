-- 组卷与题库域 DDL（v0.1，与 backend/app/modules/exam/models.py 对应）
-- 红线：题目先审后用——入库即 draft，只有 reviewed 的题目才能被组卷抽到。
-- 约定：时间统一 UTC；题目 id 由应用生成（uuid hex）。

CREATE TABLE IF NOT EXISTS questions (
    id             VARCHAR(32)  PRIMARY KEY,
    subject        VARCHAR(64)  NOT NULL DEFAULT '数学',
    knowledge_point VARCHAR(128) NOT NULL DEFAULT '',
    question_type  VARCHAR(32)  NOT NULL DEFAULT 'single_choice',  -- single_choice | multi_choice | fill_blank | numeric | expression | subjective
    stem           TEXT         NOT NULL DEFAULT '',
    stem_plain     TEXT         NOT NULL DEFAULT '',                  -- 去 LaTeX 的纯文本题干（检索/朗读用）
    figure         TEXT         NOT NULL DEFAULT '',                  -- JSON 配图规格（见 docs/structured/figure-spec.json）
    options        TEXT         NOT NULL DEFAULT '',                  -- JSON 数组 [{"key","text"}]
    answer         TEXT         NOT NULL DEFAULT '',
    analysis       TEXT         NOT NULL DEFAULT '',
    full_score     DOUBLE PRECISION NOT NULL DEFAULT 0,
    difficulty     VARCHAR(16)  NOT NULL DEFAULT '基础',             -- 基础 | 提高 | 挑战
    status         VARCHAR(32)  NOT NULL DEFAULT 'draft',            -- draft | reviewed | rejected
    source         VARCHAR(32)  NOT NULL DEFAULT 'manual',           -- manual | ai
    created_by     VARCHAR(64)  NOT NULL DEFAULT 'dev',
    reviewed_by    VARCHAR(64)  NOT NULL DEFAULT '',
    reviewed_at    TIMESTAMPTZ,
    tool_version   VARCHAR(64)  NOT NULL DEFAULT '',
    source_hash    VARCHAR(64)  NOT NULL DEFAULT '',                  -- 标准化去重指纹
    image_paths    TEXT         NOT NULL DEFAULT '',                  -- JSON 原图相对路径数组（原大小无损）
    created_at     TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_questions_subject ON questions (subject, status);
CREATE INDEX IF NOT EXISTS ix_questions_type ON questions (question_type, difficulty);
CREATE INDEX IF NOT EXISTS ix_questions_knowledge ON questions (knowledge_point);
CREATE INDEX IF NOT EXISTS ix_questions_source_hash ON questions (source_hash);

-- 审题记录：只增不改，历史留痕（同一题可多次审）
CREATE TABLE IF NOT EXISTS question_reviews (
    id          VARCHAR(32) PRIMARY KEY,
    question_id VARCHAR(32) NOT NULL REFERENCES questions (id) ON DELETE CASCADE,
    reviewer    VARCHAR(64) NOT NULL DEFAULT '',
    conclusion  VARCHAR(32) NOT NULL DEFAULT 'pass',                -- pass | reject
    comment     TEXT        NOT NULL DEFAULT '',
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_question_reviews_question ON question_reviews (question_id, created_at DESC);

-- 试卷草稿
CREATE TABLE IF NOT EXISTS papers (
    id          VARCHAR(32) PRIMARY KEY,
    title       VARCHAR(255) NOT NULL DEFAULT '',
    subject     VARCHAR(64)  NOT NULL DEFAULT '数学',
    status      VARCHAR(32)  NOT NULL DEFAULT 'draft',               -- draft | exported
    blueprint   TEXT         NOT NULL DEFAULT '',                    -- JSON 配比
    total_score DOUBLE PRECISION NOT NULL DEFAULT 0,
    created_by  VARCHAR(64)  NOT NULL DEFAULT 'dev',
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_papers_created ON papers (created_at DESC);

-- 试卷题目（题号与分值以组卷配比为准）
CREATE TABLE IF NOT EXISTS paper_items (
    id          SERIAL PRIMARY KEY,
    paper_id    VARCHAR(32) NOT NULL REFERENCES papers (id) ON DELETE CASCADE,
    question_id VARCHAR(32) NOT NULL,
    item_no     INTEGER     NOT NULL DEFAULT 0,
    score       DOUBLE PRECISION NOT NULL DEFAULT 0,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_paper_items_paper ON paper_items (paper_id, item_no);

-- 导出留痕
CREATE TABLE IF NOT EXISTS paper_exports (
    id              VARCHAR(32) PRIMARY KEY,
    paper_id        VARCHAR(32) NOT NULL REFERENCES papers (id) ON DELETE CASCADE,
    fmt             VARCHAR(16) NOT NULL DEFAULT 'docx',              -- docx | md
    filename        VARCHAR(255) NOT NULL DEFAULT '',
    include_answers INTEGER     NOT NULL DEFAULT 0,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_paper_exports_paper ON paper_exports (paper_id, created_at DESC);
