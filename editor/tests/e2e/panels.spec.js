"use strict";

// Regression tests for the three bugs that actually SHIPPED through the viewer.
//
// All three were the same shape: the Python CLI emits JSON, the viewer reads it in
// JavaScript, and a renamed key breaks a panel SILENTLY — no exception, no failing
// test, just a value that renders empty or wrong.
//
// tests/contracts/test_viewer_json.py (Python side) checks the key NAMES line up.
// These check the other half: that the panel actually puts the value on screen. A
// contract test would not have caught a panel that reads the right key and then
// renders nothing.

const { test, expect, openViewer, send } = require("./fixture");

test("the token panel shows the counting method, not an empty hint", async ({ page }) => {
  // The bug: the CLI renamed `metodo` to `method` and the viewer kept reading
  // `s.metodo`, so this line rendered blank. Nothing failed; the note just vanished.
  const errors = await openViewer(page, { view: "tokens" });
  await send(page, {
    type: "tokens",
    data: {
      summary: {
        total: 65451, today: 890, injections: 160, saved_by_budget: 5929,
        avg_per_injection: 409, hook_budget: 350, identity_budget: 500,
        estimated: true, method: "estimated at 3.7 characters per token",
      },
      series: [{ ts: "2026-08-10 12:00:00", tok: 120, label: "injected" }],
    },
  });
  const hint = page.locator("#view-tokens .hint").last();
  await expect(hint).toContainText("3.7 characters per token");
  await expect(page.locator("#view-tokens")).toContainText("65451");
  expect(errors).toEqual([]);
});

test("the opt-in banner reflects the project state instead of always saying off",
  async ({ page }) => {
    // The bug (caught before shipping): the viewer read `PROJECT.enabled` while the
    // CLI emits `enabled_here`, so the banner would have claimed every project was
    // off, forever — with no error anywhere.
    const errors = await openViewer(page);
    const banner = page.locator("#optin-banner");

    await send(page, { type: "project",
                       data: { here: "/tmp/p", enabled_here: false, opt_in_adopted: true } });
    await expect(banner).toBeVisible();
    await expect(page.locator("#optin-enable")).toHaveText(/Enable here/i);

    // Enabled AND configured: nothing to say, so no permanent banner.
    await send(page, { type: "project",
                       data: { here: "/tmp/p", enabled_here: true, opt_in_adopted: true } });
    await expect(banner).toBeHidden();

    // Enabled but NOT yet adopted is a THIRD state and must not look like the
    // second one: the user needs to know opt-in is available but unconfigured.
    await send(page, { type: "project",
                       data: { here: "/tmp/p", enabled_here: true, opt_in_adopted: false } });
    await expect(banner).toBeVisible();
    expect(errors).toEqual([]);
  });

test("log rows show their action instead of a question mark", async ({ page }) => {
  // The bug: an unescaped newline in a remembered text split a log entry in two,
  // and the orphaned half had no timestamp and no action — which this panel renders
  // as "?". Reported by a human as "the logs don't show, it shows ?".
  const errors = await openViewer(page, { view: "log" });
  await send(page, {
    type: "log",
    data: {
      path: "/tmp/hipercampo.log",
      entries: [
        { ts: "2026-08-10 12:00:00", action: "recall", message: "2 result(s)", raw: "" },
        { ts: "2026-08-10 12:00:01", action: "remember", message: "stored id=7", raw: "" },
      ],
    },
  });
  const acciones = page.locator("#view-log .lact");
  await expect(acciones).toHaveCount(2);
  // NEWEST FIRST — the panel reverses the CLI's chronological order on purpose.
  // Pinned here because the first version of this test assumed the opposite and
  // failed: the ordering is a decision, so it should break loudly if it changes.
  await expect(acciones.first()).toHaveText("remember");
  await expect(acciones.nth(1)).toHaveText("recall");
  await expect(page.locator("#view-log")).not.toContainText("?");
  expect(errors).toEqual([]);
});

test("a log entry with no action degrades visibly rather than silently",
  async ({ page }) => {
    // The complement: an orphan line is now filtered when READ, but if one ever
    // reaches the panel it must be obvious, not invisible. "?" is the honest
    // rendering — this pins that behaviour so it is a decision, not an accident.
    const errors = await openViewer(page, { view: "log" });
    await send(page, {
      type: "log",
      data: { path: "/tmp/x.log", entries: [{ ts: "", action: "", message: "", raw: "" }] },
    });
    await expect(page.locator("#view-log .lact")).toHaveText("?");
    expect(errors).toEqual([]);
  });

test("the facts panel renders the role triple and marks closed facts",
  async ({ page }) => {
    // Facts are the VSA differentiator and the least exercised panel. It binds
    // `fields`, `current`, `context` and `id`; `current` in particular decides
    // whether a fact reads as history or as truth.
    const errors = await openViewer(page, { view: "facts" });
    await send(page, {
      type: "facts",
      data: {
        count: 2, namespace: "test",
        facts: [
          { id: 1, fields: { subject: "the dog", predicate: "bites", object: "the man" },
            current: true, context: "test" },
          { id: 2, fields: { subject: "the server", predicate: "lives in", object: "Frankfurt" },
            current: false, context: "test" },
        ],
      },
    });
    const fichas = page.locator("#view-facts .fact");
    await expect(fichas).toHaveCount(2);
    await expect(fichas.first()).toContainText("bites");
    await expect(fichas.first()).toContainText("the man");
    // The closed one must be visibly different, or history reads as current truth.
    await expect(fichas.nth(1)).toHaveClass(/cerrado/);
    expect(errors).toEqual([]);
  });

test("the predictions panel shows each verdict and the calibration against stated confidence",
  async ({ page }) => {
    // The point of the panel is the GAP between what was stated and what happened:
    // 80% stated, 0% right must read as overconfident, and a failed prediction must
    // not look like an open one.
    const errors = await openViewer(page, { view: "predictions" });
    await send(page, {
      type: "predictions",
      data: {
        count: 2, namespace: "*",
        predictions: [
          { id: 2, context: "test", claim: "forgetting halves the tokens", because: "",
            confidence: 0.6, status: "open", outcome: null, created: 0, resolved_at: null },
          { id: 1, context: "test", claim: "a synonym lexicon helps recall",
            because: "covers more words", confidence: 0.8, status: "wrong",
            outcome: "sank the bench 0.742 -> 0.472", created: 0, resolved_at: 0 },
        ],
        calibration: { test: { resolved: 1, open: 1, hit_rate: 0, mean_confidence: 0.8,
          overconfidence: 0.8, brier: 0.64, oldest_open_days: 3,
          by_confidence: [{ range: "70%-90%", n: 1, hit_rate: 0 }] } },
      },
    });
    const cards = page.locator("#view-predictions .pred");
    await expect(cards).toHaveCount(2);
    await expect(cards.nth(0)).toHaveClass(/pred-open/);
    await expect(cards.nth(1)).toHaveClass(/pred-wrong/);
    await expect(cards.nth(1)).toContainText("sank the bench");
    await expect(cards.nth(1)).toContainText("covers more words");
    const cal = page.locator("#view-predictions .pred-cal");
    await expect(cal).toContainText("80%");
    await expect(cal).toContainText("overconfident");
    await expect(cal).toContainText("70%-90%");
    await expect(cal).toContainText("0.640");
    expect(errors).toEqual([]);
  });

test("an idea card flattens a multi-line consolidated memory instead of cutting it mid-sentence",
  async ({ page }) => {
    // The bug (reported by a human as "I visited Ideas but I don't get them"): a
    // consolidated memory's text is a multi-line bulleted summary. The card sliced
    // the first 70 RAW characters, so bullets and line breaks landed mid-word —
    // it read as garbage, not as an idea. Whitespace must collapse before cutting.
    const errors = await openViewer(page, { view: "ideas" });
    const messy = "[grouped x2]\n· Cross-platform stdlib RSS measurement added, "
      + "with a long trailing detail that must not survive uncut into the headline.";
    await send(page, {
      type: "ideas",
      data: {
        bridges: [{
          a: messy, b: "a short memory", via: "a shared checkpoint",
          a_id: 1, b_id: 2, similarity: 0.42,
        }],
      },
    });
    const headline = page.locator("#view-ideas .idea-h");
    const text = await headline.textContent();
    expect(text).not.toMatch(/\n\s*·/);   // no raw bullet/line-break mid-headline
    expect(text).toMatch(/…/);            // visibly cut, not silently truncated
    expect(errors).toEqual([]);
  });

// --- the seams the contract test did not cover, and the budget's "no limit" ---------

const tokensWith = (summary, series = []) => ({ type: "tokens", data: {
  summary: { total: 1, today: 1, injections: 1, saved_by_budget: 0, avg_per_injection: 100,
             hook_budget: 350, identity_budget: 500, method: "m", ...summary },
  series } });

test("hovering a token bar reads the CLI's `label`", async ({ page }) => {
  // The viewer read `x.etiqueta`; the CLI emits `label`. Every readout ended "· ·".
  const errors = await openViewer(page, { view: "tokens" });
  await send(page, tokensWith({}, [{ ts: "2026-08-10 12:00:00", tok: 120, label: "injected" }]));
  await page.locator("#view-tokens .tbar").first().dispatchEvent("pointermove");
  await expect(page.locator("#tok-readout")).toContainText("injected");
  expect(errors).toEqual([]);
});

test("a server's start time is shown, not 'since ?'", async ({ page }) => {
  // The viewer read `p.arranque`; the CLI emits `started_at`.
  const errors = await openViewer(page, { view: "status" });
  await send(page, { type: "status", data: {
    mcp: { running: 1, servers: [{ pid: 4242, namespace: "n", db: "d", version: "1",
                                    stale: false, started_at: Date.now() / 1000 - 3600 }] } } });
  await expect(page.locator("#view-status .srv .when")).not.toContainText("?");
  expect(errors).toEqual([]);
});

test("a budget of 0 says 'no limit' instead of showing 350", async ({ page }) => {
  // 0 means no limit in the hook; `hook_budget || 350` displayed it as the default.
  const errors = await openViewer(page, { view: "tokens" });
  await send(page, tokensWith({ hook_budget: 0 }));
  const row = page.locator("#view-tokens .budget-row");
  await expect(row).not.toContainText("350");
  await expect(row).toContainText(/no limit/i);
  expect(errors).toEqual([]);
});

test("the minus button never sends 0, which would turn the limit off", async ({ page }) => {
  const errors = await openViewer(page, { view: "tokens" });
  await send(page, tokensWith({ hook_budget: 50 }));
  await page.locator('#view-tokens button[data-budget="-50"]').click();
  const sent = await page.evaluate(() => window.__vscodeMessages.filter((m) => m.type === "set-budget"));
  expect(sent.length).toBe(1);
  expect(sent[0].value).toBeGreaterThan(0);
  expect(errors).toEqual([]);
});

test("one fact without fields does not take the Facts view down", async ({ page }) => {
  const errors = await openViewer(page, { view: "facts" });
  await send(page, { type: "facts", data: { facts: [
    { id: 1, current: true, context: "default" },
    { id: 2, current: true, context: "default",
      fields: { subject: "viewer", predicate: "reads", object: "json" } }] } });
  await expect(page.locator("#view-facts")).toContainText("viewer");
  expect(errors).toEqual([]);
});
