"use strict";

// Adversarial tests: what the viewer does with data it did not expect.
//
// Every payload the panel renders comes from the user's own database, but a memory
// can carry text the agent copied from anywhere — a web page, a log, a pasted
// issue. "Memory-borne injection" is an open item in SECURITY.md, and the viewer is
// the place that text gets turned into HTML.
//
// The standalone page used here has NO Content-Security-Policy (preview.js strips
// it), so an injected `onerror` WOULD run. These tests are deliberately stricter
// than production: in VS Code the nonce CSP would stop the script, but an injected
// <button data-act="purge"> would still get a real click handler bound to it.
//
// Four families:
//   1. poison: markup in every string field of every panel must not become markup;
//   2. fidelity: the same text must READ as written, not double-escaped;
//   3. malformed payloads: a bad message must not throw, nor leave the panel stuck;
//   4. names that collide with Object.prototype ("constructor", "__proto__").

const { test, expect, openViewer, send, SAMPLE } = require("./fixture");

const POISON = '<img data-pwn="1" src=x onerror="window.__pwn=(window.__pwn||0)+1">'
  + '<button data-act="purge" data-pwn="1">x</button>';
// Text a real memory might hold: ampersands, angle brackets, quotes. It must be
// shown exactly like this — not as markup, and not as "&amp;lt;".
const LITERAL = `R&D <b>bold</b> "q" 'a'`;

async function noInjection(page) {
  expect(await page.locator("[data-pwn]").count()).toBe(0);
  expect(await page.evaluate(() => window.__pwn || 0)).toBe(0);
}

// --- payloads with a hostile string in every TEXT field each panel reads ---------
// Only fields the CLI emits as strings. Ids, pids, counts and sizes are numbers the
// CLI types (tests/contracts/test_viewer_json.py); the viewer interpolates them raw
// and that is an accepted assumption, not an oversight: a probe of every leaf found
// that only those numeric fields, plus servers[].version, turned into markup.
const hostile = (s) => ({
  status: {
    version: s, python: s, paused: false,
    db: { healthy: true, integrity: s, schema: 5, schema_expected: 5, writable: true,
          size: 1024, path: s },
    stats: { total: 18, active_episodic: 3, semantic: 2, dormant: 1, archived: 0,
             by_context: { [s]: 3 }, tokens: { budget_per_turn: 350 } },
    mcp: { running: 1, servers: [{ pid: 4242, namespace: s, db: s, version: s,
                                    stale: true, started_at: 0 }] },
    log: { enabled: true, path: s, last_activity: 0 },
  },
  tokens: {
    summary: { total: 100, today: 10, injections: 2, saved_by_budget: 5,
               avg_per_injection: 100, hook_budget: 350, identity_budget: 500, method: s },
    series: [{ ts: s, tok: 50, label: s }],
  },
  log: { path: s, entries: [{ ts: s, action: s, message: s, raw: s }] },
  ideas: { bridges: [{ a: s, b: s, via: s, a_id: 1, b_id: 2, similarity: 0.5 }] },
  facts: { count: 1, namespace: s, facts: [{ id: 1,
    fields: { subject: s, predicate: s, object: s, time: s, source: s },
    current: false, context: null }] },
  // `status` is hostile too: the viewer must map an unknown verdict to "open",
  // never paste it into a class name or look it up on a dictionary's prototype.
  predictions: { count: 1, namespace: s, predictions: [{ id: 1, context: null,
    claim: s, because: s, confidence: 0.8, status: s, outcome: s,
    created: 0, resolved_at: 0 }],
    calibration: { [s]: { resolved: 1, open: 1, hit_rate: 0, mean_confidence: 0.8,
      brier: 0.64, oldest_open_days: 2, summary: s,
      by_confidence: [{ range: s, n: 1, hit_rate: 0 }] } } },
});

const PANELS = ["status", "tokens", "log", "ideas", "facts", "predictions"];

for (const panel of PANELS) {
  test(`${panel}: markup in any field stays text`, async ({ page }) => {
    const errors = await openViewer(page, { view: panel });
    await send(page, { type: panel, data: hostile(POISON)[panel] });
    await expect(page.locator(`#view-${panel}`)).toContainText("data-pwn");
    await noInjection(page);
    expect(errors).toEqual([]);
  });
}

test("memory list, map detail and search results: markup in kind, namespace and text stays text",
  async ({ page }) => {
    const evil = { ...SAMPLE.nodes[0], id: 1, kind: POISON, namespace: POISON, text: POISON,
                   recall_mode: POISON, visited: 3, score: 0.5 };
    const errors = await openViewer(page, { data: { nodes: [evil, SAMPLE.nodes[1]], edges: [] } });
    await noInjection(page);
    await send(page, { type: "search-result", memories: [evil] });
    await noInjection(page);
    await page.locator('[data-view="timeline"]').click();
    await noInjection(page);
    await page.locator('[data-view="graph"]').click();
    await noInjection(page);
    expect(errors).toEqual([]);
  });

test("a host error message is shown as text", async ({ page }) => {
  const errors = await openViewer(page);
  await send(page, { type: "error", message: POISON });
  await expect(page.locator("#error")).toContainText("data-pwn");
  await noInjection(page);
  expect(errors).toEqual([]);
});

// --- fidelity: escaped once, exactly -------------------------------------------
for (const panel of ["log", "ideas", "facts", "predictions"]) {
  test(`${panel}: text with & < > and quotes reads as written, not double-escaped`,
    async ({ page }) => {
      const errors = await openViewer(page, { view: panel });
      await send(page, { type: panel, data: hostile(LITERAL)[panel] });
      const shown = await page.locator(`#view-${panel}`).innerText();
      expect(shown).toContain(LITERAL);
      expect(shown).not.toMatch(/&amp;|&lt;|&gt;|&quot;|&#39;/);
      expect(errors).toEqual([]);
    });
}

test("tokens: the counting method reads as written", async ({ page }) => {
  const errors = await openViewer(page, { view: "tokens" });
  await send(page, { type: "tokens", data: hostile(LITERAL).tokens });
  const shown = await page.locator("#view-tokens .hint").last().innerText();
  expect(shown).toContain(LITERAL);
  expect(shown).not.toMatch(/&amp;|&lt;/);
  expect(errors).toEqual([]);
});

// --- malformed payloads --------------------------------------------------------
// What a partial answer from the CLI costs: a missing or null SECTION must not throw
// nor leave the panel stuck on "Loading…" once a good message follows. Null entries
// INSIDE arrays are not tested: the CLI builds those arrays row by row and cannot
// emit them, and guarding every loop against them would be code for a case that
// does not exist.
const MALFORMED = {
  status: [{}, { db: null, stats: null, mcp: null, log: null },
           { mcp: { servers: [] } }, { stats: { by_context: null } }],
  tokens: [{}, { summary: null, series: null }, { series: [] }],
  log: [{}, { entries: null }, { entries: [] }],
  ideas: [{}, { bridges: null }, { bridges: [{}] }],
  facts: [{}, { facts: null }, { facts: [] }],
  predictions: [{}, { predictions: null, calibration: null }, { predictions: [] },
                { predictions: [{}], calibration: { x: null, y: { by_confidence: null } } }],
};

for (const panel of PANELS) {
  test(`${panel}: malformed payloads do not throw and the panel recovers`, async ({ page }) => {
    const errors = await openViewer(page, { view: panel });
    for (const bad of MALFORMED[panel]) await send(page, { type: panel, data: bad });
    // Then a good one: the panel must render it, not stay broken.
    await send(page, { type: panel, data: hostile("recovered-ok")[panel] });
    await expect(page.locator(`#view-${panel}`)).toContainText("recovered-ok");
    expect(errors).toEqual([]);
  });
}

test("memories with missing or null fields do not break the list, timeline or map",
  async ({ page }) => {
    const odd = [
      { id: 1 },                                             // nothing but an id
      { id: 2, text: null, namespace: null, kind: null },
      { id: 3, text: "ok", importance: null, confidence: null, strength: null },
    ];
    const errors = await openViewer(page, { data: { nodes: odd, edges: [{ src: 1, dst: 99 }] } });
    await page.locator('[data-view="timeline"]').click();
    await page.locator('[data-view="graph"]').click();
    await page.locator('[data-view="list"]').click();
    await expect(page.locator("#view-list")).toContainText("ok");
    expect(errors).toEqual([]);
  });

test("a message with an unknown type or no payload is ignored", async ({ page }) => {
  const errors = await openViewer(page);
  await page.evaluate(() => {
    for (const d of [42, "x", {}, { type: "nope" }, { type: "data" }])
      window.dispatchEvent(new MessageEvent("message", { data: d }));
  });
  await page.locator('[data-view="list"]').click();
  expect(errors).toEqual([]);
});

// --- names that are also Object.prototype keys --------------------------------
test("log actions named like prototype keys render their name, not a function body",
  async ({ page }) => {
    const errors = await openViewer(page, { view: "log" });
    await send(page, { type: "log", data: { path: "/x", entries: [
      { ts: "2026-08-10 12:00:00", action: "constructor", message: "m", raw: "" },
      { ts: "2026-08-10 12:00:01", action: "toString", message: "m", raw: "" },
    ] } });
    const html = await page.locator("#view-log").innerHTML();
    expect(html).not.toContain("native code");
    expect(html).not.toContain("[object");
    expect(errors).toEqual([]);
  });

test("a namespace called __proto__ is a context like any other", async ({ page }) => {
  const nodes = [{ ...SAMPLE.nodes[0], id: 1, namespace: "__proto__", text: "proto memory" },
                 { ...SAMPLE.nodes[1], id: 2, namespace: "app", text: "app memory" }];
  const errors = await openViewer(page, { data: { nodes, edges: [] } });
  await expect(page.locator("#chips")).toContainText("__proto__");
  await expect(page.locator("#view-list")).toContainText("proto memory");
  expect(errors).toEqual([]);
});

// --- layout in a narrow sidebar ------------------------------------------------
// Found by the hostile-text probe, but NOT caused by it: with the ordinary sample
// data the whole panel scrolled sideways below 340px (37px at 300), because the
// search input kept its intrinsic width and pushed the mode selector out. VS Code's
// side bar is commonly about 300px wide, so this was what real users saw.
for (const width of [240, 300]) {
  test(`at ${width}px the panel does not scroll sideways`, async ({ page }) => {
    await page.setViewportSize({ width, height: 700 });
    const errors = await openViewer(page);
    const overflow = await page.evaluate(() =>
      document.documentElement.scrollWidth - document.documentElement.clientWidth);
    expect(overflow).toBeLessThanOrEqual(0);
    expect(errors).toEqual([]);
  });
}

test("a long URL in a memory wraps instead of widening the card", async ({ page }) => {
  await page.setViewportSize({ width: 300, height: 700 });
  const url = "https://example.com/" + "a1b2c3d4".repeat(40);
  const errors = await openViewer(page, { data: { nodes: [{ ...SAMPLE.nodes[0], text: url }], edges: [] } });
  const card = page.locator("#view-list .card").first();
  const [cw, vw] = await card.evaluate((e) => [e.scrollWidth, e.clientWidth]);
  expect(cw).toBeLessThanOrEqual(vw);
  expect(errors).toEqual([]);
});
