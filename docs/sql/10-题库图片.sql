-- 题库图片资产 DDL（v0.1，与 backend/app/modules/exam/models.py 对应）
-- 红线：PDF 内嵌图片按原始字节流无损保存，保留原格式、原像素尺寸与原字节数；
--       不截图、不缩放、不重编码。

CREATE TABLE IF NOT EXISTS question_images (
    id               VARCHAR(32) PRIMARY KEY,
    question_id      VARCHAR(32) NOT NULL DEFAULT '',
    material_id      VARCHAR(32) NOT NULL DEFAULT '',
    page_no          INTEGER     NOT NULL DEFAULT 0,
    xref             INTEGER     NOT NULL DEFAULT 0,
    sha256           VARCHAR(64) NOT NULL DEFAULT '',
    ext              VARCHAR(16) NOT NULL DEFAULT '',
    width            INTEGER     NOT NULL DEFAULT 0,
    height           INTEGER     NOT NULL DEFAULT 0,
    size             INTEGER     NOT NULL DEFAULT 0,
    rel_path         VARCHAR(255) NOT NULL DEFAULT '',
    bbox             TEXT        NOT NULL DEFAULT '',                -- JSON [x0,y0,x1,y1] PDF 页面坐标
    question_number  VARCHAR(16) NOT NULL DEFAULT '',
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_question_images_question ON question_images (question_id);
CREATE INDEX IF NOT EXISTS ix_question_images_material ON question_images (material_id);
CREATE INDEX IF NOT EXISTS ix_question_images_sha256 ON question_images (sha256);
