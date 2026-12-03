# hipercampo — memory viewer for VS Code

Watch an agent's memory think: what it stored, why it was surprised enough to keep it,
what it consolidated in sleep, and what it let go. See and explore hipercampo memory
without leaving the editor. The viewer is local-first: it opens no network connection
and never accesses SQLite directly. It calls the `hipercampo` CLI, which already
enforces contexts, migrations and isolation.

The extension follows the language configured in VS Code. English is the fallback and
Spanish is fully localized. [Leer en español](README.es.md).

![In the side bar: the list of this project's memories, structured facts with their history, and the health of the database and MCP servers](https://raw.githubusercontent.com/armandojaleo/hipercampo/main/editor/media/screenshots/sidebar-dark-en.png)

![The map: memories colored by cognitive state, with one memory open and its actions](https://raw.githubusercontent.com/armandojaleo/hipercampo/main/editor/media/screenshots/map-dark-en.png)

![On a light theme: the list, ideas the memory proposed by itself, and the token bill](https://raw.githubusercontent.com/armandojaleo/hipercampo/main/editor/media/screenshots/sidebar-light-en.png)

*Real renders of the viewer with invented sample data; see `tools/screenshots.js`.*

It follows your VS Code theme — light, dark or high contrast — and switches with it live.
It is built for the side bar first: at about 300px every view stays reachable (the tabs
that do not fit go under **More**) and every control is labelled.

## Open the viewer

- Select **Hipercampo** in the status bar to open a wide editor panel.
- Select the hipercampo graph icon in the Activity Bar to use the complete sidebar view.
- Or run **hipercampo: view memories** from the Command Palette.

The viewer watches the `.db` and `.log` files, so visible data refreshes automatically
while agents remember, retrieve and make decisions.

## What it shows

The nine views expose the memory instead of reducing it to a flat note list:

- **List** — memory text, kind, importance, reliability, strength, uses and last access.
  Actions can discover connections, move context, forget, wake or permanently delete.
- **Map** — the associative graph, including navigation links, dream bridges and atoms
  connected to their source. Nodes can be dragged, zoomed and inspected.
- **Timeline** — recent access and strength, including memories close to dormancy.
- **Axes** — importance × reliability, with strength encoded by size.
- **Ideas** — explicit hypotheses produced by bridges between distant memories.
- **Facts** — structured subject/predicate/object/time/source records and their history.
- **Tokens** — estimated context cost, savings, budgets and injection history.
- **Log** — live, structured decisions from recall, remember, sleep, forget and hooks.
- **Status** — CLI, database, schema, memory, MCP processes and audit-log health.

## Search and curation

- **Text** filters the loaded memories instantly and never abstains.
- **Recall**, **Recall · auto** and **Recall · graph** query memory like an agent; a line
  under the search box says what the chosen mode does. Result cards explain score
  components, navigation mode and visited-node cost.
- **Muse** surfaces indirect and dormant connections for exploration.
- Context chips: click one to see only that context, click it again (or **All**) to see
  every context. They filter every view. Memories can be moved to an existing or new context.
- Rare actions (weave the neighbor graph, change database, report a problem) live in the
  **⋯** menu at the top right, next to pause and refresh.

Forgetting is reversible: it only makes a memory dormant. Permanent deletion is physical,
irreversible and always requires modal confirmation before the CLI performs the purge.

## Requirements

Install hipercampo first:

```bash
pip install --pre hipercampo
```

If `hipercampo` is not on the PATH inherited by VS Code, the extension automatically tries
`python -m hipercampo.cli`, `python3 -m hipercampo.cli` and `py -m hipercampo.cli`. You can
also set an explicit command.

## Settings

| Setting | Default | Purpose |
|---|---|---|
| `hipercampo.command` | `hipercampo` | Executable, full path or `python -m hipercampo.cli`. |
| `hipercampo.dbPath` | empty | Memory `.db` file (`HIPERCAMPO_DB`); empty uses the CLI default. |
| `hipercampo.namespace` | empty | Context (`HIPERCAMPO_NAMESPACE`). |
| `hipercampo.allNamespaces` | `true` | Show the whole file instead of one context. |

## Development

```bash
cd editor
npm install
npm test
npx playwright install chromium
npm run test:e2e
```

Open `editor/` in VS Code and press **F5** to launch an Extension Development Host.
Marketplace release instructions are in [PUBLISHING.md](PUBLISHING.md).

`npm test` compiles and checks the manifest/localisation contract. `npm run test:e2e`
executes the standalone webview in Chromium, including rendering, filters, the map,
extension messages and stored-markup escaping. CI runs both with `npm run test:all`.

## Data boundary

All reads and mutations go through public CLI commands such as `graph`, `status`, `tokens`,
`log`, `facts`, `recall`, `muse`, `reclassify`, `dormant` and `purge`. Audit output stays on
stderr, leaving stdout as machine-readable JSON. The webview has a restrictive CSP and no
remote dependencies.
