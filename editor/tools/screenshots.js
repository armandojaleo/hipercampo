"use strict";
/**
 * Regenerates the README/Marketplace screenshots: `npm run screenshots`.
 *
 * Every image is the real viewer (media/viewer.*) rendered by tools/preview.js's
 * standalone page in Chromium, fed the invented data in tools/showcase.js. Nothing
 * is painted over or retouched; the side-by-side images are three real panels laid
 * out next to each other at the side bar's width.
 *
 * Writes, for en and es:
 *   media/screenshots/sidebar-dark-<lang>.png   List · Facts · Status, 340px each
 *   media/screenshots/sidebar-light-<lang>.png  List · Ideas · Tokens, 340px each
 *   media/screenshots/map-dark-<lang>.png       the Map in a wide panel, a node open
 *
 * Not VS Code itself: the theme variables are injected (preview.js's palettes).
 */
const fs = require("fs");
const path = require("path");
const { chromium } = require("@playwright/test");
const { buildStandalone, findBrowser } = require("./preview");
const { graph, payloads } = require("./showcase");

const OUT = path.join(__dirname, "..", "media", "screenshots");
const TMP = path.join(__dirname, "preview-out", "shots");
const W = 340, H = 720, GAP = 20, PAD = 24;
const BG = { dark: "#181818", light: "#f3f3f3" };
const url = (f) => "file:///" + f.split(path.sep).join("/");

/** One panel page: the viewer on `view`, then the view's own payload, as the host sends it. */
function panel(lang, theme, view, home) {
  const data = Object.assign(graph(lang), { home });
  const p = payloads(lang);
  const msg = { facts: ["facts", p.facts], ideas: ["ideas", p.ideas], tokens: ["tokens", p.tokens],
    status: ["status", p.status], log: ["log", p.log] }[view];
  const after = msg
    ? `<script>window.dispatchEvent(new MessageEvent("message",{data:${JSON.stringify({ type: msg[0], data: msg[1] })}}));</script>`
    : "";
  const html = buildStandalone(lang, view, data, theme).replace("</body>", after + "</body>");
  const file = path.join(TMP, `${lang}-${theme}-${view}.html`);
  fs.writeFileSync(file, html, "utf8");
  return file;
}

function composite(lang, theme, views, home) {
  const frames = views.map((v, i) => `<iframe src="${url(panel(lang, theme, v, i === 0 ? home : null))}"></iframe>`).join("");
  const border = theme === "dark" ? "#2b2b2b" : "#e5e5e5";
  const html = `<!DOCTYPE html><html><head><style>
    html,body{margin:0;background:${BG[theme]};}
    body{display:flex;gap:${GAP}px;padding:${PAD}px;}
    iframe{width:${W}px;height:${H}px;border:1px solid ${border};border-radius:6px;
      box-shadow:0 4px 18px rgba(0,0,0,${theme === "dark" ? ".45" : ".12"});}
  </style></head><body>${frames}</body></html>`;
  const file = path.join(TMP, `${lang}-${theme}-composite.html`);
  fs.writeFileSync(file, html, "utf8");
  return { file, width: PAD * 2 + views.length * (W + 2) + (views.length - 1) * GAP, height: PAD * 2 + H + 2 };
}

async function shootComposite(browser, lang, theme, views, home, name) {
  const c = composite(lang, theme, views, home);
  const page = await browser.newPage({ viewport: { width: c.width, height: c.height }, deviceScaleFactor: 2 });
  await page.goto(url(c.file), { waitUntil: "load" });
  await page.waitForTimeout(1200);
  const out = path.join(OUT, `${name}-${lang}.png`);
  await page.screenshot({ path: out });
  await page.close();
  return out;
}

async function shootMap(browser, lang) {
  const page = await browser.newPage({ viewport: { width: 1100, height: 680 }, deviceScaleFactor: 2 });
  await page.goto(url(panel(lang, "dark", "graph", null)), { waitUntil: "load" });
  await page.waitForTimeout(2500);   // let the layout settle and fit
  // Open one node's detail: find a gold (semantic) node by its pixels and click it.
  const at = await page.evaluate(() => {
    const c = document.getElementById("graph-canvas");
    const ctx = c.getContext("2d"), dpr = window.devicePixelRatio || 1;
    const img = ctx.getImageData(0, 0, c.width, c.height).data;
    const hits = [];
    for (let y = 0; y < c.height; y += 3) for (let x = 0; x < c.width; x += 3) {
      const i = (y * c.width + x) * 4;
      if (Math.abs(img[i] - 0xd9) < 6 && Math.abs(img[i + 1] - 0xa6) < 6 && Math.abs(img[i + 2] - 0x48) < 6) hits.push([x / dpr, y / dpr]);
    }
    if (!hits.length) return null;
    const r = c.getBoundingClientRect();
    const cx = r.width / 2, cy = r.height / 2;
    hits.sort((a, b) => Math.hypot(a[0] - cx, a[1] - cy) - Math.hypot(b[0] - cx, b[1] - cy));
    return { x: r.left + hits[0][0], y: r.top + hits[0][1] };
  });
  if (at) {
    await page.mouse.move(at.x, at.y);
    await page.mouse.down(); await page.mouse.up();
    await page.waitForTimeout(600);
  }
  const out = path.join(OUT, `map-dark-${lang}.png`);
  await page.screenshot({ path: out });
  await page.close();
  return out;
}

async function main() {
  fs.mkdirSync(TMP, { recursive: true });
  const exe = findBrowser();
  const browser = await chromium.launch(exe ? { executablePath: exe } : {});
  try {
    for (const lang of ["en", "es"]) {
      console.log("·", path.relative(process.cwd(), await shootComposite(browser, lang, "dark", ["list", "facts", "status"], "shop", "sidebar-dark")));
      console.log("·", path.relative(process.cwd(), await shootComposite(browser, lang, "light", ["list", "ideas", "tokens"], null, "sidebar-light")));
      console.log("·", path.relative(process.cwd(), await shootMap(browser, lang)));
    }
  } finally {
    await browser.close();
  }
}

if (require.main === module) main().catch((e) => { console.error(e); process.exit(1); });
