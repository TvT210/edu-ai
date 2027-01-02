# -*- coding: utf-8 -*-
"""把已下载的原始试卷批量导入题库：切题→标准化→去重→原图无损抽取与题号绑定。

用法：py tools/import_papers_batch.py
"""
from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.core.db import get_session_factory, init_models  # noqa: E402
from app.modules.exam.importer import import_docx_questions, import_pdf_questions  # noqa: E402
from app.modules.exam.service import question_matrix  # noqa: E402

PAPER_DIR = ROOT / "backend" / "data" / "raw_papers"
MANIFEST = PAPER_DIR / "netdisk-papers-manifest.json"
REPORT = PAPER_DIR / "import-report.json"


async def main() -> None:
    await init_models()
    papers = json.loads(MANIFEST.read_text(encoding="utf-8"))
    factory = get_session_factory()
    report: list[dict] = []

    for paper in papers:
        path = PAPER_DIR / paper["filename"]
        if not path.exists():
            report.append({"paper": paper["filename"], "status": "missing"})
            continue
        data = path.read_bytes()
        source = f"netdisk:{paper['fsid']}:{paper['year']}:{paper['region']}"
        async with factory() as session:
            try:
                if path.suffix.lower() == ".pdf":
                    result = await import_pdf_questions(
                        session, data, subject=paper["subject"], source=source,
                        created_by="netdisk-import",
                    )
                elif path.suffix.lower() == ".docx":
                    result = await import_docx_questions(
                        session, data, subject=paper["subject"], source=source,
                        created_by="netdisk-import",
                    )
                else:
                    report.append({"paper": paper["filename"], "status": "unsupported"})
                    continue
            except Exception as exc:  # noqa: BLE001
                report.append({"paper": paper["filename"], "status": "error", "error": str(exc)})
                print("ERROR", paper["filename"], exc, flush=True)
                continue
        images = result.get("images", {})
        row = {
            "paper": paper["filename"],
            "subject": paper["subject"],
            "region": paper["region"],
            "year": paper["year"],
            "status": "ok",
            "split": result.get("count", 0),
            "imported": len(result.get("imported", [])),
            "duplicates": len(result.get("duplicates", [])),
            "rejected": len(result.get("rejected", [])),
            "images_extracted": images.get("extracted", 0),
            "images_bound": images.get("bound", 0),
            "images_unbound": images.get("unbound", 0),
        }
        report.append(row)
        print(
            f"[{paper['subject']}] {paper['filename'][:44]:44s} "
            f"题 {row['imported']:3d} 重复 {row['duplicates']:2d} 图 "
            f"{row['images_extracted']:3d}(绑{row['images_bound']})",
            flush=True,
        )

    async with factory() as session:
        matrix = await question_matrix(session)
    summary = {
        "papers": len(papers),
        "ok": sum(1 for r in report if r["status"] == "ok"),
        "errors": [r for r in report if r["status"] != "ok"],
        "total_imported": sum(r.get("imported", 0) for r in report),
        "total_images_extracted": sum(r.get("images_extracted", 0) for r in report),
        "total_images_bound": sum(r.get("images_bound", 0) for r in report),
        "matrix": matrix,
        "items": report,
    }
    REPORT.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("=== SUMMARY ===", flush=True)
    print(json.dumps({k: v for k, v in summary.items() if k != "items"}, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    asyncio.run(main())
