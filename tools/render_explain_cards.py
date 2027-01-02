"""题目解析效果图生成：对题库 5 道题调用 /questions/{id}/explain，渲染成卡片 HTML → PNG。

用法（在仓库根目录）：
    py tools/render_explain_cards.py
"""

from __future__ import annotations

import asyncio
import base64
import html
import json
import os
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BACKEND = REPO / "backend"
TOOLS = REPO / "tools"
OUT_DIR = REPO.parent / "output" / "explain-tests"
KATEX_DIST = REPO / "frontend" / "node_modules" / "katex" / "dist"

sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(BACKEND))
os.chdir(BACKEND)

from figure_svg import render_figure_svg, render_overlay_svg  # noqa: E402

CASES = [
    ("f36d5f510982427c814f7a36d726490a", "case-01-orbital-transfer", "空间站变轨"),
    ("d6d77d0626fe4aaaa791b449c77cce23", "case-02-spring-loop", "弹簧与半圆轨道"),
    ("f0d52e64e987465cbdbab7e21d55a4ae", "case-03-can-thermometer", "易拉罐温度计"),
    ("bce9c9d93d264a17881ab6d5205e1ae1", "case-04-vertical-throw", "竖直上抛与空气阻力"),
    ("75895a9ec322477a87ff8eeeaffc73d3", "case-05-conveyor-belt", "水平传送带"),
]

TYPE_LABEL = {
    "single_choice": "单项选择",
    "multi_choice": "多项选择",
    "fill_blank": "填空",
    "expression": "计算",
    "subjective": "解答",
    "numeric": "计算",
}

CSS = """
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; background: #f5f4ef; color: #12312e;
  font-family: "Microsoft YaHei", "PingFang SC", "Noto Sans SC", sans-serif; }
.page { width: 1280px; padding: 26px 28px 30px; }
.topbar { display: flex; align-items: center; justify-content: space-between; margin-bottom: 16px; padding: 0 4px; }
.brand { font-size: 15px; font-weight: 700; letter-spacing: .3px; color: #0f766e; display: flex; align-items: center; gap: 10px; }
.brand .dot { width: 9px; height: 9px; border-radius: 50%; background: #0f766e; display: inline-block; }
.brand .sub { color: #5a6b68; font-weight: 400; font-size: 13px; }
.case-chip { background: #12312e; color: #faf9f5; font-size: 12px; font-weight: 700; padding: 4px 10px; border-radius: 999px; letter-spacing: 1px; }
.top-right { font-size: 12px; color: #5a6b68; }
.grid { display: grid; grid-template-columns: 472px 1fr; gap: 18px; align-items: start; }
.card { background: #ffffff; border: 1px solid #e3e1d8; border-radius: 16px; padding: 20px 22px;
  box-shadow: 0 2px 10px rgba(18,49,46,.05); margin-bottom: 16px; }
.card-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 12px; }
.kicker { font-size: 12px; font-weight: 700; letter-spacing: 2px; color: #0f766e; text-transform: uppercase; }
.pills { display: flex; gap: 6px; flex-wrap: wrap; }
.pill { font-size: 12px; padding: 3px 10px; border-radius: 999px; background: #d6ece8; color: #0b5a54; font-weight: 600; }
.pill.ghost { background: #f5f4ef; color: #5a6b68; border: 1px solid #e3e1d8; font-weight: 500; }
.stem { font-size: 17px; line-height: 1.9; color: #12312e; white-space: pre-wrap; }
.stem .muted-note { color: #5a6b68; }
.options { margin-top: 14px; display: grid; grid-template-columns: 1fr 1fr; gap: 8px 12px; }
.opt { display: flex; gap: 8px; align-items: flex-start; background: #faf9f5; border: 1px solid #e3e1d8; border-radius: 10px; padding: 9px 11px; font-size: 14px; line-height: 1.65; }
.opt .key { flex: 0 0 22px; height: 22px; border-radius: 50%; background: #ffffff; border: 1px solid #cdcabe; color: #12312e; font-size: 12px; font-weight: 700; display: inline-flex; align-items: center; justify-content: center; margin-top: 1px; }
.orig-wrap { margin-top: 16px; }
.orig-title { font-size: 12px; color: #5a6b68; margin-bottom: 8px; display: flex; align-items: center; gap: 6px; }
.orig-box { border: 1px dashed #cdcabe; border-radius: 12px; background: #faf9f5; padding: 14px; text-align: center; }
.orig-box img { max-width: 100%; max-height: 300px; border-radius: 6px; }
.orig-empty { color: #5a6b68; font-size: 13px; padding: 18px 10px; line-height: 1.7; }
.meta-line { margin-top: 14px; padding-top: 12px; border-top: 1px dashed #e3e1d8; font-size: 11.5px; color: #5a6b68; line-height: 1.7; word-break: break-all; }
.answer-band { display: flex; align-items: center; gap: 14px; background: linear-gradient(90deg, #d6ece8, #f2faf8); border: 1px solid #b9e0d9; border-radius: 12px; padding: 12px 16px; }
.answer-band .label { font-size: 12px; color: #0b5a54; font-weight: 700; letter-spacing: 1px; }
.answer-band .value { font-size: 24px; font-weight: 800; color: #0f766e; }
.answer-band .tag { margin-left: auto; font-size: 11px; color: #5a6b68; }
.summary { margin-top: 12px; font-size: 14.5px; line-height: 1.85; color: #12312e; background: #faf9f5; border-left: 3px solid #0f766e; padding: 10px 14px; border-radius: 0 10px 10px 0; }
.block-title { font-size: 12px; font-weight: 700; color: #5a6b68; letter-spacing: 1.5px; margin: 16px 0 8px; }
.steps { display: flex; flex-direction: column; gap: 10px; }
.step { display: flex; gap: 12px; }
.step-num { flex: 0 0 26px; height: 26px; border-radius: 50%; background: #12312e; color: #faf9f5; font-size: 12px; font-weight: 700; display: inline-flex; align-items: center; justify-content: center; margin-top: 1px; }
.step-body { flex: 1; }
.step-title { font-size: 14.5px; font-weight: 700; color: #12312e; margin-bottom: 2px; }
.step-content { font-size: 14px; line-height: 1.85; color: #2b4b47; }
.pitfalls { margin: 0; padding: 0 0 0 2px; list-style: none; display: flex; flex-direction: column; gap: 6px; }
.pitfalls li { font-size: 13.5px; line-height: 1.8; color: #7a3a1e; background: #fae2dd; border-radius: 8px; padding: 7px 11px 7px 26px; position: relative; }
.pitfalls li::before { content: "!"; position: absolute; left: 9px; top: 8px; width: 13px; height: 13px; border-radius: 50%; background: #be4e3a; color: #fff; font-size: 10px; font-weight: 800; display: inline-flex; align-items: center; justify-content: center; }
.chips { display: flex; gap: 6px; flex-wrap: wrap; }
.chip { font-size: 12px; padding: 3px 10px; border-radius: 999px; background: #ddecf5; color: #245a78; font-weight: 600; }
.figure-card { padding-bottom: 16px; }
.fig-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 10px; }
.fig-title { font-size: 15px; font-weight: 700; color: #12312e; }
.fig-svg { border-radius: 14px; overflow: hidden; border: 1px solid #e3e1d8; line-height: 0; }
.fig-svg svg { width: 100%; height: auto; display: block; }
.fig-caption { margin-top: 10px; font-size: 12px; color: #5a6b68; line-height: 1.7; display: flex; justify-content: space-between; gap: 10px; }
.fig-caption .ok { color: #2f8f5b; font-weight: 700; white-space: nowrap; }
.fig-caption .bad { color: #be4e3a; font-weight: 700; white-space: nowrap; }
.degraded { background: #fae2dd; border: 1px solid #efc0b7; color: #7a3a1e; border-radius: 10px; padding: 10px 14px; font-size: 13px; line-height: 1.7; }
.footer { margin-top: 4px; padding: 0 4px; font-size: 11.5px; color: #5a6b68; display: flex; justify-content: space-between; }
.katex { font-size: 1.02em; }
"""


def _load_katex_assets() -> tuple[str, str]:
    css = (KATEX_DIST / "katex.min.css").read_text(encoding="utf-8")
    js = (KATEX_DIST / "katex.min.js").read_text(encoding="utf-8")
    return css, js


def build_html(
    *,
    index: int,
    total: int,
    case_title: str,
    question: dict,
    result: dict,
    images: list[dict],
    katex_css: str,
    katex_js: str,
) -> str:
    subject = question.get("subject") or ""
    qtype = TYPE_LABEL.get(question.get("question_type") or "", question.get("question_type") or "")
    options = question.get("options") or []
    options_html = ""
    if options:
        items = []
        for opt in options:
            key = html.escape(str(opt.get("key") or ""))
            text = html.escape(str(opt.get("text") or ""))
            items.append(
                f'<div class="opt"><span class="key">{key}</span><span class="math-text">{text}</span></div>'
            )
        options_html = f'<div class="options">{"".join(items)}</div>'

    if images:
        tags = "".join(
            f'<img src="data:{img["mime"]};base64,{img["b64"]}" alt="原题配图" />' for img in images
        )
        orig_html = (
            '<div class="orig-wrap"><div class="orig-title">原题配图 · 题库原图（无损抽取，保留原始像素）</div>'
            f'<div class="orig-box">{tags}</div></div>'
        )
    else:
        orig_html = (
            '<div class="orig-wrap"><div class="orig-title">原题配图</div>'
            '<div class="orig-box"><div class="orig-empty">本题原卷无配图；右下方示意图由题干与讲解文字生成（文字转图）。</div></div></div>'
        )

    meta_bits = [
        f"题目 ID：{html.escape(question.get('id') or '')}",
        f"来源：{html.escape(question.get('source') or '-')}",
        f"状态：{html.escape(question.get('status') or '-')}",
        f"分值：{question.get('full_score')}",
        f"配图：{len(images)} 张原图" if images else "配图：无原图",
    ]
    meta_line = '<div class="meta-line">' + " ｜ ".join(meta_bits) + "</div>"

    steps_html = ""
    for i, step in enumerate(result.get("steps") or [], start=1):
        steps_html += (
            '<div class="step">'
            f'<span class="step-num">{i}</span>'
            '<div class="step-body">'
            f'<div class="step-title math-text">{html.escape(str(step.get("title") or ""))}</div>'
            f'<div class="step-content math-text">{html.escape(str(step.get("content") or ""))}</div>'
            "</div></div>"
        )
    pitfalls = result.get("pitfalls") or []
    pitfalls_html = (
        '<div class="block-title">易错点</div><ul class="pitfalls">'
        + "".join(f'<li class="math-text">{html.escape(str(item))}</li>' for item in pitfalls)
        + "</ul>"
        if pitfalls
        else ""
    )
    knowledge = result.get("knowledge") or []
    knowledge_html = (
        '<div class="block-title">知识点</div><div class="chips">'
        + "".join(f'<span class="chip">{html.escape(str(item))}</span>' for item in knowledge)
        + "</div>"
        if knowledge
        else ""
    )

    figure = result.get("figure")
    mode = str((figure or {}).get("mode") or result.get("figure_mode") or "")
    if figure and mode == "overlay" and images:
        layer = figure.get("layer") or figure.get("spec") or {}
        svg = render_overlay_svg(
            images[0]["data_uri"],
            images[0].get("width") or 1,
            images[0].get("height") or 1,
            layer,
            width=740,
        )
        caption = (
            '<div class="fig-caption"><span>原图叠加模式（CV 结构识别 + 模型定位）｜在原图上直接标注，不改动原图结构</span>'
            '<span class="ok">✓ 叠加</span></div>'
        )
        figure_html = (
            '<div class="card figure-card">'
            '<div class="fig-head"><div class="fig-title">解析配图</div><span class="kicker">ORIGINAL + OVERLAY</span></div>'
            f'<div class="fig-svg">{svg}</div>{caption}</div>'
        )
    elif figure and figure.get("spec"):
        spec = figure["spec"]
        computed = figure.get("computed") or {}
        svg = render_figure_svg(spec, computed, width=740)
        counts = []
        for key, label in (
            ("points", "点"),
            ("segments", "线段"),
            ("polygons", "多边形"),
            ("circles", "圆"),
            ("ellipses", "椭圆"),
            ("arrows", "箭头"),
            ("polylines", "折线"),
            ("fulcrums", "支点"),
            ("annotations", "标注"),
        ):
            n = len(spec.get(key) or [])
            if n:
                counts.append(f"{label} {n}")
        fig_title = html.escape(str(spec.get("title") or case_title + " · 解析示意图"))
        if mode.startswith("template:"):
            tpl_name = html.escape(mode.split(":", 1)[1])
            kicker = "TEMPLATE → DIAGRAM"
            lead = f"确定性构图模板 {tpl_name}｜按原题结构精确重绘（figure-spec@2.0）"
        else:
            kicker = "TEXT → DIAGRAM"
            lead = f"AI 自动配图（figure-spec@2.0 · {html.escape(str(computed.get('tool_version') or ''))}）"
        caption = (
            f'<div class="fig-caption"><span>{lead}'
            f'｜{" · ".join(counts)}｜figure engine 校验通过</span><span class="ok">✓ 通过</span></div>'
        )
        figure_html = (
            '<div class="card figure-card">'
            f'<div class="fig-head"><div class="fig-title">{fig_title}</div><span class="kicker">{kicker}</span></div>'
            f'<div class="fig-svg">{svg}</div>{caption}</div>'
        )
    else:
        reason = html.escape(str(result.get("reason") or "未生成图形"))
        figure_html = (
            '<div class="card figure-card"><div class="fig-head"><div class="fig-title">解析配图</div>'
            '<span class="kicker">DEGRADED</span></div>'
            f'<div class="degraded">本次未带图：{reason}</div></div>'
        )

    answer = html.escape(str(result.get("answer") or "-"))
    summary = html.escape(str(result.get("summary") or ""))
    stem = html.escape(str(question.get("stem") or ""))
    degraded = bool(result.get("degraded"))

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<base href="{KATEX_DIST.as_uri()}/" />
<title>{html.escape(case_title)} · 题目解析效果图</title>
<style>{katex_css}</style>
<style>{CSS}</style>
<script>{katex_js}</script>
</head>
<body>
<div class="page">
  <div class="topbar">
    <div class="brand"><span class="dot"></span>中学 AI 学习平台 · 题目解析测试
      <span class="sub">讲解 + 自动配图（text → figure）</span></div>
    <div class="top-right"><span class="case-chip">CASE {index:02d} / {total:02d}</span></div>
  </div>
  <div class="grid">
    <section>
      <div class="card">
        <div class="card-head">
          <span class="kicker">题目</span>
          <div class="pills">
            <span class="pill">{html.escape(subject)}</span>
            <span class="pill">{html.escape(qtype)}</span>
            <span class="pill ghost">题库原题</span>
          </div>
        </div>
        <div class="stem math-text">{stem}</div>
        {options_html}
        {orig_html}
        {meta_line}
      </div>
    </section>
    <section>
      <div class="card">
        <div class="card-head"><span class="kicker">解析 · AI 生成</span>
          <div class="pills"><span class="pill ghost">DeepSeek deepseek-chat</span>
          <span class="pill ghost">{html.escape(str(result.get("tool_version") or ""))}</span></div>
        </div>
        <div class="answer-band">
          <span class="label">答案</span>
          <span class="value">{answer}</span>
          <span class="tag">{"已降级：" + html.escape(str(result.get("reason") or "")) if degraded else "讲解与配图均通过校验"}</span>
        </div>
        <div class="summary math-text">{summary}</div>
        <div class="block-title">解题步骤</div>
        <div class="steps">{steps_html}</div>
        {pitfalls_html}
        {knowledge_html}
      </div>
      {figure_html}
    </section>
  </div>
  <div class="footer">
    <span>生成时间：{time.strftime('%Y-%m-%d %H:%M')} ｜ 模型：deepseek-chat（OpenAI 兼容协议） ｜ 配图引擎：figure@2.0.0</span>
    <span>题库：edu_ai.db · 题目解析测试</span>
  </div>
</div>
<script>
(function () {{
  function esc(s) {{
    return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }}
  function renderMath(text) {{
    var out = "";
    var i = 0;
    while (i < text.length) {{
      var dd = text.indexOf("$$", i);
      var d = text.indexOf("$", i);
      if (dd !== -1 && dd === d && text.indexOf("$$", dd + 2) !== -1) {{
        var endDd = text.indexOf("$$", dd + 2);
        out += esc(text.slice(i, dd));
        try {{ out += katex.renderToString(text.slice(dd + 2, endDd), {{displayMode: true, throwOnError: false}}); }}
        catch (e) {{ out += esc(text.slice(dd, endDd + 2)); }}
        i = endDd + 2;
      }} else if (d !== -1) {{
        var end = text.indexOf("$", d + 1);
        if (end === -1) {{ out += esc(text.slice(i)); break; }}
        out += esc(text.slice(i, d));
        try {{ out += katex.renderToString(text.slice(d + 1, end), {{displayMode: false, throwOnError: false}}); }}
        catch (e) {{ out += esc(text.slice(d, end + 1)); }}
        i = end + 1;
      }} else {{
        out += esc(text.slice(i)); break;
      }}
    }}
    return out;
  }}
  document.querySelectorAll(".math-text").forEach(function (el) {{
    el.innerHTML = renderMath(el.textContent || "");
  }});
}})();
</script>
</body>
</html>
"""


def active_cases() -> list[tuple[str, str, str]]:
    only = {x.strip() for x in os.environ.get("EXPLAIN_ONLY", "").split(",") if x.strip()}
    if not only:
        return list(CASES)
    return [case for case in CASES if case[1] in only]


async def run_explain() -> list[dict]:
    import httpx
    from app.main import app

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    katex_css, katex_js = _load_katex_assets()
    results: list[dict] = []
    active = active_cases()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test", timeout=300) as client:
        for idx, (qid, slug, title) in enumerate(active, start=1):
            t0 = time.perf_counter()
            qresp = await client.get(f"/api/v1/questions/{qid}")
            question = qresp.json()["data"]

            images: list[dict] = []
            img_resp = await client.get(f"/api/v1/questions/{qid}/images")
            for meta in img_resp.json().get("data") or []:
                raw = await client.get(f"/api/v1/question-images/{meta['id']}/raw")
                if raw.status_code == 200 and raw.content:
                    b64 = base64.b64encode(raw.content).decode("ascii")
                    images.append(
                        {
                            "mime": "image/png",
                            "b64": b64,
                            "data_uri": f"data:image/png;base64,{b64}",
                            "width": int(meta.get("width") or 0),
                            "height": int(meta.get("height") or 0),
                        }
                    )

            resp = await client.post(f"/api/v1/questions/{qid}/explain")
            body = resp.json()
            if body.get("code") != 0:
                print(f"[{idx}] FAIL {slug}: {resp.status_code} {resp.text[:300]}")
                continue
            result = body["data"]
            (OUT_DIR / f"{slug}.json").write_text(
                json.dumps({"question": question, "result": result}, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            page_html = build_html(
                index=[c[1] for c in CASES].index(slug) + 1,
                total=len(CASES),
                case_title=title,
                question=question,
                result=result,
                images=images,
                katex_css=katex_css,
                katex_js=katex_js,
            )
            (OUT_DIR / f"{slug}.html").write_text(page_html, encoding="utf-8")
            elapsed = time.perf_counter() - t0
            print(
                f"[{idx}/{len(CASES)}] {slug}: answer={result.get('answer')!r} "
                f"steps={len(result.get('steps') or [])} figure={'yes' if result.get('figure') else 'NO'} "
                f"degraded={result.get('degraded')} {elapsed:.1f}s"
            )
            if result.get("degraded"):
                print("    reason:", result.get("reason"))
            results.append({"slug": slug, "title": title, "result": result})
    return results


def screenshot_cards() -> None:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=True)
        page = browser.new_page(viewport={"width": 1280, "height": 900}, device_scale_factor=1.4)
        for _, slug, _ in active_cases():
            html_path = OUT_DIR / f"{slug}.html"
            if not html_path.exists():
                continue
            page.goto(html_path.as_uri(), wait_until="load")
            page.wait_for_timeout(400)
            png_path = OUT_DIR / f"{slug}.png"
            page.screenshot(path=str(png_path), full_page=True)
            print(f"screenshot -> {png_path}")
        browser.close()


def main() -> None:
    results = asyncio.run(run_explain())
    screenshot_cards()
    summary = []
    for _, slug, title in CASES:
        path = OUT_DIR / f"{slug}.json"
        if not path.exists():
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        result = data.get("result") or {}
        summary.append(
            {
                "slug": slug,
                "title": title,
                "answer": result.get("answer"),
                "summary": result.get("summary"),
                "steps": len(result.get("steps") or []),
                "has_figure": bool(result.get("figure")),
                "degraded": result.get("degraded"),
            }
        )
    (OUT_DIR / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("done", len(results), "summary", len(summary))


if __name__ == "__main__":
    main()
