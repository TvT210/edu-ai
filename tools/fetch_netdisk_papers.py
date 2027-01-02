"""从百度网盘读取 10 套数学 + 10 套物理原始试卷元数据与正文，落地为本地清单与文本。

说明：连接器 MCP 支持文档正文读取，但不支持把用户网盘任意目录的二进制原件下载到本地；
本脚本拿到的正文用于建立题库文本层；原件下载后可用 import_pdf_questions 补齐无损原图。
"""
from __future__ import annotations

import json
import sys
import time
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from baidu_pan_mcp import BaiduPanMCP  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "backend" / "data" / "raw_papers"
TEXT_DIR = OUT / "text"
MANIFEST = OUT / "netdisk-papers-manifest.json"

MATH_BASE = "/家教/15-25各省市中考真题卷/2.2015-2025年中考【数学】/2.2025各省市【数学】"
PHYS_BASE = "/我的资源/新版高中物理/物理高考真题试卷/【新·PDF版】2008-2024·高考物理真题/版本3：物理（按年份分类）2008-2024/2024·高考物理真题"

SELECTION = [
    # (subject, year, region, dir, fsid, filename)
    ("数学", 2025, "广东", MATH_BASE + "/广东", 515842708959165, "2025年广东中考数学试题-A4答案卷尾.docx"),
    ("数学", 2025, "江苏苏州", MATH_BASE + "/江苏", 258985052974339, "2025年江苏省苏州市中考真题数学试卷.docx"),
    ("数学", 2025, "江苏扬州", MATH_BASE + "/江苏", 662342412915529, "2025年江苏省扬州市中考真题数学试卷.docx"),
    ("数学", 2025, "浙江", MATH_BASE + "/浙江", 712722253196093, "2025年浙江省中考数学试卷.docx"),
    ("数学", 2025, "北京", MATH_BASE + "/北京", 679771651411600, "2025年北京市中考数学真题.pdf"),
    ("数学", 2025, "山东", MATH_BASE + "/山东", 325318244373456, "【统考】2025年山东省中考数学真题试卷.docx"),
    ("数学", 2025, "四川成都", MATH_BASE + "/四川", 226547289918109, "2025年四川省成都市中考真题数学试题.docx"),
    ("数学", 2025, "湖北", MATH_BASE + "/湖北", 655594875150058, "2025年湖北省中考数学试题.docx"),
    ("数学", 2025, "湖南", MATH_BASE + "/湖南", 19384969468858, "2025年湖南省中考数学真题.docx"),
    ("数学", 2025, "福建", MATH_BASE + "/福建", 637291049786059, "2025年福建中考数学真题试卷.docx"),
    ("物理", 2024, "河北", PHYS_BASE, 13562747641741, "2024年高考物理试卷（河北）（空白卷）.pdf"),
    ("物理", 2024, "湖北", PHYS_BASE, 193249609263666, "2024年高考物理试卷（湖北）（空白卷）.pdf"),
    ("物理", 2024, "湖南", PHYS_BASE, 273239901240598, "2024年高考物理试卷（湖南）（空白卷）.pdf"),
    ("物理", 2024, "海南", PHYS_BASE, 80198624636561, "2024年高考物理试卷（海南）（空白卷）.pdf"),
    ("物理", 2024, "全国甲卷", PHYS_BASE, 96866414705572, "2024年高考物理试卷（全国甲卷）（空白卷）.pdf"),
    ("物理", 2024, "辽宁", PHYS_BASE, 430681196854451, "2024年高考物理试卷（辽宁）（空白卷）.pdf"),
    ("物理", 2024, "北京", PHYS_BASE, 454173140749280, "2024年高考物理试卷（北京）（空白卷）.pdf"),
    ("物理", 2024, "江西", PHYS_BASE, 698476152250341, "2024年高考物理试卷（江西）（空白卷）.pdf"),
    ("物理", 2024, "山东", PHYS_BASE, 731022502278178, "2024年高考物理试卷（山东）（空白卷）.pdf"),
    ("物理", 2024, "甘肃", PHYS_BASE, 753836339256617, "2024年高考物理试卷（甘肃）（空白卷）.pdf"),
]


def unpack(result: dict) -> dict:
    return json.loads(result["content"][0]["text"])


def main() -> None:
    TEXT_DIR.mkdir(parents=True, exist_ok=True)
    mcp = BaiduPanMCP()
    fsids = [row[4] for row in SELECTION]
    meta: dict[int, dict] = {}
    for i in range(0, len(fsids), 10):
        for item in unpack(mcp.call("file_meta", {"fsids": fsids[i : i + 10]}))["data"]["list"]:
            meta[item["fsid"]] = item

    papers = []
    for subject, year, region, _dir, fsid, filename in SELECTION:
        info = meta.get(fsid, {})
        papers.append(
            {
                "subject": subject,
                "year": year,
                "region": region,
                "fsid": fsid,
                "filename": filename,
                "netdisk_path": urllib.parse.unquote(info.get("path", "")),
                "size": info.get("size", 0),
                "md5": info.get("md5", ""),
                "text_file": f"text/{fsid}.txt",
            }
        )
    MANIFEST.write_text(json.dumps(papers, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("manifest", len(papers), "papers written to", MANIFEST, flush=True)

    for i in range(0, len(papers), 5):
        batch = papers[i : i + 5]
        task = unpack(mcp.call("file_content_create", {"fsids": [p["fsid"] for p in batch]}))
        tid = task["data"]["taskid"]
        print("task", tid, "fsids", [p["fsid"] for p in batch], flush=True)
        for attempt in range(60):
            res = unpack(mcp.call("file_content_get", {"taskid": tid}))
            data = res["data"]
            if data.get("status") != "running":
                break
            time.sleep(2)
        else:
            raise RuntimeError(f"read task timeout: {tid}")
        for f in data["files"]:
            fsid = f["fsid"]
            content = f.get("content", "")
            (TEXT_DIR / f"{fsid}.txt").write_text(content, encoding="utf-8")
            print("  ", fsid, f.get("name"), "chars", len(content), "err", f.get("err_code"), flush=True)


if __name__ == "__main__":
    main()
