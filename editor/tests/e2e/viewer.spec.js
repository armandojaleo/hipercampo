"use strict";

const { test, expect, openViewer, send, SAMPLE } = require("./fixture");

test("renders, filters, sorts, and localizes the real webview", async ({ page }) => {
  const errors = await openViewer(page);

  // Atom targets remain searchable but are hidden in the browsing list.
  await expect(page.locator("#view-list .card")).toHaveCount(16);
  await expect(page.locator("#count")).toHaveText("16 of 18");

  await page.locator("#q").fill("Frankfurt");
  await expect(page.locator("#view-list .card")).toHaveCount(1);
  await expect(page.locator("#view-list .text")).toContainText("Frankfurt");

  await page.locator("#q").fill("");
  await page.locator("#kind").selectOption("semantic");
  await expect(page.locator("#view-list .card")).toHaveCount(6);

  await page.locator("#kind").selectOption("atom");
  await expect(page.locator("#view-list .card")).toHaveCount(2);
  await expect(page.locator("#count")).toHaveText("2 of 18");

  await openViewer(page, { language: "es" });
  await expect(page.locator('[data-view="graph"]')).toHaveText("Mapa");
  await expect(page.locator("#q")).toHaveAttribute("placeholder", "Filtrar por texto…");
  expect(errors).toEqual([]);
});

test("renders the map and preserves the VS Code message contract", async ({ page }) => {
  const errors = await openViewer(page, { view: "graph" });

  await expect(page.locator("#view-graph")).toHaveClass(/active/);
  await expect(page.locator("#graph-legend .k")).not.toHaveCount(0);

  await page.locator('[data-view="status"]').click();
  await page.locator("#refresh").click();
  await page.locator("#pause").click();
  const messages = await page.evaluate(() => window.__vscodeMessages);
  expect(messages).toContainEqual({ type: "ready" });
  expect(messages).toContainEqual({ type: "status-request" });
  expect(messages).toContainEqual({ type: "refresh" });
  expect(messages).toContainEqual({ type: "setPaused", value: true });
  expect(errors).toEqual([]);
});

test("escapes memory content instead of executing stored markup", async ({ page }) => {
  const malicious = '<img id="owned" src=x onerror="window.__xss = true">';
  const data = { nodes: [{ ...SAMPLE.nodes[0], text: malicious }], edges: [] };
  const errors = await openViewer(page, { data });

  await expect(page.locator("#view-list .text")).toHaveText(malicious);
  await expect(page.locator("#owned")).toHaveCount(0);
  expect(await page.evaluate(() => window.__xss || false)).toBe(false);
  expect(errors).toEqual([]);
});

test("opens on this project's context, and refreshes keep the user's choice", async ({ page }) => {
  const mk = (id, namespace) => ({ ...SAMPLE.nodes[0], id, namespace, text: `${namespace} #${id}` });
  const data = { home: "proj-here",
    nodes: [mk(1, "proj-here"), mk(2, "proj-here"), mk(3, "proj-other"), mk(4, "proj-other"), mk(5, "proj-other")],
    edges: [] };
  const errors = await openViewer(page, { data });
  await expect(page.locator("#view-list .card")).toHaveCount(2);
  await expect(page.locator("#all")).not.toBeChecked();

  // The user widens the view; a refresh must not snap it back.
  await page.locator("#all").check();
  await expect(page.locator("#view-list .card")).toHaveCount(5);
  await send(page, { type: "data", memories: data.nodes, edges: [], scope: "", home: "proj-here" });
  await expect(page.locator("#view-list .card")).toHaveCount(5);
  expect(errors).toEqual([]);
});

test("facts and ideas follow the same context filter as the list", async ({ page }) => {
  // 0.9.22 made the list open on this project; the Facts and Ideas tabs still
  // showed every context's (spotted by the user on a real memory).
  const mk = (id, namespace) => ({ ...SAMPLE.nodes[0], id, namespace, text: `${namespace} #${id}` });
  const data = { home: "proj-here",
    nodes: [mk(1, "proj-here"), mk(2, "proj-here"), mk(3, "proj-other")], edges: [] };
  const errors = await openViewer(page, { data });
  const fact = (id, context) => ({ id, context, current: true,
    fields: { subject: `${context}-s`, predicate: "p", object: "o" } });
  const idea = (id, context) => ({ a: `${context} a`, b: `${context} b`, via: "v",
    a_id: id, b_id: id + 1, similarity: 0.6, context });

  await page.locator('[data-view="facts"]').click();
  await send(page, { type: "facts", data: { facts: [fact(1, "proj-here"), fact(2, "proj-other"),
    fact(3, "proj-other")] } });
  await expect(page.locator("#view-facts .fact")).toHaveCount(1);
  await expect(page.locator("#view-facts .fact")).toContainText("proj-here-s");

  await page.locator('[data-view="ideas"]').click();
  await send(page, { type: "ideas", data: { bridges: [idea(10, "proj-other"), idea(20, "proj-here")] } });
  await expect(page.locator("#view-ideas .idea")).toHaveCount(1);
  await expect(page.locator("#view-ideas .idea")).toContainText("proj-here a");

  // Widening the filter re-renders the open tab at once, without a new request.
  await page.locator("#all").check();
  await expect(page.locator("#view-ideas .idea")).toHaveCount(2);
  // Opening a tab asks for fresh data (as it always did); it arrives unfiltered.
  await page.locator('[data-view="facts"]').click();
  await send(page, { type: "facts", data: { facts: [fact(1, "proj-here"), fact(2, "proj-other"),
    fact(3, "proj-other")] } });
  await expect(page.locator("#view-facts .fact")).toHaveCount(3);
  expect(errors).toEqual([]);
});

test("a project with no memories of its own still opens on everything", async ({ page }) => {
  const data = { ...SAMPLE, home: "proj-empty" };
  await openViewer(page, { data });
  await expect(page.locator("#view-list .card")).toHaveCount(16);
});
