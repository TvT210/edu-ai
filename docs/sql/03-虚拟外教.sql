-- 虚拟外教域 DDL（v0.1，与 backend/app/modules/tutor/models.py 对应）
-- 约定：时间统一 UTC；会话 id 由应用生成（uuid hex）。
-- 难度与话题推进都是确定性规则，模型只负责单轮回复与纠错内容。

CREATE TABLE IF NOT EXISTS tutor_sessions (
    id           VARCHAR(32) PRIMARY KEY,
    student_id   VARCHAR(64) NOT NULL DEFAULT 'dev',
    subject      VARCHAR(32) NOT NULL DEFAULT 'english',
    level        VARCHAR(32) NOT NULL DEFAULT 'basic',      -- basic | zhongkao | gaokao
    voice_id     VARCHAR(64) NOT NULL DEFAULT 'v-neutral',
    topic_index  INTEGER     NOT NULL DEFAULT 0,
    turns_count  INTEGER     NOT NULL DEFAULT 0,
    clean_streak INTEGER     NOT NULL DEFAULT 0,           -- 连续无纠错轮数（升档信号）
    error_streak INTEGER     NOT NULL DEFAULT 0,           -- 连续出现「必须改」纠错的轮数（降档信号）
    auto_level   INTEGER     NOT NULL DEFAULT 1,           -- 1=自动调难度，0=手动锁定
    status       VARCHAR(32) NOT NULL DEFAULT 'active',     -- active | finished
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_tutor_sessions_student ON tutor_sessions (student_id, created_at DESC);

-- 一轮对话两条记录：role=user（学生输入）与 role=assistant（外教回复）
CREATE TABLE IF NOT EXISTS tutor_turns (
    id         SERIAL PRIMARY KEY,
    session_id VARCHAR(32)  NOT NULL REFERENCES tutor_sessions (id) ON DELETE CASCADE,
    idx        INTEGER      NOT NULL DEFAULT 0,
    role       VARCHAR(16)  NOT NULL DEFAULT 'user',       -- user | assistant
    text       TEXT         NOT NULL DEFAULT '',
    audio_ref  VARCHAR(255) NOT NULL DEFAULT '',           -- 语音输入/输出的引用；未接入语音服务时为空
    created_at TIMESTAMPTZ  NOT NULL DEFAULT now()
);

-- 历史回放按 (session_id, idx) 倒序取最近若干轮
CREATE INDEX IF NOT EXISTS ix_tutor_turns_session ON tutor_turns (session_id, idx DESC);

-- 纠错项：原句、改写、错误类型、等级
CREATE TABLE IF NOT EXISTS tutor_corrections (
    id         SERIAL PRIMARY KEY,
    session_id VARCHAR(32) NOT NULL,
    turn_id    INTEGER     NOT NULL,
    original   TEXT        NOT NULL DEFAULT '',
    corrected  TEXT        NOT NULL DEFAULT '',
    error_type VARCHAR(32) NOT NULL DEFAULT 'grammar',     -- grammar | vocabulary | word_order | pronunciation
    severity   VARCHAR(16) NOT NULL DEFAULT 'suggest',     -- must | suggest | minor
    note       TEXT        NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS ix_tutor_corrections_session ON tutor_corrections (session_id);
CREATE INDEX IF NOT EXISTS ix_tutor_corrections_turn ON tutor_corrections (turn_id);

-- 难度升降记录（便于复盘为什么降档/升档）
CREATE TABLE IF NOT EXISTS tutor_level_events (
    id         SERIAL PRIMARY KEY,
    session_id VARCHAR(32)      NOT NULL,
    from_level VARCHAR(32)      NOT NULL DEFAULT '',
    to_level   VARCHAR(32)      NOT NULL DEFAULT '',
    reason     VARCHAR(64)      NOT NULL DEFAULT '',       -- manual | error_streak | clean_streak
    score      DOUBLE PRECISION NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ      NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_tutor_level_events_session ON tutor_level_events (session_id, created_at DESC);

-- 克隆音色档案：学生上传样本 → 语音服务克隆 → 可选音色
-- 未成年人保护：consent 必须为真（本人声音或已获授权）；克隆音色只属于本人，不随班级共享
CREATE TABLE IF NOT EXISTS voice_profiles (
    id              VARCHAR(32) PRIMARY KEY,
    user_id         VARCHAR(64)  NOT NULL,
    name            VARCHAR(64)  NOT NULL DEFAULT '我的音色',
    voice_id        VARCHAR(64)  NOT NULL DEFAULT '',
    source_ref      VARCHAR(512) NOT NULL DEFAULT '',      -- 样本音频本地路径
    prompt_text     TEXT         NOT NULL DEFAULT '',      -- 样本转写文本（有它克隆相似度更好）
    sample_seconds DOUBLE PRECISION NOT NULL DEFAULT 0,
    status          VARCHAR(32)  NOT NULL DEFAULT 'pending', -- pending | ready | failed
    provider        VARCHAR(64)  NOT NULL DEFAULT '',
    consent         INTEGER      NOT NULL DEFAULT 0,      -- 是否已获授权（必填）
    consent_note    VARCHAR(255) NOT NULL DEFAULT '',
    error           VARCHAR(255) NOT NULL DEFAULT '',
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_voice_profiles_user ON voice_profiles (user_id, status);
CREATE INDEX IF NOT EXISTS ix_voice_profiles_voice ON voice_profiles (voice_id);

-- 与 ORM 的对应说明：
-- 1) 仅 tutor_turns.session_id 建外键；纠错与升降记录按设计不加外键，保留历史便于复盘。
-- 2) ORM 侧 tutor_turns 只给 session_id 建了单列索引，这里额外补 (session_id, idx DESC) 复合索引，
--    属于只增不改的优化，不影响 ORM 建表（开发用 SQLite 由 ORM create_all 生成）。
