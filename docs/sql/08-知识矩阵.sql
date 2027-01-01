-- 知识矩阵域 DDL（v0.1，与 backend/app/modules/knowledge/models.py 对应）
-- 目标：把「做题情况 + 学习进度 + 考点/知识点 + 多标签题库」合成一张个性化矩阵，
--       再由矩阵推出预习 / 复习 / 习惯调整计划。
-- 口径：docs/structured/knowledge-graph.json（知识点体系、前置关系、归因与习惯规则）。
-- 隐私：只面向学生本人与任课教师，不做排名公示。

CREATE TABLE IF NOT EXISTS knowledge_points (
    id              VARCHAR(64) PRIMARY KEY,
    subject         VARCHAR(64)  NOT NULL DEFAULT '数学',
    stage           VARCHAR(32)  NOT NULL DEFAULT '初中',
    name            VARCHAR(128) NOT NULL DEFAULT '',
    dimension       VARCHAR(32)  NOT NULL DEFAULT '',
    aliases         TEXT         NOT NULL DEFAULT '',   -- JSON 数组
    keywords        TEXT         NOT NULL DEFAULT '',   -- JSON 数组
    misconceptions  TEXT         NOT NULL DEFAULT '',   -- JSON 数组
    importance      DOUBLE PRECISION NOT NULL DEFAULT 1,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_knowledge_points_subject ON knowledge_points (subject, stage);
CREATE INDEX IF NOT EXISTS ix_knowledge_points_dimension ON knowledge_points (dimension);

-- 前置关系：point_id 依赖 prereq_id
CREATE TABLE IF NOT EXISTS knowledge_prereqs (
    id          SERIAL PRIMARY KEY,
    point_id    VARCHAR(64) NOT NULL REFERENCES knowledge_points (id) ON DELETE CASCADE,
    prereq_id   VARCHAR(64) NOT NULL REFERENCES knowledge_points (id) ON DELETE CASCADE,
    kind        VARCHAR(16) NOT NULL DEFAULT 'hard',   -- hard | soft
    reason      TEXT        NOT NULL DEFAULT '',
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ux_knowledge_prereq UNIQUE (point_id, prereq_id)
);

CREATE INDEX IF NOT EXISTS ix_knowledge_prereqs_point ON knowledge_prereqs (point_id);
CREATE INDEX IF NOT EXISTS ix_knowledge_prereqs_prereq ON knowledge_prereqs (prereq_id);

-- 多标签题库：一道题挂多个知识点/技能/错因维度
CREATE TABLE IF NOT EXISTS question_tags (
    id           SERIAL PRIMARY KEY,
    question_id  VARCHAR(32) NOT NULL,
    point_id     VARCHAR(64) NOT NULL,
    tag_type     VARCHAR(16) NOT NULL DEFAULT 'point',  -- point | skill | error
    weight       DOUBLE PRECISION NOT NULL DEFAULT 1,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ux_question_tag UNIQUE (question_id, point_id)
);

CREATE INDEX IF NOT EXISTS ix_question_tags_question ON question_tags (question_id);
CREATE INDEX IF NOT EXISTS ix_question_tags_point ON question_tags (point_id);

-- 矩阵单元：学生 × 知识点（掌握度与进度缓存）
CREATE TABLE IF NOT EXISTS knowledge_mastery (
    id          SERIAL PRIMARY KEY,
    student_id  VARCHAR(64) NOT NULL,
    point_id    VARCHAR(64) NOT NULL,
    subject     VARCHAR(64) NOT NULL DEFAULT '数学',
    mastery     DOUBLE PRECISION,          -- NULL 表示样本不足，不给数
    samples     INTEGER     NOT NULL DEFAULT 0,
    correct     INTEGER     NOT NULL DEFAULT 0,
    exercised   INTEGER     NOT NULL DEFAULT 0,   -- 已练题数（进度分子）
    available   INTEGER     NOT NULL DEFAULT 0,   -- 题库可用题数（进度分母）
    level       VARCHAR(16) NOT NULL DEFAULT 'unknown',
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ux_knowledge_mastery UNIQUE (student_id, point_id)
);

CREATE INDEX IF NOT EXISTS ix_knowledge_mastery_student ON knowledge_mastery (student_id, subject);
CREATE INDEX IF NOT EXISTS ix_knowledge_mastery_level ON knowledge_mastery (level);

-- 归因：薄弱点 → 候选前置缺口（样本不足时 confidence=low，不硬下结论）
CREATE TABLE IF NOT EXISTS knowledge_diagnoses (
    id             SERIAL PRIMARY KEY,
    student_id     VARCHAR(64) NOT NULL,
    subject        VARCHAR(64) NOT NULL DEFAULT '数学',
    point_id       VARCHAR(64) NOT NULL,
    cause_point_id VARCHAR(64) NOT NULL,
    reason         TEXT        NOT NULL DEFAULT '',
    confidence     VARCHAR(16) NOT NULL DEFAULT 'low',
    rule_id        VARCHAR(32) NOT NULL DEFAULT '',
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_knowledge_diagnoses_student ON knowledge_diagnoses (student_id, subject);
CREATE INDEX IF NOT EXISTS ix_knowledge_diagnoses_point ON knowledge_diagnoses (point_id);

-- 学习计划：预习 / 复习 / 习惯调整
CREATE TABLE IF NOT EXISTS study_plans (
    id          VARCHAR(32) PRIMARY KEY,
    student_id  VARCHAR(64) NOT NULL,
    subject     VARCHAR(64) NOT NULL DEFAULT '数学',
    kind        VARCHAR(16) NOT NULL DEFAULT 'review',   -- preview | review | habit
    items       TEXT        NOT NULL DEFAULT '',           -- JSON 数组
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_study_plans_student ON study_plans (student_id, kind, created_at DESC);
