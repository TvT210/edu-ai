"""题库图片资产：原字节落盘与题号绑定。

- 落盘按 `sha256.<ext>` 命名，同图幂等复用；
- 题号绑定依据 PDF 文本行的 y 坐标与图片 bbox 的 y 坐标，纯确定性；
- 绑定不了（扫描件等）保留资产、`question_number` 留空，不硬猜。
"""

from __future__ import annotations

import json
import re
import uuid
from dataclasses import dataclass
from pathlib import Path

import fitz

from app.core.config import REPO_ROOT, get_config
from app.modules.exam.models import QuestionImage
from edagent.tools.pdf_images import ExtractedImage
from edagent.tools.question_splitter import (
    CN_TITLE_RE,
    NUMBER_RE,
    PAREN_NUMBER_RE,
    SECTION_RE,
    _to_int,
)

_ALLOWED_EXT = {"png", "jpeg", "jpg", "gif", "bmp", "webp", "tiff", "jpx", "jp2", "bin"}


@dataclass(slots=True)
class NumberAnchor:
    page_no: int
    y: float
    number: str
    x: float = 0.0  # 题号行左边界（用于分栏归属判断）


def image_dir() -> Path:
    cfg = get_config()
    path = Path(cfg.storage.image_dir)
    if not path.is_absolute():
        path = (REPO_ROOT / path).resolve()
    path.mkdir(parents=True, exist_ok=True)
    return path


def save_image_bytes(data: bytes, ext: str, sha256: str) -> str:
    """按 sha256 幂等写入原字节，返回相对文件名（不含目录）。"""

    safe_ext = ext.lower() if ext.lower() in _ALLOWED_EXT else "bin"
    filename = f"{sha256}.{safe_ext}"
    target = image_dir() / filename
    if not target.exists() or target.stat().st_size != len(data):
        tmp = target.with_suffix(target.suffix + ".part")
        tmp.write_bytes(data)
        tmp.replace(target)
    return filename


def scan_number_anchors(pdf_bytes: bytes) -> list[NumberAnchor]:
    """从 PDF 逐页提取题号行坐标，用于图片归属。"""

    anchors: list[NumberAnchor] = []
    with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
        for page_idx in range(doc.page_count):
            page = doc[page_idx]
            data = page.get_text("dict")
            for block in data.get("blocks", []):
                for line in block.get("lines", []):
                    text = "".join(span.get("text", "") for span in line.get("spans", [])).strip()
                    if not text or CN_TITLE_RE.match(text) or SECTION_RE.match(text):
                        continue
                    for pattern in (NUMBER_RE, PAREN_NUMBER_RE):
                        match = pattern.match(text)
                        if match:
                            raw = match.group(1)
                            rest = match.group(2).strip()
                            if SECTION_RE.match(rest):
                                break
                            bbox = line.get("bbox", (0, 0, 0, 0))
                            anchors.append(
                                NumberAnchor(
                                    page_no=page_idx + 1,
                                    y=float(bbox[1]),
                                    number=str(_to_int(raw) or raw),
                                    x=float(bbox[0]),
                                )
                            )
                            break
    anchors.sort(key=lambda a: (a.page_no, a.y))
    return anchors


def bind_question_numbers(
    images: list[ExtractedImage], anchors: list[NumberAnchor]
) -> dict[tuple[int, int], str]:
    """把每张图绑定到同页、同栏、y 在其上方最近的题号。

    改进点（避免两栏卷子串题）：
    - 只在本页题号里找候选；
    - 优先同栏题号（题号行左边界不晚于图片右边界，且与图片左边界横向差距不过大）；
    - 同栏没有时退回本页上方最近题号，再退回本页首个题号；不会跨页乱配。
    """

    bound: dict[tuple[int, int], str] = {}
    if not anchors:
        return bound
    by_page: dict[int, list[NumberAnchor]] = {}
    for anchor in anchors:
        by_page.setdefault(anchor.page_no, []).append(anchor)
    for page in by_page:
        by_page[page].sort(key=lambda a: (a.y, a.x))

    for img in images:
        page_anchors = by_page.get(img.page_no, [])
        if not page_anchors:
            continue
        cy = (img.bbox[1] + img.bbox[3]) / 2.0
        above = [a for a in page_anchors if a.y <= cy]
        # 同栏候选：题号起始 x 在图片横向范围内或左侧不远（120pt 内），排除另一栏
        col_above = [
            a
            for a in above
            if a.x <= img.bbox[2] + 8 and a.x >= img.bbox[0] - 120
        ]
        if col_above:
            candidate = max(col_above, key=lambda a: (a.y, a.x))
        elif above:
            # 没有同栏候选：取横向最近的上方题号（同页）
            candidate = min(above, key=lambda a: (abs(a.x - img.bbox[0]), -a.y))
        else:
            candidate = min(page_anchors, key=lambda a: (a.y, abs(a.x - img.bbox[0])))
        bound[(img.page_no, img.xref)] = candidate.number
    return bound


def make_question_image(
    img: ExtractedImage,
    *,
    material_id: str = "",
    question_id: str = "",
    question_number: str = "",
) -> tuple[QuestionImage, str]:
    """落盘原字节并构造 ORM 行，返回 (行, 相对文件名)。"""

    rel_path = save_image_bytes(img.data, img.ext, img.sha256)
    row = QuestionImage(
        id=f"qimg-{uuid.uuid4().hex[:12]}",
        question_id=question_id,
        material_id=material_id,
        page_no=img.page_no,
        xref=img.xref,
        sha256=img.sha256,
        ext=img.ext,
        width=img.width,
        height=img.height,
        size=img.size,
        rel_path=rel_path,
        bbox=json.dumps(list(img.bbox)),
        question_number=question_number,
    )
    return row, rel_path


def question_image_payload(row: QuestionImage, *, download_prefix: str = "/api/v1/question-images") -> dict:
    return {
        "id": row.id,
        "question_id": row.question_id,
        "material_id": row.material_id,
        "page_no": row.page_no,
        "xref": int(row.xref or 0),
        "sha256": row.sha256,
        "ext": row.ext,
        "width": row.width,
        "height": row.height,
        "size": row.size,
        "question_number": row.question_number,
        "url": f"{download_prefix}/{row.id}/raw",
        "bbox": json.loads(row.bbox) if row.bbox else [],
    }


def image_filename(row: QuestionImage) -> str:
    """下载时的原文件名（保留原扩展名）。"""

    stem = re.sub(r"[^A-Za-z0-9._-]", "_", row.sha256[:16])
    return f"p{row.page_no:03d}-{stem}.{row.ext or 'bin'}"
