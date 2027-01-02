"""PDF 内嵌图片**无损**抽取工具。

红线：只取 PDF 里原始图像对象的字节流，不截图、不缩放、不重编码、不压缩。
`extract_image(xref)["image"]` 是嵌入时的原字节，`sha256` 与像素宽高可核验一致性。

用途：试卷/教材导入题库时，把配图按原大小摘出来并与题号绑定。
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

import fitz  # PyMuPDF

TOOL_VERSION = "pdf_images@1.0.0"


@dataclass(slots=True)
class ExtractedImage:
    """一张从 PDF 原样抽出的图片。"""

    page_no: int  # 1-based 页码
    xref: int  # PDF 对象号
    ext: str  # 原格式扩展名，如 png / jpeg
    width: int  # 原始像素宽
    height: int  # 原始像素高
    size: int  # 原始字节数
    sha256: str
    bbox: tuple[float, float, float, float]  # PDF 页面坐标 (x0, y0, x1, y1)
    data: bytes  # 原始字节流（未重编码）

    @property
    def filename(self) -> str:
        return f"p{self.page_no:03d}-x{self.xref}.{self.ext}"

    def as_dict(self) -> dict:
        return {
            "page_no": self.page_no,
            "xref": self.xref,
            "ext": self.ext,
            "width": self.width,
            "height": self.height,
            "size": self.size,
            "sha256": self.sha256,
            "bbox": list(self.bbox),
            "filename": self.filename,
        }


def extract_pdf_images(pdf_bytes: bytes) -> list[ExtractedImage]:
    """按原始字节流抽出 PDF 全部内嵌图片，同页同 xref 只取一次。"""

    if not pdf_bytes:
        return []
    with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
        result: list[ExtractedImage] = []
        for page_idx in range(doc.page_count):
            page = doc[page_idx]
            infos = page.get_image_info(xrefs=True)
            seen: set[int] = set()
            for info in infos:
                xref = int(info.get("xref") or 0)
                if xref <= 0 or xref in seen:
                    continue
                seen.add(xref)
                raw = doc.extract_image(xref)
                if not raw or not raw.get("image"):
                    continue
                data: bytes = raw["image"]
                bbox = tuple(float(v) for v in (info.get("bbox") or (0, 0, 0, 0)))
                result.append(
                    ExtractedImage(
                        page_no=page_idx + 1,
                        xref=xref,
                        ext=str(raw.get("ext") or "bin").lower(),
                        width=int(raw.get("width") or info.get("width") or 0),
                        height=int(raw.get("height") or info.get("height") or 0),
                        size=len(data),
                        sha256=hashlib.sha256(data).hexdigest(),
                        bbox=bbox,  # type: ignore[arg-type]
                        data=data,
                    )
                )
        return result


def extract_page_texts(pdf_bytes: bytes) -> list[tuple[int, str]]:
    """按页提取 `layout` 文本，保留版面缩进，返回 [(1-based 页码, 文本)]。"""

    if not pdf_bytes:
        return []
    with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
        pages: list[tuple[int, str]] = []
        for idx in range(doc.page_count):
            page = doc[idx]
            try:
                text = page.get_text("layout", sort=True)  # PyMuPDF < 1.28
            except (AssertionError, ValueError):
                text = page.get_text("text", sort=True)
            pages.append((idx + 1, text))
        return pages
