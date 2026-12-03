"use strict";

// Usability at the width people actually use: VS Code's side bar, about 300px.
//
// "The panel does not scroll sideways" (adversarial.spec.js) passed while seven of
// the nine tabs were clipped out of sight behind a scroll strip with no cue, the
// filter controls were 13–21px tall, and the actions were unlabelled emoji. A layout
// can be "not overflowing" and still be unusable; these tests check what a person
// needs: can they REACH every view, HIT every control, and READ what each one does.
//
// Each test here was seen failing against the viewer before the redesign.

const { test, expect, openViewer, send } = require("./fixture");

const SIDEBAR = { width: 300, height: 760 };
const VIEWS = ["list", "graph", "timeline", "axes", "ideas", "facts", "predictions", "tokens",
  "log", "status"];

test("at side-bar width every view is reachable: a visible tab or an item under More",
  async ({ page }) => {
    await page.setViewportSize(SIDEBAR);
    const errors = await openViewer(page);
    const reach = await page.evaluate(() => {
      const inView = (el) => {
        const r = el.getBoundingClientRect();
        return r.width > 0 && r.left >= 0 && r.right <= window.innerWidth + 0.5;
      };
      const tabs = [...document.querySelectorAll(".tab[data-view]")]
        .filter(inView).map((t) => t.dataset.view);
      const more = document.getElementById("tab-more");
      const menu = more && inView(more)
        ? [...document.querySelectorAll("#tab-menu [data-goto]")].map((b) => b.dataset.goto) : [];
      return [...tabs, ...menu];
    });
    expect(reach.sort()).toEqual([...VIEWS].sort());

    // And the menu actually takes you there.
    await page.locator("#tab-more").click();
    await page.locator('#tab-menu [data-goto="status"]').click();
    await expect(page.locator("#view-status")).toHaveClass(/active/);
    // The active view is never hidden inside the menu.
    await expect(page.locator('.tab[data-view="status"]')).toBeVisible();
    expect(errors).toEqual([]);
  });

test("at side-bar width every header control is big enough to hit (≥ 22px)",
  async ({ page }) => {
    await page.setViewportSize(SIDEBAR);
    const errors = await openViewer(page);   // list view: every query control is shown
    const tiny = await page.evaluate(() => {
      const out = [];
      for (const el of document.querySelectorAll("header button, header select, header input, nav button")) {
        if (el.closest(".menu")) continue;
        // A checkbox is hit through its label; measure what the pointer can land on.
        const target = (el.type === "checkbox" && el.closest("label")) || el;
        const r = target.getBoundingClientRect();
        if (!r.width) continue;   // not displayed
        if (r.height < 22 || r.width < 22) out.push(`${el.id || el.className} ${Math.round(r.width)}×${Math.round(r.height)}`);
      }
      return out;
    });
    expect(tiny).toEqual([]);
    expect(errors).toEqual([]);
  });

test("icon buttons say what they do to a screen reader, not only in a tooltip",
  async ({ page }) => {
    const errors = await openViewer(page);
    const unnamed = await page.evaluate(() =>
      [...document.querySelectorAll("#tabs ~ main .card button, header .tools button")]
        .filter((b) => !(b.getAttribute("aria-label") || "").trim())
        .map((b) => b.outerHTML.slice(0, 80)));
    expect(unnamed).toEqual([]);
    expect(errors).toEqual([]);
  });

test("the scope label tells the truth: it names the context on screen, not 'all contexts'",
  async ({ page }) => {
    const mk = (id, namespace) => ({ id, text: `${namespace} #${id}`, kind: "episodic", namespace,
      importance: 0.5, confidence: 0.5, strength: 0.5, last_access: Date.now() / 1000, access_count: 1 });
    const errors = await openViewer(page, { data: { home: "proj-here",
      nodes: [mk(1, "proj-here"), mk(2, "proj-here"), mk(3, "elsewhere")], edges: [] } });
    // The host's SCOPE string is a fixed "all contexts"; the panel opened filtered to
    // proj-here and still printed it.
    await expect(page.locator("#view-list .card")).toHaveCount(2);
    await expect(page.locator("#scope")).toHaveText("proj-here");
    await page.locator("#all").check();
    await expect(page.locator("#scope")).toHaveText("all contexts");
    expect(errors).toEqual([]);
  });

test("the empty state says its hint once", async ({ page }) => {
  const errors = await openViewer(page);
  await page.locator("#q").fill("zzz-nothing-matches");
  const text = await page.locator("#empty").innerText();
  const hint = "Try clearing the search";
  expect(text.split(hint).length - 1).toBe(1);
  expect(errors).toEqual([]);
});

test("controls that do nothing in a view are not shown there", async ({ page }) => {
  const errors = await openViewer(page);
  await page.locator('[data-view="status"]').click();
  await send(page, { type: "status", data: {} });
  await expect(page.locator("#q")).toBeHidden();
  await expect(page.locator("#kind")).toBeHidden();
  await page.locator('[data-view="graph"]').click();
  await expect(page.locator("#q")).toBeVisible();
  await expect(page.locator("#sort")).toBeHidden();   // the map has no order
  await page.locator('[data-view="list"]').click();
  await expect(page.locator("#sort")).toBeVisible();
  expect(errors).toEqual([]);
});

// --- light theme ---------------------------------------------------------------
// Context names, the map's states and the log were colored for a dark background.
// On VS Code's light theme a context name in hsl(h 60% 55%) — yellow for many names —
// sat at about 2:1 against white. WCAG asks 4.5:1 for text this size; 3:1 is the
// floor used here, the bar for large or bold text, so a failure is unambiguous.
function contrastScript() {
  const lin = (c) => { c /= 255; return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; };
  const rgb = (s) => (/rgba?\(([^)]+)\)/.exec(s) || [, "0,0,0"])[1].split(",").map(Number);
  const L = (s) => { const [r, g, b] = rgb(s); return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b); };
  const bg = L(getComputedStyle(document.body).backgroundColor);
  return [...document.querySelectorAll("#view-list .ns")].map((el) => {
    const fg = L(getComputedStyle(el).color);
    const ratio = (Math.max(fg, bg) + 0.05) / (Math.min(fg, bg) + 0.05);
    return { ns: el.textContent, ratio: Math.round(ratio * 100) / 100 };
  });
}

for (const theme of ["light", "dark"]) {
  test(`context names are readable on the ${theme} theme (contrast ≥ 3:1)`, async ({ page }) => {
    const names = ["app", "infra", "notes", "docs", "research", "personal", "hipercampo", "default"];
    const nodes = names.map((namespace, i) => ({ id: i + 1, text: `memory ${i}`, kind: "episodic",
      namespace, importance: 0.5, confidence: 0.5, strength: 0.5, last_access: Date.now() / 1000, access_count: 1 }));
    const errors = await openViewer(page, { theme, data: { nodes, edges: [] } });
    const low = (await page.evaluate(contrastScript)).filter((x) => x.ratio < 3);
    expect(low).toEqual([]);
    expect(errors).toEqual([]);
  });
}
