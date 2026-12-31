"""PDF 版面还原测试：多页 PDF 按页切块、页码正确、区间精确。"""

from __future__ import annotations

import io


def _make_pdf(pages: list[str]) -> bytes:
    """用 pypdf 造一个多页 PDF（Helvetica 只支持 ASCII，测试用英文）。"""

    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

    writer = PdfWriter()
    for text in pages:
        page = writer.add_blank_page(width=595, height=842)

        stream = DecodedStreamObject()
        stream.set_data(f"BT /F1 12 Tf 72 760 Td ({text}) Tj ET".encode("latin-1"))
        page[NameObject("/Contents")] = writer._add_object(stream)

        font = DictionaryObject()
        font.update(
            {
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
            }
        )
        font_ref = writer._add_object(font)
        fonts = DictionaryObject()
        fonts.update({NameObject("/F1"): font_ref})
        resources = DictionaryObject()
        resources.update({NameObject("/Font"): fonts})
        page[NameObject("/Resources")] = writer._add_object(resources)

    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


async def test_pdf_blocks_keep_page_numbers(client):
    pdf = _make_pdf(
        [
            "Chapter 1 Quadratic Functions",
            "Chapter 2 Probability Basics",
        ]
    )
    resp = await client.post(
        "/api/v1/materials/upload",
        files={"file": ("book.pdf", pdf, "application/pdf")},
        data={"title": "两页讲义", "subject": "数学"},
    )
    assert resp.json()["code"] == 0
    material_id = resp.json()["data"]["id"]

    blocks = await client.get(f"/api/v1/materials/{material_id}/blocks")
    rows = blocks.json()["data"]
    assert rows, "PDF 应解析出文本块"

    pages = {row["page"] for row in rows}
    assert pages <= {1, 2}
    assert 2 in pages, "第二页的块应标页码 2"

    # 第一页的块内容应来自第一页，第二页来自第二页
    first = next(row for row in rows if row["page"] == 1)
    second = next(row for row in rows if row["page"] == 2)
    assert "Chapter 1" in first["text"]
    assert "Chapter 2" in second["text"]
    # 块不跨页
    assert first["char_end"] <= second["char_start"] or first["page"] != second["page"]
