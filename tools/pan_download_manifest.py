# -*- coding: utf-8 -*-
"""复用「家教2」项目已登录的 Edge profile，按清单批量下载百度网盘原件。

只读取 profile（不修改家教2项目文件），把二进制原件下载到本仓库 backend/data/raw_papers/，
再交给 import_pdf_questions 做无损原图抽取与题号绑定。
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.parse
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "backend" / "data" / "raw_papers" / "netdisk-papers-manifest.json"
DST = ROOT / "backend" / "data" / "raw_papers"
PROFILE = Path("E:/Desktop/家教2/家教资料/gen/_edge_profile")


def main() -> None:
    papers = json.loads(MANIFEST.read_text(encoding="utf-8"))
    if not PROFILE.exists():
        raise SystemExit(f"未找到已登录浏览器 profile：{PROFILE}")
    DST.mkdir(parents=True, exist_ok=True)
    targets = {int(p["fsid"]): p for p in papers}

    with sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(
            str(PROFILE),
            channel="msedge",
            headless=True,
            accept_downloads=True,
            viewport={"width": 1440, "height": 900},
            args=["--start-maximized", "--disable-blink-features=AutomationControlled"],
        )
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto("https://pan.baidu.com/disk/main", wait_until="domcontentloaded", timeout=90000)
        page.wait_for_timeout(2500)
        ua = page.evaluate("navigator.userAgent")
        hdr = {"User-Agent": ua, "Referer": "https://pan.baidu.com/disk/main"}

        def api(path: str) -> dict:
            r = ctx.request.get("https://pan.baidu.com" + path, headers=hdr, timeout=60000)
            try:
                return r.json()
            except Exception:
                print("non-json", r.status, r.text()[:200], flush=True)
                return {}

        todo = {}
        for fsid, p in targets.items():
            out = DST / p["filename"]
            if out.exists() and out.stat().st_size > 20000:
                print("[skip]", p["filename"], flush=True)
                continue
            todo[fsid] = p
        if not todo:
            print("ALL PRESENT")
            ctx.close()
            return

        fsids = list(todo)
        metas = api("/api/filemetas?dlink=1&fsids=" + urllib.parse.quote(json.dumps(fsids), safe=""))
        info = metas.get("info", [])
        print("metas", len(info), "errno", metas.get("errno"), flush=True)
        by_fsid = {int(m["fs_id"]): m for m in info if "fs_id" in m}

        saved = 0
        for fsid, p in todo.items():
            meta = by_fsid.get(fsid)
            if not meta or not meta.get("dlink"):
                print("NO DLINK", fsid, p["filename"], meta, flush=True)
                continue
            out = DST / p["filename"]
            for attempt in range(4):
                try:
                    resp = ctx.request.get(meta["dlink"], headers=hdr, timeout=300000)
                    body = resp.body()
                    if len(body) > 20000:
                        out.write_bytes(body)
                        saved += 1
                        print("saved %-58s %9d" % (p["filename"][:58], len(body)), flush=True)
                        break
                    print("retry", p["filename"][:40], resp.status, len(body), flush=True)
                except Exception as exc:  # noqa: BLE001
                    print("fail", p["filename"][:40], str(exc)[:80], flush=True)
                page.wait_for_timeout(2000)
            else:
                print("GIVEUP", p["filename"], flush=True)
        ctx.close()
        print("DONE saved", saved, "of", len(todo), flush=True)


if __name__ == "__main__":
    main()
