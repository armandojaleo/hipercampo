"use strict";

// The extension host's message branches and its edits to Claude's own config.
//
// extension.test.js pins one contract (project-scoped commands carry the path).
// This file covers the rest of what src/extension.ts does on behalf of a click:
// which CLI argv each webview message turns into, what is asked before something
// irreversible, and how HIPERCAMPO_LINKED is found and rewritten in .mcp.json and
// ~/.claude.json — a file that belongs to Claude Code, not to us.
//
// Three cases here are regressions, each seen failing against the code before its
// fix (2026-12-01):
//   - a search starting with "-" reached argparse as an option ("-v" -> error,
//     "--nav" -> silently a different search mode);
//   - on Windows, Claude Code keys ~/.claude.json projects as "e:/work/proj" while
//     VS Code reports "e:\work\proj": local-scope servers were never found;
//   - a server name present both at user scope and at a project's local scope
//     showed up as two identical picks, and editing either rewrote the user-scope
//     one, which every project shares.

const assert = require("node:assert/strict");
const path = require("node:path");
const h = require("./host-harness");

const T = h.i18n.hostMessages("en");
const cases = [];
const test = (name, fn) => cases.push({ name, fn });

const GRAPH = JSON.stringify({ nodes: [
  { id: 1, namespace: "app" }, { id: 2, namespace: "infra" }, { id: 3, namespace: "app" },
], edges: [] });
const answering = (byCmd) => (args) => (args[0] in byCmd ? byCmd[args[0]](args) : "{}");

// --- curation: dormant / wake / purge / reclassify ----------------------------------

test("forget and wake put the memory to sleep or wake it, in its own context, then reload",
  async () => {
    const { send } = h.openView();
    await send({ type: "mutate", id: 7, namespace: "app", action: "forget" });
    assert.deepEqual(h.callsTo("dormant").at(-1), ["dormant", "--ids", "7", "--namespace", "app"]);
    await send({ type: "mutate", id: 7, namespace: "app", action: "wake" });
    assert.deepEqual(h.callsTo("dormant").at(-1),
      ["dormant", "--ids", "7", "--wake", "--namespace", "app"]);
    assert.equal(h.callsTo("graph").length, 2, "each change reloads the view");
  });

test("a memory with no namespace is not given an empty --namespace", async () => {
  const { send } = h.openView();
  await send({ type: "mutate", id: 7, action: "forget" });
  assert.deepEqual(h.callsTo("dormant").at(-1), ["dormant", "--ids", "7"]);
});

test("purge asks first, and a dismissed dialog purges nothing", async () => {
  const { send } = h.openView();
  h.ui.warning = async () => undefined;                 // user closed the modal
  await send({ type: "mutate", id: 7, namespace: "app", action: "purge" });
  assert.equal(h.shown.warning.length, 1, "the irreversible step must be confirmed");
  assert.equal(h.callsTo("purge").length, 0);
  assert.equal(h.callsTo("graph").length, 0, "nothing changed, nothing to reload");
});

test("a confirmed purge runs non-interactively in the memory's context", async () => {
  const { send } = h.openView();
  h.ui.warning = async (_m, items) => items[0];
  await send({ type: "mutate", id: 7, namespace: "app", action: "purge" });
  assert.deepEqual(h.callsTo("purge").at(-1),
    ["purge", "--ids", "7", "--yes", "--namespace", "app"]);
});

test("moving a memory offers the other contexts, not its own", async () => {
  const { send } = h.openView();
  h.setRespond(answering({ graph: () => GRAPH }));
  let offered;
  h.ui.quickPick = async (items) => { offered = items; return "infra"; };
  await send({ type: "reclassify", id: 1, namespace: "app" });
  assert.deepEqual(offered, ["infra", T.newContext]);
  assert.deepEqual(h.callsTo("reclassify").at(-1),
    ["reclassify", "--ids", "1", "--to", "infra", "--namespace", "app"]);
});

test("moving to a new context trims the typed name; cancelling moves nothing", async () => {
  const { send } = h.openView();
  h.setRespond(answering({ graph: () => GRAPH }));
  h.ui.quickPick = async () => T.newContext;
  h.ui.inputBox = async () => "  research  ";
  await send({ type: "reclassify", id: 1, namespace: "app" });
  assert.deepEqual(h.callsTo("reclassify").at(-1),
    ["reclassify", "--ids", "1", "--to", "research", "--namespace", "app"]);

  h.reset();
  h.ui.quickPick = async () => T.newContext;
  h.ui.inputBox = async () => "   ";                     // blank is not a context
  await send({ type: "reclassify", id: 1, namespace: "app" });
  h.ui.quickPick = async () => undefined;                 // dismissed
  await send({ type: "reclassify", id: 1, namespace: "app" });
  assert.equal(h.callsTo("reclassify").length, 0);
});

// --- search -----------------------------------------------------------------------

test("each search mode maps to its CLI call; an unknown mode falls back to recall",
  async () => {
    const { send } = h.openView();
    const expect = {
      recall: ["recall"], "recall-nav": ["recall", "--nav"],
      "recall-auto": ["recall", "--nav-auto"], muse: ["muse"], bogus: ["recall"],
    };
    for (const [mode, head] of Object.entries(expect)) {
      h.reset();
      await send({ type: "search", query: "frankfurt", mode });
      const argv = h.calls.at(-1);
      assert.deepEqual(argv.slice(0, head.length), head, `mode ${mode}`);
      assert.equal(argv.at(-1), "frankfurt", `mode ${mode}: the query is the last argument`);
    }
  });

test("a search that starts with a dash is searched for, not parsed as an option",
  async () => {
    // REGRESSION. Measured against the real CLI: `recall -v` -> "unrecognized
    // arguments: -v"; `recall --nav` -> "Missing text" (it became a nav search with
    // no query). `recall -- -v` searches for "-v".
    const { send } = h.openView();
    for (const mode of ["recall", "recall-nav", "recall-auto", "muse"]) {
      for (const q of ["-v", "--nav", "--all-namespaces"]) {
        h.reset();
        await send({ type: "search", query: q, mode });
        const argv = h.calls.at(-1);
        assert.equal(argv.at(-1), q, `${mode} ${q}: query last`);
        assert.equal(argv.at(-2), "--", `${mode} ${q}: "--" must end the options, got ${JSON.stringify(argv)}`);
      }
    }
  });

test("search results reach the webview; output that is not a list becomes no results",
  async () => {
    const { send } = h.openView();
    h.setRespond(answering({ recall: () => JSON.stringify([{ id: 4, text: "x" }]) }));
    await send({ type: "search", query: "x", mode: "recall" });
    assert.deepEqual(h.posted.at(-1).memories, [{ id: 4, text: "x" }]);
    h.setRespond(answering({ recall: () => JSON.stringify({ abstained: true }) }));
    await send({ type: "search", query: "x", mode: "recall" });
    assert.deepEqual(h.posted.at(-1).memories, []);
  });

// --- operations -------------------------------------------------------------------

test("a failing CLI call is reported once, not retried through other interpreters",
  async () => {
    // REGRESSION. The fallbacks (python -m, python3 -m, py -m) exist for a MISSING
    // executable. A command that ran and failed was re-run through each of them, and
    // the first that answered became the command for the rest of the session: a
    // purge that failed half-way could run again under another Python install.
    const { send } = h.openView();
    h.setRespond((args) => {
      if (args.includes("status")) throw new Error("database is locked");
      return "{}";
    });
    await send({ type: "status-request" });
    assert.equal(h.calls.filter((a) => a.includes("status")).length, 1,
      `ran ${JSON.stringify(h.calls)}`);
    const err = h.posted.find((m) => m.type === "error");
    assert.ok(err, "an error message must be posted");
    assert.match(err.message, /database is locked/);
  });

test("kill-server restarts only that pid and refreshes the server list", async () => {
  const { send } = h.openView();
  await send({ type: "kill-server", pid: 4242 });
  assert.deepEqual(h.callsTo("restart").at(-1), ["restart", "--pids", "4242"]);
  assert.equal(h.posted.at(-1).type, "status");
});

test("the token budget is set or reset, then the bill is refreshed", async () => {
  const { send } = h.openView();
  await send({ type: "set-budget", value: 400 });
  assert.deepEqual(h.callsTo("budget").at(-1), ["budget", "--set", "400"]);
  await send({ type: "set-budget", reset: true });
  assert.deepEqual(h.callsTo("budget").at(-1), ["budget", "--reset"]);
  assert.equal(h.posted.at(-1).type, "tokens");
});

test("weaving reports how many links it made and reloads the map", async () => {
  const { send } = h.openView();
  h.setRespond(answering({ reindex: () => JSON.stringify({ links_woven: 12 }) }));
  await send({ type: "reindex" });
  assert.deepEqual(h.callsTo("reindex").at(-1),
    ["reindex", "--neighbors", "4", "--all-namespaces"]);
  assert.equal(h.shown.info.at(-1), T.graphWoven(12));
  assert.equal(h.callsTo("graph").length, 1);
});

test("backup shows what the CLI said and refreshes the sizes", async () => {
  const { send } = h.openView();
  h.setRespond(answering({ backup: () => "Backup written to /tmp/x.db.bak\n" }));
  await send({ type: "backup" });
  assert.equal(h.shown.info.at(-1), "Backup written to /tmp/x.db.bak");
  assert.equal(h.posted.at(-1).type, "status");
});

test("opening the log with logging off explains instead of opening nothing", async () => {
  const { send } = h.openView();
  await send({ type: "open-log", path: "" });
  assert.equal(h.shown.info.at(-1), T.logDisabled);
});

test("the all-contexts switch is saved as a setting and reloads", async () => {
  const { send } = h.openView();
  await send({ type: "setAllNamespaces", value: 1 });
  assert.equal(h.settings.allNamespaces, true);
  assert.equal(h.callsTo("graph").length, 1);
});

// --- HIPERCAMPO_LINKED: editing Claude's own config ---------------------------------

const hcServer = (env) => ({ command: "python", args: ["-m", "hipercampo.server"], env });

test("Windows: a local-scope server keyed 'e:/work/proj' is found for 'E:\\work\\proj'",
  async () => {
    // REGRESSION. Claude Code writes project keys with forward slashes and whatever
    // drive-letter case it was given (a real ~/.claude.json held both 'd:/projects/x'
    // and 'D:/projects/x'); VS Code's fsPath uses backslashes.
    h.state.workspaceFolders = [{ uri: { fsPath: "E:\\work\\proj" } }];
    h.writeHomeJson(".claude.json", { projects: {
      "e:/work/proj": { mcpServers: { hc: hcServer({ HIPERCAMPO_NAMESPACE: "proj-real" }) } },
    } });
    assert.equal(h.ext.projectNamespace(), "proj-real",
      "the viewer must open on the namespace this project's server actually writes to");

    h.ui.inputBox = async () => "shared,infra";
    await h.registered.commands["hipercampo.editLinked"]();
    const env = h.readHomeJson(".claude.json").projects["e:/work/proj"].mcpServers.hc.env;
    assert.equal(env.HIPERCAMPO_LINKED, "shared,infra",
      "the edit must land in the server Claude reads, not in the viewer's own setting");
    assert.equal(h.settings.linked, undefined);
  });

test("a server name at both user scope and local scope: the picks differ, and editing the local one leaves the shared one alone",
  async () => {
    // REGRESSION. Both were offered as identical items and either pick rewrote the
    // user-scope entry, which every project on the machine reads.
    const ws = path.join(h.HOME, "proj");
    h.state.workspaceFolders = [{ uri: { fsPath: ws } }];
    h.writeHomeJson(".claude.json", {
      mcpServers: { hc: hcServer({ HIPERCAMPO_NAMESPACE: "shared", HIPERCAMPO_LINKED: "a" }) },
      projects: { [ws]: { mcpServers: {
        hc: hcServer({ HIPERCAMPO_NAMESPACE: "proj-x", HIPERCAMPO_LINKED: "b" }) } } },
    });
    let offered;
    h.ui.quickPick = async (items) => { offered = items; return [items[1]]; };
    h.ui.inputBox = async (o) => { assert.equal(o.value, "b", "prefilled with the local value"); return "c"; };
    await h.registered.commands["hipercampo.editLinked"]();

    assert.equal(offered.length, 2);
    const look = (i) => `${i.label}|${i.description}|${i.detail ?? ""}`;
    assert.notEqual(look(offered[0]), look(offered[1]), "two scopes must not look like the same server");
    const data = h.readHomeJson(".claude.json");
    assert.equal(data.mcpServers.hc.env.HIPERCAMPO_LINKED, "a", "user scope untouched");
    assert.equal(data.projects[ws].mcpServers.hc.env.HIPERCAMPO_LINKED, "c");
  });

test("rewriting ~/.claude.json keeps everything else, its indentation, and a byte-exact backup",
  async () => {
    h.state.workspaceFolders = undefined;
    const original = {
      numStartups: 812, theme: "dark", oauthAccount: { email: "x@example.com" },
      mcpServers: {
        other: { command: "node", args: ["s.js"] },
        hc: hcServer({ HIPERCAMPO_NAMESPACE: "shared", HIPERCAMPO_DB: "/m.db", HIPERCAMPO_LINKED: "a" }),
      },
    };
    const file = h.writeHomeJson(".claude.json", original, 4);
    const before = require("node:fs").readFileSync(file, "utf8");
    h.ui.inputBox = async () => "  infra  ";
    await h.registered.commands["hipercampo.editLinked"]();

    const fs = require("node:fs");
    assert.equal(fs.readFileSync(file + ".bak-hipercampo", "utf8"), before);
    const after = fs.readFileSync(file, "utf8");
    assert.match(after, /\n {4}"numStartups"/, "4-space file stays 4-space");
    const expected = structuredClone(original);
    expected.mcpServers.hc.env.HIPERCAMPO_LINKED = "infra";
    assert.deepEqual(JSON.parse(after), expected);

    h.ui.inputBox = async () => "";                      // empty: stop linking
    await h.registered.commands["hipercampo.editLinked"]();
    assert.equal("HIPERCAMPO_LINKED" in h.readHomeJson(".claude.json").mcpServers.hc.env, false);
  });

test("with no hipercampo server configured anywhere, the viewer's own setting is edited",
  async () => {
    h.state.workspaceFolders = undefined;
    h.writeHomeJson(".claude.json", { mcpServers: { other: { command: "node" } } });
    h.ui.inputBox = async () => " app ";
    await h.registered.commands["hipercampo.editLinked"]();
    assert.equal(h.settings.linked, "app");
    assert.deepEqual(h.readHomeJson(".claude.json"), { mcpServers: { other: { command: "node" } } });
  });

// --- runner: every case runs, every failure is printed --------------------------------
(async () => {
  let failed = 0;
  const only = process.env.HOST_SKIP;   // debugging aid: skip cases whose name matches
  for (const c of cases.filter((x) => !only || !x.name.includes(only))) {
    h.reset();
    h.state.workspaceFolders = undefined;
    try {
      await c.fn();
      await h.settle();
      console.log(`  ok  ${c.name}`);
    } catch (e) {
      failed++;
      console.log(`  FAIL ${c.name}\n       ${String(e.message).split("\n").join("\n       ")}`);
    }
  }
  h.dispose();
  console.log(`extension host: ${cases.length - failed}/${cases.length} passed`);
  if (!cases.length) { console.log("no cases ran"); process.exitCode = 1; }
  if (failed) process.exitCode = 1;
})();
