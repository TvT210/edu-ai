-- 图片批改 DDL（v0.1，与 backend/app/modules/grading/models.py 对应）
-- 场景：学生拍照上传作业 → 多模态模型识别题目与作答 → 判分 + 讲解解析。
-- 隐私：图片只属于本人，列表与详情都按 student_id 过滤；作业照片不进模型留痕（留痕里以 [图片] 占位）。

CREATE TABLE IF NOT EXISTS image_gradings (
    id            VARCHAR(32) PRIMARY KEY,
    student_id    VARCHAR(64) NOT NULL DEFAULT '',
    subject       VARCHAR(64) NOT NULL DEFAULT '数学',
    grade         VARCHAR(32) NOT NULL DEFAULT '',
    image_path    VARCHAR(255) NOT NULL DEFAULT '',   -- 相对上传目录的文件名
    status        VARCHAR(16) NOT NULL DEFAULT 'pending', -- pending | running | done | failed
    result        TEXT        NOT NULL DEFAULT '',   -- JSON：判分结果与讲解解析
    ai_provider   VARCHAR(32) NOT NULL DEFAULT '',
    ai_model      VARCHAR(64) NOT NULL DEFAULT '',
    error         TEXT        NOT NULL DEFAULT '',
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at   TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS ix_image_gradings_student ON image_gradings (student_id, created_at DESC);
CREATE INDEX IF NOT EXISTS ix_image_gradings_status ON image_gradings (status);
