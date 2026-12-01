"use strict";

// The viewer's live refresh and its ambient activity footer, against real files.
//
// The controller watches the .db's directory and reloads when the agent writes.
// Every viewer command itself opens the database in WAL mode and touches -wal/-shm,
// so without a guard each reload would trigger the next one: extension.ts calls the
// mute window a "critical CPU-loop guard". Nothing tested it. These cases run real
// fs.watch on a temp directory, so they take a few seconds: the debounce is 700 ms
// and the mute window 1500 ms, and the waits below are sized from those.

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const h = require("./host-harness");

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const QUIET = 1600;     // just past the 1500 ms mute window
const DEBOUNCE = 1100;  // 700 ms debounce plus slack for slow CI file events

const cases = [];
const test = (name, fn) => cases.push({ name, fn });

function dbDir() {
  const dir = fs.mkdtempSync(path.join(h.HOME, "db-"));
  const db = path.join(dir, "memory.db");
  fs.writeFileSync(db, "");
  return { dir, db };
}
const graphFor = (db, onCall) => (args) => {
  if (args[0] === "graph") { onCall?.(); return JSON.stringify({ nodes: [], edges: [], db }); }
  if (args[0] === "log") return JSON.stringify({ entries: [] });
  return "{}";
};
const touch = (f) => fs.appendFileSync(f, "x");

// --- the watcher --------------------------------------------------------------------

test("the viewer's own reads do not trigger reloads (the CPU-loop guard)", async () => {
  // EVERY CLI call touches -wal, as the real one does: it opens the database. Only
  // touching on `graph` made this test pass with both guards deleted, because the
  // watcher starts after graph returns; it is the tokens/log calls that load()
  // fires AFTER watching starts that close the loop. Without the guard: a reload
  // every ~0.7 s, forever.
  const { db } = dbDir();
  const graph = graphFor(db);
  h.setRespond((args) => { touch(db + "-wal"); return graph(args); });
  const v = h.openView();
  try {
    await v.send({ type: "ready" });
    await sleep(3000);
    assert.equal(h.callsTo("graph").length, 1, "one load, no self-triggered reloads");
  } finally { v.dispose(); }
});

test("an external write reloads once, however many files the write touches", async () => {
  const { db } = dbDir();
  h.setRespond(graphFor(db));
  const v = h.openView();
  try {
    await v.send({ type: "ready" });
    await sleep(QUIET);
    for (const f of [db, db + "-wal", db + "-shm", db + "-wal"]) { touch(f); await sleep(40); }
    await sleep(DEBOUNCE);
    assert.equal(h.callsTo("graph").length, 2, "a burst of WAL events is one reload");
  } finally { v.dispose(); }
});

test("the log next to the .db refreshes the view; another database in the same folder does not",
  async () => {
    const { dir, db } = dbDir();
    h.setRespond(graphFor(db));
    const v = h.openView();
    try {
      await v.send({ type: "ready" });
      await sleep(QUIET);
      touch(path.join(dir, "other.db"));
      await sleep(DEBOUNCE);
      assert.equal(h.callsTo("graph").length, 1, "other.db is not ours");
      touch(path.join(dir, "memory.log"));
      await sleep(DEBOUNCE);
      assert.equal(h.callsTo("graph").length, 2, "memory.log is");
    } finally { v.dispose(); }
  });

test("switching to another database stops watching the old one", async () => {
  const a = dbDir(), b = dbDir();
  let current = a.db;
  h.setRespond((args) => graphFor(current)(args));
  const v = h.openView();
  try {
    await v.send({ type: "ready" });
    current = b.db;
    await v.send({ type: "refresh" });
    await sleep(QUIET);
    const before = h.callsTo("graph").length;
    touch(a.db);
    await sleep(DEBOUNCE);
    assert.equal(h.callsTo("graph").length, before, "the old database is no longer watched");
    touch(b.db);
    await sleep(DEBOUNCE);
    assert.equal(h.callsTo("graph").length, before + 1, "the new one is");
  } finally { v.dispose(); }
});

// --- the ambient activity footer ----------------------------------------------------

const entry = (raw) => ({ ts: "2026-12-01 12:00:00", action: "recall", message: raw, raw });
const withLog = (getEntries) => (args) => {
  if (args[0] === "log") return JSON.stringify({ entries: getEntries() });
  if (args[0] === "graph") return JSON.stringify({ nodes: [], edges: [] });
  return "{}";
};
const activity = () => h.posted.filter((m) => m.type === "activity");

test("opening the viewer does not replay recent history into the footer", async () => {
  let log = [entry("a"), entry("b")];
  h.setRespond(withLog(() => log));
  const v = h.openView();
  await v.send({ type: "ready" });
  await h.settle();
  assert.equal(activity().length, 0, "first load only sets the baseline");

  log = [...log, entry("c")];
  await v.send({ type: "refresh" });
  await h.settle();
  assert.deepEqual(activity().map((m) => m.entries.map((e) => e.raw)), [["c"]]);
});

test("two identical log lines in a row are not shown again on the next refresh",
  async () => {
    // The same recall twice in one second writes two byte-identical lines. The
    // baseline is the LAST line, so "where were we" must be its last occurrence.
    let log = [entry("a"), entry("same"), entry("same")];
    h.setRespond(withLog(() => log));
    const v = h.openView();
    await v.send({ type: "ready" });
    await h.settle();
    log = [...log, entry("new")];
    await v.send({ type: "refresh" });
    await h.settle();
    assert.deepEqual(activity().map((m) => m.entries.map((e) => e.raw)), [["new"]]);
  });

test("after the log rotates, at most the five newest entries are shown", async () => {
  let log = [entry("old")];
  h.setRespond(withLog(() => log));
  const v = h.openView();
  await v.send({ type: "ready" });
  await h.settle();
  log = Array.from({ length: 12 }, (_, i) => entry(`n${i}`));   // baseline gone
  await v.send({ type: "refresh" });
  await h.settle();
  assert.deepEqual(activity().map((m) => m.entries.map((e) => e.raw)),
    [["n7", "n8", "n9", "n10", "n11"]]);
});

test("a log that cannot be read leaves the footer quiet and raises no error", async () => {
  h.setRespond((args) => {
    if (args[0] === "log") throw new Error("log disabled");
    return JSON.stringify({ nodes: [], edges: [] });
  });
  const v = h.openView();
  await v.send({ type: "ready" });
  await v.send({ type: "refresh" });
  await h.settle();
  assert.equal(activity().length, 0);
  assert.equal(h.posted.filter((m) => m.type === "error").length, 0,
    "the footer is decoration: it must never surface as a viewer error");
});

// --- runner ---------------------------------------------------------------------
(async () => {
  let failed = 0;
  for (const c of cases) {
    h.reset();
    h.state.workspaceFolders = undefined;
    const t0 = Date.now();
    try {
      await c.fn();
      console.log(`  ok  ${c.name} (${Date.now() - t0} ms)`);
    } catch (e) {
      failed++;
      console.log(`  FAIL ${c.name}\n       ${String(e.message).split("\n").join("\n       ")}`);
    }
  }
  h.dispose();
  console.log(`watcher + activity: ${cases.length - failed}/${cases.length} passed`);
  if (failed) process.exitCode = 1;
})();
