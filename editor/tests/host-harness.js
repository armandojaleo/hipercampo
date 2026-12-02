"use strict";

// Harness for testing the extension HOST (src/extension.ts) without VS Code.
//
// - `vscode` is replaced by a mock holding only the surface extension.ts touches;
//   each window.* prompt can be scripted per test through `ui`.
// - `child_process.execFile` never spawns: every CLI call is recorded in `calls`
//   and answered by `respond(args)`, keyed on the command rather than on call
//   ORDER, because load() also fires background calls (tokens, log) whose timing
//   would make a FIFO queue of canned answers flaky.
// - HOME/USERPROFILE point at a temp dir, so `~/.claude.json` is a fixture and the
//   developer's real one is never read or written.

const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const Module = require("node:module");
const cp = require("node:child_process");

const HOME = fs.mkdtempSync(path.join(os.tmpdir(), "hc-host-"));
process.env.HOME = HOME;
process.env.USERPROFILE = HOME;

const calls = [];
const shown = { info: [], error: [], warning: [] };
const posted = [];
let respond = () => "{}";

const envs = [];     // the env each call ran with, index-aligned with `calls`
const cwds = [];     // the cwd each call ran in, index-aligned with `calls`
const opened = { external: [], docs: [] };
cp.execFile = function execFile(exe, args, opts, cb) {
  calls.push(args);
  envs.push(opts && opts.env);
  cwds.push(opts && opts.cwd);
  let out;
  try { out = respond(args); } catch (e) { process.nextTick(() => cb(e, "", e.message)); return; }
  process.nextTick(() => cb(null, out ?? "{}", ""));
};

const settings = {};
const ui = {
  quickPick: async () => undefined,
  inputBox: async () => undefined,
  warning: async () => undefined,
  openDialog: async () => undefined,
};

// Every editor panel created, with the handlers VS Code would call on it.
const panels = [];
function makePanel() {
  const p = { reveals: 0, handlers: {}, posted: [] };
  p.webview = {
    options: {}, html: "", asWebviewUri: (u) => u, cspSource: "",
    onDidReceiveMessage(fn) { p.handlers.message = fn; return { dispose() {} }; },
    postMessage: async (m) => { p.posted.push(m); return true; },
  };
  p.onDidDispose = (fn) => { p.handlers.dispose = fn; };
  p.onDidChangeViewState = (fn) => { p.handlers.viewState = fn; };
  p.reveal = () => { p.reveals++; };
  panels.push(p);
  return p;
}

const state = { workspaceFolders: undefined };
const registered = { providers: {}, commands: {} };

const vscodeMock = {
  workspace: {
    getConfiguration: () => ({
      get: (k) => settings[k],
      update: async (k, v) => { settings[k] = v; },
    }),
    get workspaceFolders() { return state.workspaceFolders; },
    openTextDocument: async (uri) => { opened.docs.push(uri.fsPath); return { uri }; },
  },
  window: {
    registerWebviewViewProvider: (id, p) => { registered.providers[id] = p; return { dispose() {} }; },
    createStatusBarItem: () => ({ show() {}, hide() {}, dispose() {} }),
    createWebviewPanel: () => makePanel(),
    showErrorMessage: async (m) => { shown.error.push(m); },
    showInformationMessage: async (m) => { shown.info.push(m); },
    showWarningMessage: async (m, _o, ...items) => { shown.warning.push(m); return ui.warning(m, items); },
    showInputBox: async (o) => ui.inputBox(o),
    showOpenDialog: async (o) => ui.openDialog(o),
    showQuickPick: async (items, o) => ui.quickPick(items, o),
    showTextDocument: async () => undefined,
  },
  commands: { registerCommand: (id, fn) => { registered.commands[id] = fn; return { dispose() {} }; } },
  env: { language: "en", openExternal: async (u) => { opened.external.push(u.toString()); return true; } },
  Uri: { file: (p) => ({ fsPath: p }), parse: (s) => ({ toString: () => s }) },
  ViewColumn: { Beside: 2 },
  StatusBarAlignment: { Left: 1 },
  ConfigurationTarget: { Global: 1 },
  Disposable: class Disposable { constructor(fn) { this._fn = fn; } dispose() { this._fn?.(); } },
};

const originalLoad = Module._load;
Module._load = function (request, parent, isMain) {
  if (request === "vscode") return vscodeMock;
  return originalLoad.call(this, request, parent, isMain);
};
let ext, i18n;
try {
  ext = require("../out/extension.js");
  i18n = require("../out/i18n.js");
} finally {
  Module._load = originalLoad;
}

const context = { subscriptions: [], extensionPath: path.join(__dirname, ".."),
                  extensionUri: { fsPath: path.join(__dirname, "..") } };
ext.activate(context);

/** Resolve a sidebar view and return a `send` that awaits the message's handling. */
function openView() {
  let handler;
  const webview = {
    options: undefined, html: undefined, asWebviewUri: (u) => u, cspSource: "",
    onDidReceiveMessage(fn) { handler = fn; return { dispose() {} }; },
    postMessage: async (m) => { posted.push(m); return true; },
  };
  let onDispose = () => {};
  const view = { webview, onDidChangeVisibility() {}, onDidDispose(fn) { onDispose = fn; },
                 visible: true };
  registered.providers["hipercampo.home"].resolveWebviewView(view, {}, undefined);
  // dispose() closes the controller's .db watcher, which would otherwise keep the
  // test process alive.
  return { send: (m) => handler(m), dispose: () => onDispose() };
}

/** Clear recorded calls and messages between cases. */
function reset() {
  calls.length = 0; envs.length = 0; cwds.length = 0; posted.length = 0;
  opened.external.length = 0; opened.docs.length = 0;
  ui.openDialog = async () => undefined;
  shown.info.length = 0; shown.error.length = 0; shown.warning.length = 0;
  ui.quickPick = async () => undefined;
  ui.inputBox = async () => undefined;
  ui.warning = async () => undefined;
  respond = () => "{}";
  for (const k of Object.keys(settings)) delete settings[k];
}

const harness = {
  HOME, calls, envs, cwds, opened, panels, shown, posted, settings, ui, state, registered, ext, i18n,
  openView, reset,
  setRespond(fn) { respond = fn; },
  /** Every recorded CLI call whose first argument is `cmd`. */
  callsTo(cmd) { return calls.filter((a) => a[0] === cmd); },
  /** Let background promises (refreshValue, postActivity) settle. */
  settle: () => new Promise((r) => setTimeout(r, 20)),
  writeHomeJson(name, data, indent = 2) {
    const f = path.join(HOME, name);
    fs.writeFileSync(f, JSON.stringify(data, null, indent) + "\n", "utf8");
    return f;
  },
  readHomeJson(name) { return JSON.parse(fs.readFileSync(path.join(HOME, name), "utf8")); },
  dispose() {
    context.subscriptions.forEach((d) => d.dispose?.());
    fs.rmSync(HOME, { recursive: true, force: true });
  },
};

module.exports = harness;
