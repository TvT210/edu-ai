"""DOCX 内嵌图片**无损**抽取工具。

直接读取 OOXML 包 `word/media/*` 的原始字节流，不截图、不缩放、不重编码；
按文档段落顺序给出 y 坐标，复用 PDF 的题号绑定逻辑。
"""

from __future__ import annotations

import hashlib
import io
import re
import struct
import zipfile
from xml.etree import ElementTree as ET

from edagent.tools.pdf_images import ExtractedImage
from edagent.tools.question_splitter import (
    CN_TITLE_RE,
    NUMBER_RE,
    PAREN_NUMBER_RE,
    SECTION_RE,
    _to_int,
)

TOOL_VERSION = "docx_images@1.0.0"

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
WP = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
REL = "http://schemas.openxmlformats.org/package/2006/relationships"

NS = {"w": W, "r": R, "a": A, "wp": WP}
EMU_PER_PX = 9525
PARA_STEP = 100.0  # 段落虚拟 y 步长，与 NumberAnchor.y 同尺度


def _image_size(data: bytes, ext: str) -> tuple[int, int]:
    """从原始字节头读取像素宽高，不解码图像。"""

    try:
        if ext == "png" and data[:8] == b"\x89PNG\r\n\x1a\n":
            w, h = struct.unpack(">II", data[16:24])
            return int(w), int(h)
        if ext in ("jpeg", "jpg") and data[:2] == b"\xff\xd8":
            i = 2
            while i < len(data) - 9:
                if data[i] != 0xFF:
                    i += 1
                    continue
                marker = data[i + 1]
                if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB):
                    h, w = struct.unpack(">HH", data[i + 5 : i + 9])
                    return int(w), int(h)
                if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
                    i += 2
                    continue
                seg = struct.unpack(">H", data[i + 2 : i + 4])[0]
                i += 2 + seg
        if ext == "gif" and data[:6] in (b"GIF87a", b"GIF89a"):
            w, h = struct.unpack("<HH", data[6:10])
            return int(w), int(h)
    except (struct.error, IndexError):
        pass
    return 0, 0


def _paragraphs(docx_bytes: bytes) -> tuple[list[tuple[int, str, list[tuple[str, int, int]]]], dict[str, str]]:
    """返回 [(段落序号, 文本, [(rId, 宽px, 高px)])] 与 rId→media路径。"""

    with zipfile.ZipFile(io.BytesIO(docx_bytes)) as zf:
        rels_xml = zf.read("word/_rels/document.xml.rels")
        rels_root = ET.fromstring(rels_xml)
        rel_map = {
            rel.attrib["Id"]: rel.attrib["Target"]
            for rel in rels_root.findall(f"{{{REL}}}Relationship")
        }
        doc_root = ET.fromstring(zf.read("word/document.xml"))
        body = doc_root.find(f"{{{W}}}body")
        if body is None:
            return [], rel_map
        result: list[tuple[int, str, list[tuple[str, int, int]]]] = []
        for idx, para in enumerate(body.findall(f"{{{W}}}p")):
            text = "".join(t.text or "" for t in para.iter(f"{{{W}}}t")).strip()
            blips: list[tuple[str, int, int]] = []
            for blip in para.iter(f"{{{A}}}blip"):
                rid = blip.attrib.get(f"{{{R}}}embed") or blip.attrib.get(f"{{{R}}}link")
                if not rid:
                    continue
                extent = para.find(f".//{{{WP}}}extent")
                w = h = 0
                if extent is not None:
                    cx = int(extent.attrib.get("cx", 0) or 0)
                    cy = int(extent.attrib.get("cy", 0) or 0)
                    w, h = round(cx / EMU_PER_PX), round(cy / EMU_PER_PX)
                blips.append((rid, w, h))
            result.append((idx, text, blips))
        return result, rel_map


def extract_docx_texts(docx_bytes: bytes) -> list[tuple[int, str]]:
    """按段落提取文本，返回 [(1-based 段落号, 文本)]。"""

    paras, _ = _paragraphs(docx_bytes)
    return [(idx + 1, text) for idx, text, _ in paras if text]


def scan_docx_number_anchors(docx_bytes: bytes) -> list[tuple[int, float, str]]:
    """从段落文本提取题号锚点，格式兼容 NumberAnchor(page_no, y, number)。"""

    anchors: list[tuple[int, float, str]] = []
    for idx, text, _ in _paragraphs(docx_bytes)[0]:
        if not text or CN_TITLE_RE.match(text) or SECTION_RE.match(text):
            continue
        for pattern in (NUMBER_RE, PAREN_NUMBER_RE):
            match = pattern.match(text)
            if not match:
                continue
            raw = match.group(1)
            rest = match.group(2).strip()
            if SECTION_RE.match(rest):
                break
            anchors.append((1, idx * PARA_STEP, str(_to_int(raw) or raw)))
            break
    return anchors


def extract_docx_images(docx_bytes: bytes) -> list[ExtractedImage]:
    """按原始字节流抽出 DOCX 全部内嵌图片，同 media 路径只取一次。"""

    if not docx_bytes:
        return []
    paras, rel_map = _paragraphs(docx_bytes)
    result: list[ExtractedImage] = []
    seen: set[str] = set()
    with zipfile.ZipFile(io.BytesIO(docx_bytes)) as zf:
        for idx, _text, blips in paras:
            for rid, ext_w, ext_h in blips:
                target = rel_map.get(rid, "")
                if not target or target in seen:
                    continue
                seen.add(target)
                member = "word/" + target.lstrip("/") if not target.startswith("word/") else target
                # 去掉可能的 ../ 前缀
                member = re.sub(r"^word/\.\./", "", member)
                if member not in zf.namelist():
                    continue
                data = zf.read(member)
                if not data:
                    continue
                ext = member.rsplit(".", 1)[-1].lower() if "." in member else "bin"
                w, h = _image_size(data, ext)
                if (w == 0 or h == 0) and ext_w and ext_h:
                    w, h = ext_w, ext_h
                y = idx * PARA_STEP
                result.append(
                    ExtractedImage(
                        page_no=1,
                        xref=int(hashlib.sha1(target.encode()).hexdigest()[:8], 16),
                        ext=ext,
                        width=w,
                        height=h,
                        size=len(data),
                        sha256=hashlib.sha256(data).hexdigest(),
                        bbox=(0.0, y, 100.0, y + PARA_STEP),
                        data=data,
                    )
                )
    return result
