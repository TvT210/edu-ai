-- 作业与批改域 DDL（v0.1，与 backend/app/modules/grading/models.py 对应）
-- 约定：时间统一 UTC；作业题目在布置时做快照，之后题库变动不影响已布置的作业。
-- 红线：AI 判分是参考分，正式成绩以教师复核为准；复核以新增记录留痕，不覆盖原记录。
-- 归属：本域原属 B 线（批改域后端），2026-12-31 起由 A 代做，字段仍按契约 §3。

CREATE TABLE IF NOT EXISTS assignments (
    id          VARCHAR(32) PRIMARY KEY,
    title       VARCHAR(255) NOT NULL DEFAULT '',
    subject     VARCHAR(64)  NOT NULL DEFAULT '数学',
    class_id    VARCHAR(64)  NOT NULL DEFAULT '',
    teacher_id  VARCHAR(64)  NOT NULL DEFAULT '',
    status      VARCHAR(32)  NOT NULL DEFAULT 'published',
    full_score  DOUBLE PRECISION NOT NULL DEFAULT 0,
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_assignments_class ON assignments (class_id, created_at DESC);
CREATE INDEX IF NOT EXISTS ix_assignments_status ON assignments (status);

CREATE TABLE IF NOT EXISTS assignment_items (
    id              SERIAL PRIMARY KEY,
    assignment_id   VARCHAR(32) NOT NULL,
    item_no         INTEGER     NOT NULL DEFAULT 0,
    question_id     VARCHAR(64) NOT NULL DEFAULT '',
    question_type   VARCHAR(32) NOT NULL DEFAULT 'single_choice',
    stem            TEXT        NOT NULL DEFAULT '',
    options         TEXT        NOT NULL DEFAULT '',   -- JSON 数组 [{"key","text"}]
    answer          TEXT        NOT NULL DEFAULT '',
    knowledge_point VARCHAR(128) NOT NULL DEFAULT '',
    difficulty      VARCHAR(16) NOT NULL DEFAULT '基础',
    full_score      DOUBLE PRECISION NOT NULL DEFAULT 0,
    points          TEXT        NOT NULL DEFAULT '',   -- JSON 评分要点（主观题）
    aliases         TEXT        NOT NULL DEFAULT '',   -- JSON 别名（填空题）
    unit            VARCHAR(32) NOT NULL DEFAULT '',
    tol             DOUBLE PRECISION NOT NULL DEFAULT 0.001,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_assignment_items_assignment ON assignment_items (assignment_id, item_no);

CREATE TABLE IF NOT EXISTS submissions (
    id              VARCHAR(32) PRIMARY KEY,
    assignment_id   VARCHAR(32) NOT NULL,
    student_id      VARCHAR(64) NOT NULL DEFAULT '',
    answers         TEXT        NOT NULL DEFAULT '',   -- JSON {题号: 作答}
    idempotency_key VARCHAR(64),
    status          VARCHAR(32) NOT NULL DEFAULT 'submitted',
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_submissions_assignment ON submissions (assignment_id, created_at DESC);
CREATE INDEX IF NOT EXISTS ix_submissions_student ON submissions (student_id, created_at DESC);
-- 幂等键唯一（NULL 不受限），重复提交同一条只入库一次
ALTER TABLE submissions ADD CONSTRAINT ux_submissions_idem UNIQUE (idempotency_key);

CREATE TABLE IF NOT EXISTS grading_tasks (
    id            VARCHAR(32) PRIMARY KEY,
    submission_id VARCHAR(32) NOT NULL,
    assignment_id VARCHAR(32) NOT NULL DEFAULT '',
    student_id    VARCHAR(64) NOT NULL DEFAULT '',
    status        VARCHAR(32) NOT NULL DEFAULT 'running',
    progress      INTEGER     NOT NULL DEFAULT 0,
    degraded      INTEGER     NOT NULL DEFAULT 0,
    degrade_reason TEXT       NOT NULL DEFAULT '',
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at   TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS ix_grading_tasks_submission ON grading_tasks (submission_id);
CREATE INDEX IF NOT EXISTS ix_grading_tasks_status ON grading_tasks (status);

CREATE TABLE IF NOT EXISTS grading_results (
    id            VARCHAR(32) PRIMARY KEY,
    task_id       VARCHAR(32) NOT NULL,
    assignment_id VARCHAR(32) NOT NULL DEFAULT '',
    submission_id VARCHAR(32) NOT NULL DEFAULT '',
    student_id    VARCHAR(64) NOT NULL DEFAULT '',
    subject       VARCHAR(64) NOT NULL DEFAULT '数学',
    total_score   DOUBLE PRECISION NOT NULL DEFAULT 0,
    full_score    DOUBLE PRECISION NOT NULL DEFAULT 0,
    degraded      INTEGER     NOT NULL DEFAULT 0,
    degrade_reason TEXT       NOT NULL DEFAULT '',
    ai_provider   VARCHAR(32) NOT NULL DEFAULT '',   -- 参考分出自哪个 provider
    ai_model      VARCHAR(64) NOT NULL DEFAULT '',   -- 参考分出自哪个模型
    final_score   DOUBLE PRECISION,
    review_comment TEXT       NOT NULL DEFAULT '',
    reviewer      VARCHAR(64) NOT NULL DEFAULT '',
    reviewed_at   TIMESTAMPTZ,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_grading_results_task ON grading_results (task_id);
CREATE INDEX IF NOT EXISTS ix_grading_results_student ON grading_results (student_id, created_at DESC);

-- 逐步评分依据：一处得分一条（复核记录以 source=teacher 新增，原记录保留）
CREATE TABLE IF NOT EXISTS grading_details (
    id         SERIAL PRIMARY KEY,
    result_id  VARCHAR(32) NOT NULL,
    item_no    INTEGER     NOT NULL DEFAULT 0,
    point      TEXT        NOT NULL DEFAULT '',
    hit        INTEGER     NOT NULL DEFAULT 0,
    evidence   TEXT        NOT NULL DEFAULT '',
    score      DOUBLE PRECISION NOT NULL DEFAULT 0,
    full_score DOUBLE PRECISION NOT NULL DEFAULT 0,
    rule_id    VARCHAR(32) NOT NULL DEFAULT '',
    source     VARCHAR(32) NOT NULL DEFAULT 'rule',   -- rule | ai | teacher
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_grading_details_result ON grading_details (result_id, item_no);

CREATE TABLE IF NOT EXISTS error_book_items (
    id              VARCHAR(32) PRIMARY KEY,
    student_id      VARCHAR(64) NOT NULL DEFAULT '',
    subject         VARCHAR(64) NOT NULL DEFAULT '数学',
    knowledge_point VARCHAR(128) NOT NULL DEFAULT '',
    question        TEXT        NOT NULL DEFAULT '',
    answer          TEXT        NOT NULL DEFAULT '',
    source          VARCHAR(64) NOT NULL DEFAULT '',
    wrong_reason    TEXT        NOT NULL DEFAULT '',
    difficulty      VARCHAR(16) NOT NULL DEFAULT '基础',
    status          VARCHAR(32) NOT NULL DEFAULT '待订正',
    redo_count      INTEGER     NOT NULL DEFAULT 0,
    result_id       VARCHAR(32) NOT NULL DEFAULT '',
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_error_book_items_student ON error_book_items (student_id, created_at DESC);
CREATE INDEX IF NOT EXISTS ix_error_book_items_point ON error_book_items (knowledge_point);

-- 错题重做记录（只追加）
CREATE TABLE IF NOT EXISTS error_redos (
    id         SERIAL PRIMARY KEY,
    error_id   VARCHAR(32) NOT NULL,
    student_id VARCHAR(64) NOT NULL DEFAULT '',
    answer     TEXT        NOT NULL DEFAULT '',
    correct    INTEGER     NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_error_redos_error ON error_redos (error_id, created_at DESC);
