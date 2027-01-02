"""题库导入：试卷切题 → 标准化/去重 → PDF 原图无损抽取与题号绑定。"""

from __future__ import annotations

import hashlib
import struct
import zlib

import fitz
import pytest

from edagent.tools.docx_images import extract_docx_images as _docx_extract_images
from edagent.tools.pdf_images import extract_pdf_images
from edagent.tools.question_normalizer import normalize_question


def _make_png() -> bytes:
    """构造 4x3 红色 PNG（无外部图片库依赖）。"""

    width, height = 4, 3
    raw = b"".join(b"\x00" + bytes([255, 0, 0] * width) for _ in range(height))

    def chunk(kind: bytes, payload: bytes) -> bytes:
        return (
            struct.pack(">I", len(payload))
            + kind
            + payload
            + struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF)
        )

    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )


def _make_pdf(png: bytes) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((50, 50), "1. In the figure, find the lever arm (3 points)", fontsize=11)
    page.insert_text((50, 70), "A. 2 m", fontsize=11)
    page.insert_text((50, 90), "B. 4 m", fontsize=11)
    page.insert_image(fitz.Rect(50, 110, 150, 170), stream=png)
    page.insert_text((50, 210), "2. Compute the work done (4 points)", fontsize=11)
    pdf = doc.tobytes()
    doc.close()
    return pdf


def test_normalizer_strips_number_and_score():
    norm = normalize_question(
        "3. 计算 2 + 2 的值（5分）",
        subject="数学",
        question_type="numeric",
    )
    assert norm.stem == "计算 2 + 2 的值"
    assert norm.score == 5.0
    assert norm.problems == []
    assert len(norm.fingerprint) == 64


def test_pdf_image_extraction_is_lossless():
    png = _make_png()
    images = extract_pdf_images(_make_pdf(png))
    assert len(images) == 1
    img = images[0]
    assert img.width == 4 and img.height == 3
    assert img.size == len(img.data)
    assert img.sha256 == hashlib.sha256(img.data).hexdigest()
    assert img.ext in {"png", "jpeg", "jpg", "bin"}


@pytest.mark.asyncio
async def test_import_pdf_binds_original_images_and_deduplicates(client):
    png = _make_png()
    pdf = _make_pdf(png)
    expected = extract_pdf_images(pdf)[0]

    resp = await client.post(
        "/api/v1/questions/import-pdf",
        files={"file": ("lever.pdf", pdf, "application/pdf")},
        data={"subject": "物理"},
    )
    assert resp.status_code == 200
    body = resp.json()["data"]
    assert body["count"] == 2
    assert len(body["imported"]) == 2
    assert body["rejected"] == []
    assert body["images"]["extracted"] == 1
    assert body["images"]["bound"] == 1
    assert body["images"]["items"][0]["sha256"] == expected.sha256
    assert body["images"]["items"][0]["width"] == 4
    assert body["images"]["items"][0]["height"] == 3

    image_meta = body["images"]["items"][0]
    assert image_meta["question_number"] == "1"
    assert image_meta["question_id"] == body["imported"][0]

    # 题目详情带原图路径；原图资产列表可下载原始字节
    detail = await client.get(f"/api/v1/questions/{body['imported'][0]}")
    assert detail.status_code == 200
    assert len(detail.json()["data"]["images"]) == 1

    listed = await client.get(f"/api/v1/questions/{body['imported'][0]}/images")
    assert listed.status_code == 200
    assert listed.json()["data"][0]["sha256"] == expected.sha256

    raw = await client.get(f"/api/v1/question-images/{image_meta['id']}/raw")
    assert raw.status_code == 200
    assert raw.content == expected.data

    matrix = await client.get("/api/v1/questions/matrix")
    assert matrix.status_code == 200
    assert matrix.json()["data"]["with_images"] == 1

    # 重复导入不产生重复题目
    again = await client.post(
        "/api/v1/questions/import-pdf",
        files={"file": ("lever.pdf", pdf, "application/pdf")},
        data={"subject": "物理"},
    )
    assert again.status_code == 200
    assert again.json()["data"]["imported"] == []
    assert len(again.json()["data"]["duplicates"]) == 2


def _make_docx(png: bytes) -> bytes:
    """构造最小 DOCX：两段题号与一段内嵌 PNG。"""
    import io
    import zipfile

    doc_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"
 xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
 xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
 xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing">
<w:body>
 <w:p><w:r><w:t>1. In the DOCX figure, label the fulcrum position (3 points)</w:t></w:r></w:p>
 <w:p><w:r><w:t>A. left end</w:t></w:r></w:p>
 <w:p><w:r><w:t>B. right end</w:t></w:r></w:p>
 <w:p><w:r><w:drawing><wp:inline><wp:extent cx="38100" cy="28575"/>
  <a:graphic><a:graphicData><pic:pic xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">
  <pic:blipFill><a:blip r:embed="rId1"/></pic:blipFill>
  </pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>
 <w:p><w:r><w:t>2. Compute the torque of the lever arm (4 points)</w:t></w:r></w:p>
</w:body></w:document>""".encode("utf-8")
    rels = b"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/image1.png"/>
</Relationships>"""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("word/document.xml", doc_xml)
        zf.writestr("word/_rels/document.xml.rels", rels)
        zf.writestr("word/media/image1.png", png)
    return buf.getvalue()


def test_docx_image_extraction_is_lossless():
    png = _make_png()
    images = _docx_extract_images(_make_docx(png))
    assert len(images) == 1
    assert images[0].data == png
    assert images[0].sha256 == hashlib.sha256(png).hexdigest()
    assert images[0].width == 4 and images[0].height == 3


@pytest.mark.asyncio
async def test_import_docx_binds_original_images(client):
    png = _make_png()
    docx = _make_docx(png)
    expected = _docx_extract_images(docx)[0]

    resp = await client.post(
        "/api/v1/questions/import-docx",
        files={"file": ("lever.docx", docx, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        data={"subject": "物理"},
    )
    assert resp.status_code == 200
    body = resp.json()["data"]
    assert body["count"] == 2
    assert len(body["imported"]) == 2
    assert body["images"]["extracted"] == 1
    assert body["images"]["bound"] == 1
    image_meta = body["images"]["items"][0]
    assert image_meta["sha256"] == expected.sha256
    assert image_meta["question_number"] == "1"

    raw = await client.get(f"/api/v1/question-images/{image_meta['id']}/raw")
    assert raw.status_code == 200
    assert raw.content == png
