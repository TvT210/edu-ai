/**
 * 临时脚本（用完即删）：用 CDP 抓图片批改页在 4 套配色下的截图。
 *
 * 目的：验收要求"页面在四套配色下都不刺眼（深浅都要看）"，
 * 静态看类名不够，必须真的渲染出来看。
 */
import { spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

const CHROME = "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
const PORT = 9222;
const URL_PAGE = "http://127.0.0.1:3100/assignments/photo";
const OUT_DIR = path.resolve(".theme-check");
const THEMES = ["mist", "forest", "night", "amber"];

const PNG_1x1 =
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==";

fs.mkdirSync(OUT_DIR, { recursive: true });
const uploadFile = path.join(OUT_DIR, "homework.png");
fs.writeFileSync(uploadFile, Buffer.from(PNG_1x1, "base64"));

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const chrome = spawn(CHROME, [
  "--headless=new",
  `--remote-debugging-port=${PORT}`,
  `--user-data-dir=${path.join(OUT_DIR, "profile")}`,
  "--window-size=1440,1200",
  "--no-first-run",
  "--no-default-browser-check",
  "--disable-gpu",
  "about:blank",
]);
chrome.stderr.on("data", () => {});

async function browserWs() {
  for (let i = 0; i < 60; i += 1) {
    try {
      const res = await fetch(`http://127.0.0.1:${PORT}/json/version`);
      const json = await res.json();
      if (json.webSocketDebuggerUrl) return json.webSocketDebuggerUrl;
    } catch {
      /* 还没起来 */
    }
    await sleep(500);
  }
  throw new Error("Chrome 调试端口没起来");
}

const wsUrl = await browserWs();
const ws = new WebSocket(wsUrl);
await new Promise((resolve, reject) => {
  ws.addEventListener("open", resolve, { once: true });
  ws.addEventListener("error", reject, { once: true });
});

let seq = 0;
const pending = new Map();
ws.addEventListener("message", (event) => {
  const msg = JSON.parse(event.data);
  if (msg.id && pending.has(msg.id)) {
    const { resolve, reject } = pending.get(msg.id);
    pending.delete(msg.id);
    if (msg.error) reject(new Error(JSON.stringify(msg.error)));
    else resolve(msg.result);
  }
});

function send(method, params = {}, sessionId) {
  const id = ++seq;
  const payload = { id, method, params };
  if (sessionId) payload.sessionId = sessionId;
  ws.send(JSON.stringify(payload));
  return new Promise((resolve, reject) => pending.set(id, { resolve, reject }));
}

const { targetId } = await send("Target.createTarget", { url: "about:blank" });
const { sessionId } = await send("Target.attachToTarget", { targetId, flatten: true });

await send("Page.enable", {}, sessionId);
await send("Runtime.enable", {}, sessionId);
await send("DOM.enable", {}, sessionId);

async function gotoPage() {
  await send("Page.navigate", { url: URL_PAGE }, sessionId);
  await sleep(3500);
}

async function evaluate(expression) {
  const res = await send(
    "Runtime.evaluate",
    { expression, awaitPromise: true, returnByValue: true },
    sessionId,
  );
  return res?.result?.value;
}

async function shot(name) {
  const res = await send(
    "Page.captureScreenshot",
    { format: "png", captureBeyondViewport: true },
    sessionId,
  );
  fs.writeFileSync(path.join(OUT_DIR, `${name}.png`), Buffer.from(res.data, "base64"));
  process.stdout.write(`saved ${name}.png\n`);
}

async function setTheme(theme) {
  // 只改 <html data-theme>：配色是 CSS 变量，切主题不用重载（重载会把批改结果冲掉）
  await evaluate(`document.documentElement.dataset.theme = "${theme}"`);
  await sleep(900);
}

await gotoPage();

for (const theme of THEMES) {
  await setTheme(theme);
  await shot(`upload-${theme}`);
}

// 窄屏下的上传页
await send(
  "Emulation.setDeviceMetricsOverride",
  { width: 390, height: 844, deviceScaleFactor: 2, mobile: true },
  sessionId,
);
await sleep(1200);
await shot("upload-mobile-mist");
await send(
  "Emulation.setDeviceMetricsOverride",
  { width: 1440, height: 1200, deviceScaleFactor: 1, mobile: false },
  sessionId,
);
await sleep(800);

// 走一遍上传 → 批改 → 结果，之后每套配色各截一张结果页
await evaluate(`window.localStorage.setItem("edu-ai.theme", "mist")`);
await send("Page.reload", {}, sessionId);
await sleep(3000);

const doc = await send("DOM.getDocument", { depth: -1 }, sessionId);
void doc;
// 用 DataTransfer 造一个 File 塞进 input，再手动派发 change（React 才能收到）
const picked = await evaluate(`
  (() => {
    const input = document.querySelector('input[type="file"]');
    if (!input) return "no-input";
    const dt = new DataTransfer();
    dt.items.add(new File(["x"], "homework.png", { type: "image/png" }));
    input.files = dt.files;
    input.dispatchEvent(new Event("change", { bubbles: true }));
    return "ok";
  })()
`);
process.stdout.write(`file pick: ${picked}\n`);
await sleep(800);
const clicked = await evaluate(`
  (() => {
    const btn = Array.from(document.querySelectorAll("button")).find((b) => b.textContent.includes("开始批改"));
    if (btn) btn.click();
    return Boolean(btn);
  })()
`);
process.stdout.write(`click submit: ${clicked}\n`);
await sleep(6000);
const hasResult = await evaluate(
  `document.body.innerText.includes("本次成绩")`,
);
process.stdout.write(`result rendered: ${hasResult}\n`);

for (const theme of THEMES) {
  await setTheme(theme);
  await shot(`result-${theme}`);
}

// 窄屏（手机）下的结果页
await send(
  "Emulation.setDeviceMetricsOverride",
  { width: 390, height: 844, deviceScaleFactor: 2, mobile: true },
  sessionId,
);
await sleep(1200);
await shot("result-mobile-mist");
await evaluate(`document.documentElement.dataset.theme = "amber"`);
await sleep(900);
await shot("result-mobile-amber");

ws.close();
chrome.kill();
process.exit(0);
