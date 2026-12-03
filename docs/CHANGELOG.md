# Changelog

All notable changes to this project are documented here. Format loosely based on
[Keep a Changelog](https://keepachangelog.com/); versions follow [SemVer](https://semver.org/).

## [Unreleased]

## [0.1.0b20] — 2026-12-03

**In short:** memory that learns from its own track record, not only from what it
was told. **Reflexes**: a lesson warns *before* the action that taught it
(`hc_reflex` + a PreToolUse hook), accepted only if its trigger is seen matching
the failure and stays quiet on ordinary work. **A hypothesis log**: `hc_predict`
before an experiment, `hc_outcome` after, calibration against the stated
confidence, and a warning when an idea already failed; predictions travel with
export/import and have a viewer tab. **Recall flags the older of two answers to
the same question**, **consolidation only folds restatements** (grouping by shape
had halved current-fact accuracy), and two write-veto bugs that dropped new facts
are fixed. On `scripts/aging.py`'s simulated year, an agent that only ever calls
`remember` answers current facts right 0.61 of the time (0.40 before), BM25 0.26.

**Upgrading:**
1. `pip install -U --pre hipercampo`, then restart the MCP servers (the viewer's
   ↻ button, or `hipercampo restart`): a running server keeps serving old code.
2. The schema moves to v10 on first open (tables `predictions`, `reflexes`,
   `reflex_fires`). A copy is made first, next to the database, as `<db>.bak-vN`.
3. For reflexes, run `hipercampo hook-install --global` once: it adds the
   PreToolUse hook and leaves everything else in settings.json alone.
4. Viewer **v0.9.26** updates itself from the Marketplace; the `.vsix` is also
   attached to its GitHub release (`viewer-v0.9.26`).

### Changed — viewer (extension v0.9.26): a Predictions tab, and screenshots that show what it is
- **A Predictions tab.** Each prediction with its verdict, its reasons and what
  happened, and per context the calibration: hit rate against stated confidence,
  one bar per confidence band, the Brier score, how many are open and since when.
  Fed by `hipercampo predictions --json`, with a contract test on the keys it reads.
- **New README screenshots, in English and in Spanish.** The previous ones led with a
  sample memory reading "The payment API key starts with demo_9f" — a stored secret as
  the showcase of a memory that redacts secrets — and were a 1200px page with half the
  width empty, showing only List and Map. Now: three side-bar panels on dark (List,
  Facts with a closed fact, Status), the Map in a wide panel with a memory open, and
  three side-bar panels on light (List, Ideas, Tokens). The Spanish README had no
  images; it has its own now.
- They are real renders of the viewer fed invented data (`tools/showcase.js`), and the
  README says so under them. `npm run screenshots` regenerates all six.
- The screenshots are no longer packed into the `.vsix` (about 2 MB): the READMEs link
  them by URL. The sample memory in the test data no longer reads like a key.
- Fixed, found in those screenshots: on a card with one badge too many, the action
  icons dropped to a row of their own and left a gap; they now keep the top-right
  corner and the badges wrap. The Spanish Ideas intro still carried a "(💡)" left over
  from the emoji icons.

### Fixed
- **A small change to a long fact was dropped, and the stale fact reinforced.** The
  write veto called a text redundant on similarity alone. In a ~35-word sentence,
  changing the port from 8080 to 8081 scored novelty 0.051 against a 0.06 threshold:
  `stored: false`, and the OLD 8080 memory got the reinforcement. Removing a "no"
  scored 0.03, so a reversed decision strengthened the one it reversed. Now a text is
  redundant only if it also has the same words; a differing token is information.
  Near-duplicates that slip through are cheap (sleep merges them); a lost write is
  not. Found by an external review (ChatGPT) and confirmed by measurement; the two
  regression tests were seen failing first. Recall, abstention and ablation metrics
  are identical before and after.
- **The surprise veto dropped new facts that happened to follow a familiar template.**
  "Predictable" is a percentile of recent surprise, so it rejected a fixed share of
  writes whatever they said: 41 of 80 distinct facts written at importance 0.7, and
  first-time facts such as "iris se despliega con nomad" (novelty 0.21) on a
  simulated 12-month project. Known words in a known template are not a known fact.
  Every write is an explicit decision (the model's tool call or a person at the CLI),
  so the surprise filter now applies only below importance 0.5
  (`PREDICTABLE_VETO_BELOW`), where it keeps filtering routine: 54 of 100 routine
  items rejected, 0 of 40 important ones (17 before).
- **`scripts/ablations.py` checked a rejection count that could not fail.** It
  matched `reason == "predecible"` while the engine says `"predictable"`, so it read
  0 on every run. It now counts the real reason, fails if the filter rejects
  nothing, and fails if it drops any fact marked important (seen failing on the
  old engine).
- **A wrong answer kept winning, because recall reinforced it.** Recall strengthens
  what it returns, forgetting decays what nobody asks for, and strength could move
  a score by 39% while the one word telling "orion" from "jade" is worth ~8%. On a
  simulated 12-month project, "the owner of jade is raul" answered the owner
  question for 39 of 96 services. Strength no longer weighs in ranking
  (`STRENGTH_RANK_WEIGHT`, 0.3 → 0): usage decides what is kept, content decides
  what answers. Lexical fact questions 0.458 → 1.0 and incidents 0.65 → 1.0 on
  `scripts/aging.py` with forgetting on. No other benchmark moves.
- **`scripts/stress.py` leaked between its phases.** The keyword questions
  reinforced the right answers before the synonym phase asked: synonyms read
  MRR 0.225 that way and 0.170 when asked first. Each phase now starts from a
  fresh memory, so the global score is 0.723, not the 0.742 quoted before.

### Added
- **Reflexes: a lesson that speaks up before the action that taught it.** A lesson
  in memory waits to be asked, and recall cannot find it from a command: lesson
  #1599 ("heredocs corrupt backslashes here") was walked into four times in one
  session the day after it was written, and twice more while building this.
  `hc_reflex(lesson_id, trigger, example, where)` (on demand, via `hc_tools`)
  attaches a regular expression over the action; a PreToolUse hook
  (`hipercampo/reflexhook.py`) checks each Bash/PowerShell command, or the text a
  Write/Edit puts down, and tells the model the lesson. It never grants or denies
  a permission; it speaks once per reflex per session (again after 30 minutes);
  it records a hash of the action, never the action. `hipercampo reflexes` lists
  them with how often each spoke and retires one; unlearning a lesson retires
  its reflexes.
  - **A trigger is accepted like a test**, because the replay that motivated this
    (104 real sessions, 11,767 actions) showed loose ones are noise: written blind
    from lessons' text they fired 317 times after their lessons existed, ~6 of
    them pertinent. It must match `example`, the action that failed; and replayed
    over the latest saved sessions of the machine it may fire on at most 3% of
    ordinary actions (the useful heredoc trigger: 2.3% of Bash actions; `git push`
    for a Forgejo-only lesson: 4.0%). Thin margins both ways; real use decides.
    `where` (a fragment of the project path) is what a one-repository lesson needs.
  - **Cost.** Nothing on every request: as parameters of the always-advertised
    `hc_learn` it measured +94 tokens per request (1074 -> 1168), so it is a tool
    loaded on demand, and `hc_learn` mentions it only in its answer when a lesson
    is learned (the 7 announced tools: 1082 tokens before and after, by
    `scripts/tokens.py`). Per action, the hook is isolated Python that never
    imports the package (numpy alone is ~400 ms): median 91 ms when it stays
    quiet and 112 ms when it speaks, on a copy of the real memory, this Windows
    machine.
  - On a copy of the real memory, the two reflexes the replay proved were
    accepted: the heredoc one would have spoken on 62 of the last 3000 commands
    (2.1%), the `run_tests` one on 7 of 1287 writes (0.5%). The validation also
    refused the first spelling of the second (`^` without multiline: it could
    never match inside a file), which is the check doing its job.
  - `hipercampo hook-install` adds the PreToolUse hook; an install from before
    this reports itself incomplete, so `enable` offers the upgrade.
  - Not exported by `hipercampo export` yet.
- **Schema v10** adds `reflexes` and `reflex_fires`. Its first version used
  `executescript`, which commits on its own and dropped the savepoint each
  migration step runs in: a fresh database was fine and a copy of the real v9
  one refused to open ("no such savepoint"), with the pre-migration copy intact.
  Caught on that copy before any real memory was touched; a test migrating a v9
  database with data now guards it.
- **A hypothesis log: predict before measuring, and be told when an idea was
  already tried.** `hc_predict(claim, because, confidence)` records what you
  expect and answers with `been_here`: earlier predictions of this project that
  look like it, with what happened to them (a warning when one failed).
  `hc_outcome(id, right|wrong|partly, what_happened)` closes it and returns the
  calibration: hit rate against stated confidence, Brier score, by confidence
  band, and how many are still open. Each prediction is also a memory, so recall
  and the hook find it, and its outcome supersedes it. Why: in one day three
  predictions about this engine were wrong, and a conclusion from September was
  re-derived from scratch because nothing said "you have been here". The two
  tools are on demand (`hc_tools`), so they add nothing to every request; the MCP
  instructions mention them in one line. The "same idea" threshold (0.60) was
  measured on pairs of real hypotheses: related 0.62-0.76, unrelated 0.51-0.54.
- **Predictions travel with `hipercampo export` / `import`.** Without them, a
  second machine got the prediction's memory ("prediction #3 (open, 70%) ...")
  with no row behind it, and calibration restarted from zero on each machine.
  A new `prediction` record, addressed by a hash of the claim and the moment it
  was made. Merge rule: a measured prediction never goes back to open, however
  old the log being imported; two different measurements keep the later one and
  report the overwrite. Its memory is re-linked through the memory's uid, never
  by id. The local id is kept when free; when taken, the report lists it under
  `renumbered`, and `hc_outcome` now echoes the claim it resolved, so a number
  pointing at the wrong prediction shows instead of being scored quietly.
- **`hipercampo predictions [--json] [--all-namespaces]`** and a **Predictions**
  tab in the viewer: each prediction with its verdict, reasons and outcome, and
  per context the calibration — hit rate against stated confidence, a bar per
  confidence band, the Brier score, how many are open and since when.
- **Schema v9** adds the `predictions` table. A copy is made first, next to the
  database, as `<db>.bak-v8` (checked on a copy of a real 1,594-memory database).
- **Recall notices two answers to the same question.** An agent that only calls
  `remember` piles up "orion listens on 8080" and, months later, "... 8081". The
  question tells which word is the subject: both memories contain what it asks
  about and differ only where it does not look. The older one is demoted and
  comes back with `possibly_outdated_by` and a note pointing to `hc_update`; it
  is flagged, not hidden. On `scripts/aging.py`, for an agent that never calls
  update, month 12: current facts 0.40 → 0.61, stale answers 0.35 → 0.13, and 0
  wrong flags over 3 seeds (the bench now counts right and wrong flags). Known
  blind spot, stated in the code: a question naming no subject, over two
  subjects with the same value, flags one of them.

### Changed
- **Consolidation only folds the same thing said again.** It grouped by shape:
  "lumen listens on port 9128" with "atlas listens on port 8477", and the group
  then answered the question about orion's port. On `scripts/aging.py` (12
  simulated months, 3 seeds) it halved current-fact accuracy (0.74 → 0.37), put old
  and new values of one fact in one text 18% of the time, halved incident recall
  and multiplied context tokens by five. In the real memory it would have made 94
  groups, among them "commit eba84ae)" with "commit c546810)". Now two episodes
  group only when every word that differs is common, or when one is contained in
  the other (a fragment, or the same sentence with more detail). A name, a number
  or a rare word that differs keeps them apart, and so does a different fact about
  the same subject, which dilutes both in one vector (measured). An atom is never
  folded back into its own source either: that undid atomization, and it was most
  of what consolidation did on the real memory. After: 0.724 against 0.74 without
  consolidating, no mixed values, incidents 1.0, same tokens; the real memory
  makes 2 groups, both fragments of a fact stored whole.
- **The consolidation ablation rewarded the defect.** It seeded facts and their
  distractors only, so every group it made mixed the two (20 → 11 nodes), and MRR
  "rose" because a group containing the fact counted as a hit. It now seeds
  restatements as well and fails on any group that holds two subjects (the old
  engine makes 8).

### Added
- **`scripts/aging.py`: the four questions on one stream.** A project played out
  over simulated months (facts that change, routine chatter, rare incidents) and
  fed to worlds that differ only in their memory: BM25, hipercampo with its
  cognition off, as shipped with a careless or a diligent agent, and ablations
  that switch consolidation, forgetting and recall reinforcement one at a time.
  The three fixes above were found by it.

## [0.1.0b19] — 2026-12-02

**In short:** a security and correctness release. A random-jump review with
adversarial subagents found real defects a green suite did not see: 32 fix
commits; every code fix has a regression test that was seen failing first. The ones that matter most:
a stored memory could break out of the injected block and pose as instructions,
a project could write into contexts it only links to, "do not record" was honoured
by `remember` alone, and the bookmark's `git status` ran a repository's
`core.fsmonitor`. Plus viewer **v0.9.25**: usable in the side bar and on light themes.

**Upgrading:**
1. `pip install -U --pre hipercampo`, then restart the MCP servers (the viewer's
   ↻ button, or `hipercampo restart`): a running server keeps serving old code.
2. The schema moves to v8 on first open (an index is rebuilt). A copy is made
   first, next to the database, as `<db>.bak-v7`.
3. The viewer updates itself from the Marketplace; the `.vsix` is also attached
   to its GitHub release (`viewer-v0.9.25`).

### Changed — viewer (extension v0.9.25): usable in the side bar, and on light themes
Measured with Playwright at 300px, the side bar's usual width, before touching anything:
- **Seven of the nine tabs could not be seen.** Only List and Map fit; the rest sat
  behind a horizontal scroll with no cue. The test "at 300px the panel does not scroll
  sideways" was green throughout: it checked the page, not whether a view was
  reachable. Tabs that do not fit now go under **More ▾**, and the active one is always
  visible.
- **Controls of 13–21px, actions as bare emoji.** 💡📁💤🗑️ and 🕸🐛 had no label (🕸
  rendered as a pentagon on Windows) and ignored the theme. They are now 16px line
  icons in 26px targets that follow the theme's colors and have accessible names; rare
  actions (weave, change database, report a problem) moved to a ⋯ menu, with words.
- **Abbreviations nobody could read.** "imp · fiab", and one shared tooltip for four
  different state emoji. Metrics now show the full word with its meaning on hover;
  states are named badges. The search modes say what they do under the box.
- Controls only appear where they do something: no search on Status, no sort on the
  Map. The map legend folds (it covered a third of the nodes) and the map has a visible
  "fit" button; the node detail can be closed and gained "Move".
- **Light theme.** Context names used `hsl(h 60% 55%)`, readable on dark and between
  1.7:1 and 2.5:1 on white for six of eight sample names. Colors computed by the panel
  (contexts, map states, edges, log actions) now follow the theme kind and switch live;
  the log uses the theme's own chart colors. Checked on Light Modern, Dark Modern and
  Dark High Contrast palettes in the preview.
- Fixed along the way: the scope label always read "all contexts", even when the panel
  had opened filtered to this project; the empty state printed its hint twice; the
  token chart's hover showed `&lt;` for `<`; a context chip's tooltip said "show/hide"
  but the click isolates.
- Eight new Playwright tests (`tests/e2e/usability.spec.js`): every view reachable and
  every control ≥ 22px at 300px, named icon buttons, a truthful scope label, the hint
  once, view-specific controls, and context-name contrast ≥ 3:1 on light and dark.
  Each was seen failing against the previous viewer (the dark-theme contrast test
  excepted: it passed before too, and guards the fix from regressing dark).
- **Two keys the CLI never sent.** The status panel read `p.arranque` (the CLI emits `started_at`), so every server said "since ?"; the token chart read `x.etiqueta` (the CLI emits `label`), so every readout was blank. The contract test did not cover either list; it now does, against a real server process, and both e2e checks render them.
- **A budget of 0 is "no limit", and now says so.** It was displayed as 350, and the "−" button could send 0 and switch the limit off. It stops at 50.
- One fact without `fields` no longer leaves the Facts view stuck on "Reading facts…".
- Host side, same release: the CLI cannot import a planted `hipercampo/` module, the `.bak-hipercampo` backup never follows a planted link and is owner-only, the CSP forbids forms and `<base>`, and the release workflow packages with a read-only token.
- Not verified: inside VS Code itself. The checks ran on the same page outside it, with
  the theme variables of each palette injected.

### Security and fixes — a random-jump review with adversarial subagents
Every item below has a regression test that was seen failing against the old code.
- **Memory text could break out of the injected block.** A stored line holding
  `</system-reminder>` or a forged `[memory - …]` header reached the model as framing.
  Every path that injects memory (recall, identity, muse, the candidate line) now
  goes through `neutralise()`; the injection scanner normalises Unicode confusables and
  catches more phrasings. On the real 1538-row memory: 0 new false positives, 0 lost
  detections.
- **Linked contexts were written to.** Reinforcement, redundancy vetoes, dream bridges
  and link upserts could touch another project's rows. A reader now never writes into
  what it reads.
- **Pause ("do not record") was honoured only by `remember`.** update, consolidate,
  forget, relink, dream, sleep, reinforcement on `get`/`muse` and the hook's own
  reinforcement (judged for the payload's project, not the hook process's cwd) now
  all honour it.
- **Registries fail closed.** An unreadable enabled/paused registry reads as "not
  enabled" / "paused"; writes are atomic under a lock, and `enable`/`disable`/`pause`
  report the state read back from disk.
- **`purge` really removes the secret**: grouped copies, facts rows, the WAL and the
  log lines that quoted it. It now also says what it cannot reach: the surprise
  model's unsalted word hashes (a guessed word can be tested, none can be read back).
- **`restore`** keeps every safety copy and works over a corrupt file.
- **Migrations:** a stale `.bak-vN` from an earlier database no longer stands in for
  the backup of the one being migrated; a read-only database with current columns
  opens again; `idx_kind` is rebuilt with its namespace (schema v8); a failed open no
  longer keeps the file locked.
- **forget:** decay and dormancy are compare-and-set, so a reinforcement committed by
  another process meanwhile is no longer overwritten.
- **Cycle:** a superseded fact said again is stored instead of reinforcing the retired
  row; ids beyond SQLite's range and NaN/infinite `k` no longer crash a tool.
- **Hook:** any JSON shape is accepted, a pasted file can no longer stall it, and the
  session bookmark's `git status` runs with `core.fsmonitor` off (a repo's config could
  execute code at every session end).
- **Audit log:** no forged entries from Unicode line breaks, secrets masked,
  `HIPERCAMPO_LOG=false`/`off`/`no` turn it off.
- **CLI:** `restart` recognises a server by its arguments, not a substring (it could
  `taskkill /F` a process that merely named it); `budget --set -5` is refused instead
  of becoming 0, which means no limit; `status` reads other servers' databases
  read-only and never creates or migrates them.
- **Viewer host:** the CLI runs with `PYTHONSAFEPATH` from the home directory, so a
  planted `hipercampo/` module is not imported; external opens are allow-listed; the
  `.bak-hipercampo` backup never follows a planted link and is owner-only; the CSP
  forbids forms and `<base>`; option values are passed as `--opt=value`.
- **Release workflows:** build, tests and packaging run without the publishing token;
  the publish jobs only upload the artifact that was checked (by sha256 for the .vsix).
- **Dependencies:** `npm audit` clean. `pip-audit` flags starlette and pyjwt through
  `mcp`, which this stdio-only server never reaches; `mcp` 1.30 has the same floors.

### Security — import trusted the file it was importing
- One valid JSON line whose `hv` was the wrong size took `recall` down for the whole
  context: every query stacks all vectors into one N × 1250 matrix and the reshape
  raised. The format promises one bad line costs one record.
- The `uid` was taken from the file, not recomputed. A record whose text was "any
  note" merged over whichever local memory owned that uid: superseded, dormant,
  importance 0, and the report showed the incoming text, so a dry run could not tell
  which memory was about to fall. A shared export in git was enough.
- A `link` record could join this context to another project's memory, because
  endpoints resolved against every context. Import must never write across contexts.
- Now each memory/fact uid is recomputed and must match, carried vectors must be
  exactly one hypervector, and link endpoints must live in the link's own context.
  Refused records are counted in the report's new `invalid`. Three tests, each seen
  red first.

### Fixed — `install` and `hook-install` could wipe the user's config
- A `settings.json`, `.mcp.json` or `~/.claude.json` that failed to parse was read as
  `{}` and the merge was written back over it: permissions, model, other MCP servers,
  all of Claude Code's state in the `--shared` case, gone and reported as success.
  The common trigger is a UTF-8 BOM, which PowerShell 5.1 and Windows editors write.
  Now a BOM is read, an unparseable file is refused and left untouched, and the write
  is atomic. Four tests, seen red first.

### Fixed — the session bookmark ignored pause and kept secrets
- With the memory paused ("do not record"), PreCompact/SessionEnd still saved the
  session's prompts and replayed them into the next session. Pause now covers it.
- The bookmark stored every prompt verbatim in plain text next to the .db; `remember`
  masks secrets and this did not. It now goes through the same `redact_secrets`.

### Fixed — six test files could fail and still pass CI
- CI runs every test file with a `__main__` block as a script and trusts the exit
  code. Six of them called `run_tests(globals())` and dropped its verdict: they
  printed FAIL and exited 0. None was failing; any failure would have shipped green.
  Found by breaking `session_cost.py` on purpose and watching the suite stay
  "green". New `tests/contracts/test_runner_exit.py` runs every such file with
  `HC_TEST_FORCE_FAIL=1` and requires a non-zero exit; seen red on the six first.

### Measured — what a compaction loses
- `scripts/session_cost.py --compactions [--window N]`: per compaction, the context
  before and after and the files re-read in the next N calls that were read before
  it (edited ones excluded). The only compaction so far in this project's
  transcripts: 501k → 61k, 5 of 5 reads after it were re-reads. N=1; a re-read is a
  proxy. Every rule in the report was checked by breaking it (5 mutations, 5 red).

### Measured — does the agent reject wrong memories, or never see them?
- `scripts/agent_demo.py` now reads `claude -p`'s event stream and records, per
  run, whether a hipercampo tool (or the hook, replayed on a copy of the database)
  put a memory in front of the model, flagged weak or not. New `--sets`/`--repeat`.
- Haiku 4.5, the 10 unanswerable questions × 3, three arms, 90 runs ($2.25):
  **56 exposures to a wrong candidate, 0 answers built on one** (48 flagged weak,
  8 not). Every remaining invention (3 without memory, 3 MCP-only) is one question,
  "maximum image upload size", answered from Claude Code's own system prompt: a
  harness confound, stated in the README. Limits: the wrong candidates were plainly
  off-topic; plausible-but-wrong ones are untested. The hook's weak flag also lands
  on 17 of 20 answerable questions, so the model judges content, not the label.
- The answer scorer counted "The working directory doesn't contain any project
  files yet" as an invention; fixed, test seen red first (1 verdict of 90 changed).

### Fixed — viewer (extension v0.9.24), found by adversarial tests
- **Below ~340px the whole panel scrolled sideways**, with ordinary data: 37px at
  300px, about the usual width of VS Code's side bar. The search box kept its
  natural width inside the flex row and pushed the mode selector out.
- **The Ideas headline was escaped twice**: an apostrophe read as `didn&#39;t`, an
  ampersand as `&amp;`. The card's text was escaped, then the whole sentence again.
- A stale MCP server's version string was written into the Status panel unescaped.
- A log action named like an `Object` key (`constructor`, `toString`) painted
  native code into its colour style. Cosmetic, and only possible with a hand-made
  log line.
- **A search starting with a dash was parsed as an option.** `-v` failed with
  "unrecognized arguments"; `--nav` silently became a different search mode with no
  query. The query now follows `--`. Checked against the real CLI in all four modes.
- **A CLI command that ran and failed was run again through other interpreters**
  (`python -m`, `python3 -m`, `py -m`), and the first that answered became the
  command for the rest of the session. A purge or a move that failed half-way could
  run a second time under another Python install. The fallbacks now apply only when
  the executable is missing; a real failure is reported once.
- **Windows: servers registered at Claude Code's local scope were invisible to the
  viewer.** Claude keys `~/.claude.json` projects as `e:/work/proj` (either drive
  case), VS Code reports `e:\work\proj`, and the lookup compared them as strings.
  Neither "edit linked contexts" nor opening on this project's namespace saw them.
- **A server name present at both user scope and local scope** was offered as two
  identical choices, and editing either rewrote the user-scope entry, which every
  project shares. Each choice now names its scope and edits exactly that entry.
- **The activity footer could announce an idea it had already shown.** It finds
  "where it left off" by the last log line it saw, and matched that line's FIRST
  occurrence. Byte-identical lines are common: 78 consecutive pairs in 5000 lines of
  a real log, mostly `dream` results, which are exactly the lines the footer turns
  into a clickable "found an idea". It now matches the last occurrence.
- `host.test.js` now also covers the wide panel (opened once, brought forward and
  reloaded, reopened after closing), choosing a database (and that every later CLI
  call runs against it), the settings handed to the CLI's environment, and the
  webview's CSP (no placeholder left, the script's nonce equal to the policy's).
  No bugs there; each case was checked by breaking the code it guards.
- The viewer's CI job runs on **Windows** as well as Linux. Both bugs found in the
  extension host on 2026-12-01 that depended on the platform were Windows-only.
- New `editor/tests/watch.test.js` (8 cases, real `fs.watch` on a temp folder): the
  mute window that stops the viewer's own reads from reloading it in a loop, one
  reload per burst of WAL events, the `.log` next to the database refreshing while
  another `.db` in the same folder does not, re-watching when the database changes,
  and the footer's baseline, rotation cap and silent failure. Its first version of
  the loop test passed with both guards deleted (it only touched the WAL on `graph`,
  before watching starts); fixed so every CLI call touches it, as the real one
  does. Deleting the guards, the file-name filter, or the old watcher's `close()`
  now each turn it red.
- New `editor/tests/host.test.js` (20 cases) and a reusable `host-harness.js` for
  the extension host: every webview message branch, the purge confirmation, and
  the `~/.claude.json` rewrite (other keys, indentation, byte-exact backup) against
  a temporary home, never the real one. The four regressions above were seen
  failing first; two mutations (purge without confirmation, a move offering its
  own context) were confirmed to turn the suite red.
- New `editor/tests/e2e/adversarial.spec.js` (23 tests): markup in every text field
  of every panel, text that must read exactly as written, partial CLI answers,
  prototype-named keys, and a narrow side bar. Each fix was seen failing first.
  `viewer.js` line coverage 77.1% → 81.3%. What it deliberately does not test:
  numeric fields (ids, pids, counts) are interpolated raw because the CLI types
  them, and `null` entries inside arrays, which the CLI cannot emit.

### Fixed — viewer (extension v0.9.23)
- **The Facts and Ideas tabs showed every context's, even with the list filtered
  to this project.** 0.9.22 made the viewer open on the workspace's own context,
  but only the list, map, timeline and scatter honoured that filter: Facts and
  Ideas rendered everything the CLI returned (`--all-namespaces`). They now follow
  the same context chips and "all contexts" box, and re-render at once when the
  filter changes. Spotted by the user on a real memory. One Playwright test, seen
  failing against the old `viewer.js`.
- The viewer workflow now packages the `.vsix` and attaches it to the tag's GitHub
  release instead of publishing to the Marketplace (which needs a secret the
  repository does not have); the Marketplace upload is done by hand.

## [0.1.0b18] — 2026-12-01

**In short:** an agent with hipercampo now actually answers from memory — measured
with real `claude -p` runs, Haiku 4.5, N=10 per cell, two runs: no memory 0/10, MCP
server only 5–7/10, MCP + hook 8–9/10, nothing invented with the hook (Sonnet 5,
one run: 0 / 8 / 9). Before this release every arm read 0/10. Also: muse no longer
undoes forgetting, associations are rebuilt above each memory's measured noise,
and memories that share a rare name are linked.

**Upgrading:**
1. `pip install -U --pre hipercampo`, then restart the MCP servers (the viewer's
   ↻ button, or `hipercampo restart`): a running server keeps serving old code.
2. Once: `hipercampo relink --all-namespaces` to see what would change, then
   `--apply` (it backs the file up first). See INSTALL, "Are its associations
   real?".
3. **New viewer, v0.9.22**, on the VS Code Marketplace
   (`armandojaleo.hipercampo-viewer`): it opens on this project's memories instead
   of every context's (details below). VS Code updates it on its own; the `.vsix`
   is also attached to the
   [GitHub release](https://github.com/armandojaleo/hipercampo/releases/tag/v0.1.0b18).

New scripts to reproduce every number here: `scripts/remembers.py` (recall across
sessions through the real MCP server), `scripts/agent_demo.py` (agent with and
without hipercampo; spends real model calls), `scripts/session_cost.py --cut`
(what cutting a long session saves), and a reproducible `scripts/tokens.py`.

### Changed — the hook offers weak candidates on a clear question
- **Measured with real model calls first** (`scripts/agent_demo.py`, headless
  `claude -p`, Haiku 4.5, N=10 per cell): with the strict gate, an agent with
  hipercampo installed answered 0/10 paraphrased questions from memory — the model
  never calls the tool on its own and the hook stayed silent. Now a CLEAR question
  below the answer gate gets 2–3 candidates flagged weak (`why: "only weak matches,
  judge them"`), if their similarity clears `WEAK_CANDIDATE_MIN_SIM` (0.08, small-N
  constant, stated). Result: **7/10 correct, 0/10 invented** on questions memory
  could not answer (all 10 weak candidates rejected), ~27% fewer tokens per run
  than without memory. Uncertain questions and statements keep the strict bar; an
  unrelated question ("capital of Mongolia") still gets silence.

### Changed — MCP instructions name the trigger for `hc_recall`
- The server's instructions now say: a question about this project (setup,
  decisions, history) goes to `hc_recall` **before answering or exploring files**.
  Measured with the same harness (Haiku 4.5, N=10): MCP-only arm 0/10 → 7/10 —
  what clients without hooks get; with the hook too, 7/10 → 9/10, 0 invented.
  Cost: the model calls the tool and takes more turns; tokens per run rose, most on
  questions memory cannot answer (hook arm 84k → 138k there).

### Changed — `hc_recall` answers paraphrases (response shape: new optional fields)
- **An explicit `hc_recall` no longer returns `[]` when the gate abstains: it returns
  the best candidates flagged `low_confidence: true` with a `note`, unreinforced.**
  Measured with the new `scripts/remembers.py` (two real MCP server processes, N=20
  facts + 10 unrelated questions): paraphrased questions went from hit@3 0.05 → 0.75
  (lexical) and 0.40 → 0.90 (semantic); confident false recall stays 0.00. The cost:
  every unrelated question now gets flagged candidates the model has to reject —
  whether it does is not measured yet. The gate's floor (0.19) sat above 19 of 20
  paraphrases; no scalar floor separates them from unrelated queries (same lesson as
  LongMemEval), so the explicit question hands the judgement to the model instead.
  `Hipercampo.recall()` and the hook keep abstaining by default
  (`on_abstain="empty"`): unprompted, staying quiet is still right.
- **The token bill (`scripts/tokens.py`) measures a seeded throwaway database**, not
  the user's real one, and no longer crashes on a Windows console. Re-measured with
  tiktoken: ~33k tokens per 30 turns of hipercampo's own overhead (the README said
  26k and read as a saving on the session; it is not).

### Added — `hipercampo relink`: rebuild associations above the measured noise
- Measured on a real memory (1404 memories, 9 contexts): random pairs reach
  similarity p99 0.62–0.66 per context, above the fixed `LINK_SIMILARITY` 0.58, so
  most lexical links were indistinguishable from noise (61% below the random p99),
  and 42% of the consolidation links (inherited from the knn map) sat below even
  0.58. `relink` samples each context's noise floor, removes lexical and
  consolidation links below max(0.58, p99), adds the entity links older memories
  never got, and stores the threshold so new writes link above it too. It never
  touches memories, the knn map, atom links or dream proposals. **Reports only**;
  `--apply` backs the file up first. Dry run on that memory: ~8.7k of ~12k links
  removed, ~400 entity links added (a first count of ~1.1k included pairs already
  linked lexically; relink is idempotent now, tested). Stated: in the 0.59–0.62 band some removed
  pairs ARE related (lexical similarity cannot tell them apart there); recall does
  not walk the graph by default, so this affects muse, dream and consolidation.

### Added — two memories sharing a rare name are associated
- Short facts that share only a proper name or an identifier ("dashboard named
  Atlas" / "Atlas is refreshed every Monday") sat far below the similarity
  threshold, so muse's indirect path did not exist. `core/entities.py` recognises
  an entity by its SHAPE (capitalised mid-sentence, or letters mixed with digits or
  `#_-.`) and links the pair (`type="entity"`, weight 0.9) unless the name is
  already in more than 3 other memories. Measured, one fresh database per question
  and method: on 5 chains **written after the weight was chosen**, recall or muse
  answered 3/5 → **5/5** (muse alone 0/5 → 2/5); on the 5 chains it was tuned on,
  2/5 → 4/5. Cost: on 20 unrelated facts one entity link formed ("API") and muse
  offered 4 "indirect" ideas instead of 1. Blind spot, stated: a lowercase plain
  name ("kestrel") is not caught. Existing memories get no entity links until they
  are re-linked.

### Fixed
- **dream proposed one memory cut in pieces as an "idea".** On a real memory 14
  of 30 ideas in one context bridged two atoms (or consolidations of atoms) of the
  same source through that very source. Skipped now by structure (both derive from
  the bridge via atom/consolidation links) and by text (both are mostly the bridge's
  own sentences, for when relink removed the derivation link): 14 → 0. Stated: the
  remaining ideas on that memory are mostly obvious topical neighbours (two
  checkpoints of the same day); whether dream's ideas are worth reading is not
  measured, and needs a human judge.
- **`muse` walked the navigation map as if it were association, and undid
  forgetting.** knn links are the map (every write links its 4 nearest, even at
  noise-level similarity); `neighbors()` did not filter them, so muse offered
  "indirect connections" between unrelated facts (Flutter → Celery) and woke the
  dormant memories it reached. Measured on 20 facts, 10 dormant: 10 questions about
  other facts **woke all 10 and offered 30 "indirect" ideas; now 1 and 1**. Muse,
  recall with hops and consolidation no longer walk the map; dream still may, since
  it only proposes and filters each pair. Retrieving a dormant memory asked for
  directly is unchanged (9/10). Open: 50 short project facts formed only 2 real
  association links, so muse's indirect path rarely exists yet. Found because a
  human asked what muse is for.
- **The injection budget overran tight budgets under tiktoken (30 → 32).** The
  always-included header was not counted against the omission notice's reserve; a
  short notice is now used when the long one cannot fit. One CI cell installs
  tiktoken so this path can go red.

### Fixed — viewer (extension v0.9.22)
- **The list opened on every project's memories, not this one's.** The viewer fetches
  all contexts and started with "all contexts" selected, so with many projects in one
  database, "newest first" was mostly someone else's work. It now opens filtered to
  the workspace's own context, resolved like the agent does: the `hipercampo.namespace`
  setting, then `HIPERCAMPO_NAMESPACE` of a hipercampo server in this folder's
  `.mcp.json` (or its entry in `~/.claude.json`), then the `proj-<dir>` convention.
  If that context has no memories it still opens on everything, never on an empty
  screen. A refresh also no longer resets the filter the user picked.
  Two Playwright tests; the first was seen failing against the old `viewer.js`.
  The namespace resolution in `extension.ts` has no test of its own yet.

## [0.1.0b17] — 2026-11-13

### Added — core
- **Where you left off, across sessions.** The hook now also runs on `PreCompact` and
  `SessionEnd`. It reads the transcript and keeps a per-project bookmark: the session
  title, what was asked, files changed, commits, and the end of the last message,
  which is where the next step usually is. `SessionStart` injects it within
  `HIPERCAMPO_CHECKPOINT_BUDGET` (250). A long session is expensive because every
  turn re-sends its history, and starting a new one is only free if nothing is lost.
  Until now that depended on someone calling `hc_remember` at the right moment.
  Extractive, no LLM. Failed edits don't count as changes. One-word replies ("si")
  and IDE blocks aren't treated as requests. Pasted text is kept, because it is often
  the request itself. An empty session never overwrites a real bookmark, and a
  resumed session doesn't get its own bookmark repeated back. On a real session the
  first cut trimmed from the bottom and dropped "last said" while keeping six file
  paths, so the trimming now goes by priority. `hook_installed` reports installs
  made before this as incomplete, so `enable` offers the upgrade.
  `hipercampo/support/checkpoint.py`, `tests/support/test_checkpoint.py`.
  Commits are what **git confirmed** (`[main 0beb734] Subject` in the command's
  output), not what the command text says. Run on its own real session, the first
  version reported a commit that never happened: a command that only *mentioned*
  `git commit` while testing a regex. It also missed the real one, a multi-line
  `-m "…"`.
  The bookmark also lists what was left **uncommitted** (`git status`). On the
  first real resume, the next step was there but its *why* lived only in that
  uncommitted diff, and the new session had to go and find it.
- **`scripts/session_cost.py`: what a long session really costs.** It reads the
  `usage` of every call from Claude Code's transcripts. Measured: 44k → 157k
  tokens of context per call over 61 calls. This replaces two scripts from the first
  commit of this feature. One modelled injection with invented numbers and reported a
  "25% saving" that was never measured. The other measured only the memory's
  injection, which is under 1% of the context.

## [0.1.0b16] — 2026-09-22

### Added — core
- **`hipercampo install [--isolated | --shared]`: one command instead of three manual
  ones.** Registers the MCP server for this project (a project-scoped `.mcp.json` for
  `--isolated`, with its own `proj-<name>` namespace; a user-scope entry for `--shared`,
  joining an existing one if the user already registered hipercampo that way elsewhere
  instead of creating a second, competing entry), runs `hipercampo enable`, and installs
  the SYNAPTIC hook globally if it's missing. Without a flag it asks interactively;
  found live that `sys.stdin.isatty()` can report "interactive" on a closed/redirected
  stdin (git-bash on Windows) — `input()` failing with `EOFError` is now treated the
  same as a non-interactive terminal (refuse, don't guess) instead of crashing with a
  traceback. `hipercampo/support/mcpsetup.py`, `tests/support/test_mcpsetup.py`.
- **`hipercampo hook-install [--global]`: same idea, for the SYNAPTIC hook alone.**
  Found live: a Claude Code session opened in an already-enabled project, with the MCP
  server registered, still had no idea hipercampo existed — nothing had ever called
  `hipercampo hook`, because the hook from docs/INSTALL.md had never been hand-copied
  into anyone's `settings.json`. Additive and idempotent: preserves whatever else is
  there and recognises a differently-spelled existing entry instead of duplicating it.
  `hipercampo/support/hooksetup.py`, `tests/support/test_hooksetup.py`.

### Changed — viewer listing & site
- **The Marketplace description and the viewer's README led with a feature list, not
  with why any of it matters.** Both (EN/ES) now open with what the viewer actually
  shows you — an agent's memory thinking, not just a UI tour. `editor/package.nls*.json`,
  `editor/README*.md`.
- **A `docs/posts/` section**, sharing `docs/index.html`'s design language via the new
  `docs/style.css`, for write-ups longer than a changelog line deserves — starting with
  the abstention-gate investigation (floor, then margin, then the structural proof that
  neither could ever have worked) as the first post.

### Added — core
- **`hipercampo export` / `hipercampo import`: the same memory on more than one
  machine.** Two machines that both grew memories while apart could not be
  reconciled before: `backup --restore` copies the file *over* the destination,
  and a sync client (Dropbox, OneDrive, git) resolves a divergence in a binary
  SQLite file by picking a side — the other side's memories vanish with nothing
  to notice. Export writes a JSON Lines log of what the database *means*;
  import MERGES it. `storage/exchange.py`, covered by
  `tests/storage/test_exchange.py`.
  - **No local ids travel.** Records are addressed by a content hash (`uid`), so
    links, `memories.fact_id` and `facts.supersedes` resolve against local ids on
    arrival. `memories.id` is AUTOINCREMENT, so the same memory holds different
    ids on each machine, and a format carrying ids would rewire the graph to
    the wrong memories — silently, since a wrong graph only retrieves worse.
  - **The merge is a small CRDT**, so importing twice, or in any order, from any
    number of machines converges: accumulators (`strength`, `access_count`,
    `last_access`) take the max — deliberately not the sum, which would inflate a
    memory on every re-import of an append-only log; `created` and its birth
    `novelty` take the earliest; judgements (`importance`, `confidence`,
    `dormant`, `superseded`, `consolidated`) are last-writer-wins by
    `last_access`, and each one overwritten is listed in the report.
  - **Hypervectors travel only when they cannot be recomputed.** `encode_text` is
    seeded with sha256 per token, so an ordinary memory's vector is identical on
    any machine and is left out of the file. A consolidated semantic memory
    carries the *bundle* of what it absorbed rather than the encoding of its own
    label, so the export compares before omitting and ships those verbatim.
    Recomputing them would have lost the consolidation with no error anywhere.
  - **Dry run by default**; `--apply` writes. Import respects write isolation
    (only the configured context, `-A` for the whole file); `type='knn'` links
    and `surprise_counts` are not exported (a rebuildable index and a threshold
    nobody could reason about after merging).
  - **Known gap, stated rather than hidden: `purge` does not propagate.**
    Physical deletion leaves nothing to export, so a purged memory returns from
    the other machine on the next import. Forgetting (`dormant`) propagates fine.

## [0.1.0b15] — 2026-08-13

### Fixed — core
- **Pause was global, not per-project.** Pausing recording from one project
  silently paused every other project sharing the same database. `pause()`/
  `set_paused()` now use a per-directory registry (`hipercampo.paused_projects`,
  the same pattern as the opt-in `hipercampo.projects` registry), and the CLI
  (`pause`, `resume`, `graph`, `status`) takes an explicit `--project`/`path`.
- **`dream()`'s hypothesis text had a stray typo** (`«mm{text}»`) reaching agents
  over `hc_dream`/MCP.

### Fixed — viewer (extension v0.9.21)
- **The extension passed no project path to `pause`/`resume`/`graph`/`status`**,
  relying on `execFile`'s inherited (and wrong) working directory — the same
  trap that had already bitten `enable`/`disable` once. Now passed explicitly
  on every call, closing the pause bug above end to end.
- **Ideas cards showed garbled multi-line fragments instead of a readable
  snippet.** A consolidated memory's text can be a multi-line bulleted summary;
  the card sliced the first 70 *raw* characters, so bullets and line breaks
  landed mid-sentence. Whitespace is now collapsed before cutting, with a
  visible "…" when something was trimmed; the same fix extends to the pair
  cards and the "via" line, which previously showed the full untruncated text.

### Added — viewer (extension v0.9.21)
- **Ambient activity footer.** A short, non-intrusive phrase in the footer for
  what the memory is doing right now — recalling, saving a memory, dreaming —
  sourced from the decision log, never a popup. A found dream bridge gets its
  own phrase and is clickable to jump to Ideas; a turn with real token savings
  says so. No phrase for uninteresting entries (e.g. a token injection with no
  savings stays silent).

## [0.1.0b14] — 2026-08-09

### Changed — core and compatibility
- **The package is organised in layers.** `hipercampo/core/` (algebra and encoding),
  `support/` (paths, logging, budget, warnings), `storage/` (SQLite), `cycle/` (the
  memory itself). Each layer only looks downwards, which is what keeps the core
  measurable — and embeddable — on its own. `cli.py` and `server.py` stay at the
  package root because they are public paths, and `hipercampo.encoder` and
  `hipercampo.roles` still import exactly as documented; `tests/contracts/
  test_public_paths.py` holds all of that in place.
- **Production code and the primary contributor documentation are now in English.**
  Spanish is deliberately kept where it is the thing under test:
  the recall corpus, the injection strings that exercise the Spanish patterns in
  `support/safety.py`, and the viewer's Spanish localisation.
- **`hc_learn(tipo=…)` is now `hc_learn(kind=…)`** in the MCP tool, with English
  values (`rule|lesson|decision|preference`). The Python API still accepts `tipo=`
  and the Spanish values, because those keys are written into stored rows: a plain
  rename would have quietly filed every existing rule and decision under "lesson".

### Added
- **Per-project opt-in — hipercampo starts switched off.** Registering the server no
  longer means it acts: in a project that has not opted in, the hook stays silent and
  the tools decline with an explanation instead of reading or writing. Enable it with
  `hipercampo enable`, or from the viewer, which shows the state and toggles it.
  The unit is the directory, not the namespace — a server registered at user scope
  carries one namespace, so every project without its own `.mcp.json` shares it.
  An installation that already holds memories keeps working untouched until the
  first `enable`/`disable`; `hipercampo projects` reports which state you are in.
- Faster core: the hypervector bundle and pairwise similarity are vectorised, and
  the O(N²) maintenance loops no longer decode the same blob per pair. Measured at
  N=1500: consolidate 21.1s → 6.4s, dream 33.5s → 11.1s, reindex 10.4s → 5.5s.

### Fixed
- **The token bill was reporting clock seconds.** Log entries begin
  `YYYY-MM-DD HH:MM:SS tokens `, so the pattern `(\d+) tok` matched `07 tok` — the
  seconds — and never reached the real figure. Measured on a real log: 5304 reported
  where the true total was 65451, a 12x under-count of the number this project uses
  to argue for itself. The viewer's chart had been reading it correctly all along,
  so the summary and the graph in the same panel disagreed on the same data.
- **The decision log lost entries to line breaks.** A memory containing a newline
  split its entry in two; the orphaned half had no timestamp or action and surfaced
  in the viewer as a "?" row. Newlines are collapsed on write and orphans filtered
  on read, since the log is append-only.
- **CI was running zero tests and passing green.** `tests/test_*.py` does not descend
  into subdirectories, so grouping the suite into folders left it matching nothing.
  Discovery is now recursive and finding zero tests is an explicit failure. With the
  suite actually running again, the Windows cell immediately caught a real bug.
- `forget()` committed the whole connection, so nested inside an atomised write it
  half-committed the caller's work.
- `_self_store` carried the `@resilient` decorator, which returns an error dict where
  a `Store` was expected: a transient database failure became an `AttributeError`
  instead of the readable message it promised.
- Four type errors that had `mypy` — and therefore main — red since the restructure.

### Security
- Every workflow declares `permissions:` explicitly; `pip-audit` now blocks CI
  (measured clean in a fresh virtualenv); CI tooling is version-bounded; `VSCE_PAT`
  is no longer passed as a command-line argument, where argv is readable by other
  processes on the runner.
- `SECURITY.md` claimed the core contains no `subprocess`. It does, in
  `support/procs.py`. The usage is safe — argument lists, no `shell=True` anywhere,
  a constant PowerShell query, PID validated before use — but the sentence was false.
  Three items listed as pending were already done and are now marked as such.

### Changed — viewer
- **Viewer redesign (extension v0.9.15) — constellation map, clearer information
  architecture, and a stable simulation.** Map nodes are now colored by cognitive
  state (episodic / semantic / atom / superseded / dormant) with a soft glow;
  hovering a node highlights it and its neighbors and reveals labels only on focus
  (not all at once). A new **neighborhood mode** shows the chosen node plus N hops
  instead of the whole graph, so large memories stay legible, and clicking a node
  re-centers the neighborhood. The force simulation is hardened against divergence
  (repulsion cap, velocity/position clamps, NaN guards) with a fail-safe zoom-to-fit,
  fixing nodes that could fly off and vanish — verified by replaying the real graph
  through the physics with zero non-finite coordinates.
- **Viewer information architecture.** Querying (search + type/sort filters + context
  chips on their own row) is separated from operating (pause, weave, refresh, change
  database, report issue moved into the tab bar). Refresh no longer clears the search
  box. The List gains sort and type filters (client-side); recall/muse show the
  estimated MCP payload token cost of the current result. Status rows align on a
  reserved status-dot column; token history bars reveal their value on hover.
- **The release path now executes the webview in Chromium.** Playwright covers real DOM
  rendering, EN/ES localisation, filtering, map activation, the VS Code message contract,
  and stored-markup escaping in both main CI and the Marketplace tag workflow. It found
  and fixed a counter that included hidden atom fragments and an atom filter that could
  select fragments only for the list to hide them again.

## [0.1.0b13] — 2026-08-06

### Added
- **The VS Code viewer is now bilingual and branded (v0.9.10).** English is the
  default for the host, startup HTML, Marketplace metadata and documentation; Spanish
  remains a complete locale. A tested localization contract covers both languages and
  fallback behavior. The new 128×128 memory-field icon and gallery banner give the
  Marketplace package a product identity without replacing the theme-aware Activity Bar
  glyph.
- **Context efficiency is now a quality gate.** `scripts/context_efficiency.py`
  measures retrieval quality, selective precision, abstention, complete MCP payload
  tokens and p50/p95 latency on 30 positive plus 30 unrelated queries. Current lexical
  results are MRR 0.744, abstention 0.833, selective precision 0.786, payload p95 401
  estimated tokens and latency p95 ~6.2 ms. The same dependency-free runner accepts
  official LongMemEval JSON and reports evidence-session recall@k separately from LLM
  answer quality; a schema-faithful offline fixture protects the adapter.
- **Cognitive ablations are measured, not assumed.** `scripts/ablations.py --check`
  isolates surprise, confidence, propagation and consolidation on fixed corpora and
  queries, emits JSON for machines and now runs in CI. Measured lexical results:
  surprise stores 46/100 routine observations while retaining the rare anomaly;
  confidence raises MRR 0.783→0.820; propagation is neutral at 0.820; consolidation
  cuts active nodes 20→11 while raising content MRR 0.820→0.860.
- **Prediction memory survives restarts.** The adaptive surprise model now persists its
  unigram/bigram counts and 300-sample calibration window per namespace, including
  observations rejected as redundant or predictable. Token identifiers are stable
  hashes rather than plaintext, migrations upgrade existing databases to schema v7,
  and model updates commit atomically with memory writes. A 1,000-update in-memory
  probe costs 0.244 ms per observation; restart, isolation, growth bound and rollback
  behavior have regression tests.
- **Real-corpus navigation quality gate.** `scripts/nav_real.py --check` now fails CI
  when navigation drifts from full scan, semantic group quality degrades, p95 latency or
  resident memory exceed their budgets, the explored fraction grows too far, or the
  reproducible stdlib corpus becomes too small. `--json` exposes the same metrics for
  machines; focused tests verify every failure path.
- **Structured facts are visible in the viewer (v0.9.8).** The **Facts** tab exposes
  role-record queries and history without dropping to the CLI, while Ideas now explains
  plainly what bridge produced each hypothesis.
- **Living memory: the viewer warns when a server runs stale code.** An MCP server is a
  long-lived process that loads code at startup and can't hot-reload, so after upgrading
  hipercampo a running server may keep serving the old code silently (e.g. not atomizing).
  Now the server signs its version + pid into memory on startup; `hipercampo status`
  compares it to the installed version; and the viewer (v0.9.7) shows an *"old code"*
  badge with a one-click **↻ restart** on the stale server (the client relaunches it fresh).
  No more memory quietly in a coma after an update.
- **Atomization on write — buried facts stop being invisible.** A long note used to be
  one hypervector; a short query for one fact inside it was almost unrecoverable, because
  bundling T facts dilutes each by ~1/√T. Now `remember()` splits multi-idea text into
  atoms (`hipercampo/atomize.py`, dependency-free sentence/clause segmenter for ES/EN) and
  stores each atom linked to its source (`type='atom'`). Measured (`scripts/atom_probe.py`):
  finding a fact buried in a 64-fact text goes from **hit@1 0.15 (monolithic) to 1.00
  (atomized)**; end-to-end, a short cue retrieves the exact atom. Only **long documents**
  are split (≥500 chars and ≥4 atoms, tunable via `HIPERCAMPO_ATOMIZE_MIN_LEN`): a short
  note stays whole, since atomizing it would just scatter meaningless fragments. And the
  atoms are **hidden from the flat memory list** (a fragment out of context is not a
  memory) — the list shows the coherent source; atoms stay for precise recall and appear
  under their source in the Map (green edge). Opt out with `HIPERCAMPO_NO_ATOMIZE=1`.
  Tests in `test_atomize.py`, `test_atomize_remember.py`.

### Changed
- **Production navigation spends less without losing answers.** Recall now requests
  2×k candidates (minimum 12) instead of 3×k (minimum 16). On 655 real stdlib
  documents, 12/12 plus topology-adaptive shortcuts preserves navigation-vs-scan
  fidelity at 1.000 while reducing visited nodes from 81.3% (old 48/48) to 42.6%.
  Adaptation removes shortcuts only for one dense component with at least 30% two-hop
  coverage. The community corpus (8.7% coverage), sparse chains and separate islands
  keep both small-world shortcuts and their recall. The fixed mode remains available
  for exact ablations. At 10,000 structured memories, 12/12 preserves precision@5
  1.000 while improving 16/16 from 1.950% to 1.751% visited.

### Fixed
- **The full MCP tool-surface test no longer races server shutdown on Python 3.13.**
  It now performs the stdio handshake response by response, uses one request ID per
  call and closes the subprocess deliberately instead of batching requests and sending
  EOF before the larger `tools/list` response could flush. The complete contract remains
  asserted; only the invalid transport timing changed.
- **Atomized writes preserve document integrity.** Source, atoms and their links now
  share one database transaction; link failures roll back the whole write, duplicate
  atoms reuse their reinforced IDs, and content beyond `MAX_TEXT_LEN` cannot leak into
  standalone atoms. Under `HIPERCAMPO_MAX_MEMORIES`, the source and accepted atoms are
  protected as one bounded group instead of evicting one another.

## [0.1.0b12] — 2026-07-30

### Added
- **Hierarchical GPS recall at 100k.** Navigable recall selects semantic islands through
  vectorized VSA landmarks before traversing the local graph. In the reproducible
  structured benchmark (30 queries, 100,000 memories), group precision@5 is **1.000**,
  p50 **6.07 ms**, p95 **6.94 ms**, visiting **1.094%** of memory.
- **Shared Claude/Codex memory contract.** Repository configuration and agent guidance
  use the same MCP namespace, with tested safe write boundaries and neutral instructions.
- **Explainable navigation in the viewer.** Recall mode, visited-node cost and score
  components are visible in the VS Code UI. Viewer version is now **0.9.5**.

### Changed
- **Resident index compressed for robots.** Narrow streaming SQL loads, CSR adjacency,
  and one positional VSA matrix reduce the 100k cold-build peak from **558.8 MB to
  189.7 MB** and resident index size to **141.5 MB**, close to the vectors' 119 MB
  physical floor. Cold construction is **7.46 s** and warm reuse **0.073 ms**.
- Navigable search returns results and visit statistics in one traversal and keeps the
  graph resident until local or external structural changes invalidate it.

### Fixed
- The viewer package now includes its MIT license.
- Navigable persistence, namespace isolation, restart behavior and external SQLite
  invalidation have dedicated regression coverage.

## [0.1.0b11] — 2026-07-30

### b10 progress
- **MCP dependency capped before 2.0.** Release now installs `mcp>=1.28.1,<2`, because `mcp 2.0.0` removed the `mcp.server.fastmcp` import path used by the current server.

### b9 progress
- **CI/release dependency alignment.** Mypy now targets Python 3.12, matching CI, and the MCP dependency minimum is pinned to a version that provides `mcp.server.fastmcp` for the release smoke.

### b8 progress
- **Release lint fix.** CLI/nav tests and MCP smoke now pass the release ruff gate.

### b7 progress
- **PyPI release smoke fixed.** The MCP smoke test now runs against an isolated `data/_mcp_smoke.db` and preserves server stderr, so clean release environments fail with actionable diagnostics instead of `el servidor cerró sin responder`.

### b6 progress
- **Navigable recall, first safe cut.** `recall(nav=True)` can use the persisted navgraph as a candidate generator, reports `recall_mode`/`visited`, and keeps the classic scan path as fallback/default.
- **Ideas now explain themselves.** `dream()` returns a compatible `diagnostic` payload, and `dream --all-namespaces` aggregates it per context so the viewer can explain why Ideas is empty.
- **Viewer v0.9.3.** Added a database picker from the UI and made the weave button less aggressive on small memories (`--neighbors 4`).
- **MCP recall catches up.** `hc_recall` now exposes `max_scan`, `nav`, and `nav_auto`, closing the embedded/robot budget and navigable-recall path for agents using the MCP surface.
- **Assist can now inherit the same budget/index path.** `hc_assist` accepts `max_scan`, `nav`, and `nav_auto`, so autonomous memory decisions do not have to fall back to full scans.

### Added
- **Curation & control — put memories where they belong, tame the servers and the
  budget (extension v0.8.0).** Using the viewer for real surfaced that memories were
  landing in the wrong context (project notes in `personal`, because an MCP server was
  configured with `HIPERCAMPO_NAMESPACE=personal`). So:
  - **Reclassify** — move your own memories to another context. `store.reclassify()`,
    `hipercampo reclassify --ids … --to <context>`, and a per-card action in the viewer
    (pick an existing context or create a new one). Only touches your own memories, never
    linked/other contexts; links whose both ends move go with them, links that would
    cross contexts are cut (isolation holds). Tests in `test_reclassify.py`.
  - **Tame the servers** — each MCP server now shows *which context it serves* (via
    `psutil`, an optional `[procs]` extra), so duplicates/orphans are visible; a **✕**
    per server closes it (`restart --pids`), and the client relaunches it fresh.
  - **Tune the token budget** — the hook budget is now adjustable and *persisted* next
    to the `.db` (`hipercampo budget --set N`, and −/+/reset in the Tokens tab); the hook
    respects it the next turn, no restart. `HIPERCAMPO_HOOK_BUDGET` still wins if set.
  - **Context selection that doesn't vanish** — clicking a context chip now shows *only*
    that context (click again for all); unchecking "all contexts" isolates one instead of
    emptying the screen. The viewer always fetches all contexts and filters client-side.
- **The viewer speaks your language (en/es), plus new tools (extension v0.6.0).** The
  viewer now follows VS Code's UI language: English by default, Spanish when VS Code is
  in Spanish. Strings live in an in-webview dictionary; the manifest uses `package.nls`;
  the language is injected from `vscode.env.language`. New in the viewer:
  - **Ideas tab** — the bridges *dreaming* proposes between distant memories that share a
    common associate but aren't linked (hypotheses, not evidence). Backed by a new
    `hipercampo dream --json`, always dry-run: it shows ideas, never persists them.
  - **Status** gained an *open the log* button, each **MCP server**'s identity (which
    memory file it serves), and a **backup** button (runs `hipercampo backup`).
  - A **report-an-issue** button (opens GitHub) in the header.
- **Embeddable core, now by contract.** The core (VSA + store + memory cycle) does
  not depend on `mcp` — that's just one transport — so `import hipercampo` runs with
  only `numpy`, fit for embedded systems and robots (Linux SBCs). This was true by
  luck; now it's enforced: a guard test (`tests/test_core_embebible.py`) fails CI if any
  core module imports `mcp`/`.server`, or if importing the package pulls `mcp` into a
  clean interpreter. The public core API is documented in `hipercampo/__init__.py`.
- **Bounded recall (`max_scan=N`) — a time/RAM budget for robots.** `recall(query,
  max_scan=N)` scans only the N most *alive* memories (strength + recency) instead of
  the whole store, so latency and RAM stay bounded where scanning 100k hypervectors per
  step isn't an option. It's an honest trade-off (an answer outside the top-N won't be
  found) and it's never silent: the decision log reports how many were scanned and
  whether it capped. Measured first — the naïve cap was *slower* (an unindexed `ORDER
  BY` cost more than a full scan), so an index (`idx_vivos`) was added: at 10k memories,
  capped recall runs **p50 ~35 ms vs ~200 ms full (5–6×) and flat as N grows**. Latency
  p50/p95/p99 and per-recall RAM are published in CI (`scripts/latency.py`). Tests in
  `tests/test_bounded.py`. (Python API for now — the embedded surface; MCP exposure later.)
- **CI safety net: mypy gate + full-matrix tests.** mypy is now a gate (config in
  `pyproject.toml`); 34 real type sloppiness cases were cleaned in the core (JSON dicts
  typed as `object`, unchecked `None`s before indexing/multiplying, `int|None` returned
  as `int`), none changing behaviour. The test matrix now discovers test files by
  **glob** instead of a hand-kept list that had been silently skipping four files
  (`list`, `budget`, `purge`, `core_embebible`) on Windows/macOS — exactly where
  platform bugs hide. Coverage floor stays at 78% (79% actual).

- **"Don't remember" mode (pause).** A switch — in the viewer's header and as
  `hipercampo pause` / `resume` — that stops the memory from writing: while paused,
  `remember`, `remember_fact` and `learn` are no-ops (they return `paused: true` and
  store nothing) and `recall` doesn't reinforce (no strength/use bump). Reading still
  works and **nothing is deleted** — resume and it's all there. For sensitive work or
  throwaway sessions. It's a **flag file** (`hipercampo.paused`) next to the `.db` that
  the MCP server, the hook and the CLI all check on every write, so it toggles **live
  and across processes** without a restart; `HIPERCAMPO_PAUSED=1` forces it for a whole
  session (overrides the switch). Surfaced in `hipercampo status` and the viewer's Status
  tab. Tests in `tests/test_list.py`.
- **A window into the memory, inside VS Code.** New viewer in `editor/` with four tabs
  over the same single fetch:
  - **List** — every memory as a card (type, the four axes, use count, last-seen, and
    dormant/consolidated/superseded/soon-dormant flags), with per-card actions.
  - **Map** — the associative graph, rendered as a force-directed layout on a plain
    canvas (no external libs; the CSP forbids CDNs): nodes coloured by project and sized
    by importance, edges by association, dream-bridges dashed. Drag, zoom, pan, click to
    focus a node and its neighbours.
  - **Timeline** — memories by recency with a strength bar, flagging the ones about to
    go dormant.
  - **Axes** — an importance × reliability scatter (size = strength) to spot the
    "important but unreliable" at a glance.
  - **Tokens** — the *bill*, made visible (the house trait): spent, saved-by-budget,
    injections, today; a budget gauge and the per-injection history as bars. Always an
    estimate, and says so.
  - **Log** — the decision log live (recall / remember / sleep / forget / tokens…),
    colour-coded by action, newest first.
  - **Status** — health with traffic lights: CLI, database (integrity, schema, size),
    memory per context, MCP server (running or not), and the log.
  - Cross-cutting: **project chips** to show/hide each namespace, a search with three
    modes (instant client-side **text**, agent **recall**, and **muse** — the *eureka*
    path that surfaces indirect and dormant associations), and two ways in: a **status
    bar** button (opens the wide side panel) and an **activity-bar** icon that hosts the
    *full* viewer in the sidebar. It **auto-refreshes** when the `.db` or `.log` changes
    (watching the folder, debounced) so what the agent does shows up without reopening;
    the map keeps node positions across refreshes so it doesn't re-jump.
    Read-only for browsing; forgetting and deleting are explicit CLI actions with confirmation.
- **New CLI commands the viewer stands on** (useful on their own too):
  - `hipercampo list` — dump memories (table, or `--json`). Filters `--all-namespaces`,
    `--include-dormant`, `--kind`, `--sort`, `--limit`.
  - `hipercampo graph --json` — nodes + edges of the associative graph (only edges whose
    both ends are shown).
  - `hipercampo dormant --ids N[,M] [--wake]` — forget/reactivate by id (the reversible
    "forget" the viewer's 💤/☀️ buttons use), and `purge --namespace` to scope a physical
    delete.
  - `hipercampo status` — health as JSON (CLI, DB integrity/schema/size, memory per
    context across the whole file, MCP servers running, log). `hipercampo tokens` — the
    token bill (aggregate + time series). `hipercampo log --json` — the decision log
    structured. Tests in `tests/test_list.py` (in-process, so coverage counts them; no
    `hv` blob dumped; namespace isolation kept).
  - A finding worth stating: on a real corpus of *long* memories, the viewer's default
    search can't be `hc_recall` — the agent's abstention (calibrated `ANSWER_MIN_SCORE`
    plus the length dilution documented in `memory.py`) makes it stay silent on long
    entries, which is right for the agent and wrong for a human browsing. So text mode
    filters client-side; recall/muse stay available as an explicit "search like the agent".

### Fixed
- **Four Windows-only test bugs the Linux-only CI had been hiding** (the house lesson,
  live). `test_linked` deleted the `.db` but not its `-wal`/`-shm` sidecars, letting an
  orphan WAL leak the previous test's data on reopen (POSIX `unlink` of an open file
  masked it on Linux). Test hermeticity: a developer with `HIPERCAMPO_LINKED=*` (or
  `PAUSED`/`NAMESPACE`/`DB`) in their shell saw false failures — an "isolated" namespace
  suddenly seeing others; the harness now neutralises ambient config on import.
  `test_namespaces` failed to delete a `.db` whose handle had just been closed after
  concurrent threads (Windows won't delete an open file) — now gc + short retry. And a
  cp1252-vs-utf-8 clash reading the word "número" from a child process.

## [0.1.0b1] — 2026-07-23

Primera **beta**: la superficie de la API queda congelada (contrato en
`tests/test_api_contract.py`). Respecto a la última alpha: coste de tokens auditado y
recortado (87k → 26k por sesión), abstención **medida y calibrada** en vez de asumida,
purga física segura, cobertura 69% → 81% con suelo en CI, y CI en los tres sistemas.

### Added
- **Token budget: hipercampo now knows what it costs you.** Nobody had ever measured
  it. The bill turned out to be the opposite of what was assumed: the hook was the
  cheap part (~244 tok/turn) while the **tool definitions travel in every single
  request** (~2,658 tok) and quietly occupy the context window even when the memory
  is never used. New `scripts/tokens.py` measures both, so the claim is checkable
  rather than asserted.
  - Tool descriptions rewritten short, and **only the six daily tools are announced
    by default**: **2,658 → 807 tok** per request (−70%). The other twelve are not
    gone — new **`hc_tools`** lists them one line each and activates any of them
    **hot**: it registers the tool for real, notifies the client
    (`tools/list_changed`, now correctly declared as a server capability) and runs
    the requested one *in the same call*, so the capability holds even if the client
    ignores the notification. `HIPERCAMPO_TOOLS=all` restores the full announced
    surface. The Python API is unchanged: all 18 functions keep their signatures,
    `hc_tools` is purely additive.
  - New `hipercampo/budget.py`: per-injection budget (`HIPERCAMPO_HOOK_BUDGET`, 350;
    `HIPERCAMPO_IDENTITY_BUDGET`, 500). Memories go in **whole or not at all** —
    the first attempt truncated them, and the very first real injection proved why
    that was wrong: *"Compartir listas: URL …/share?l=<ids> […]"* cut away exactly
    the part that explained why. A halved memory reads as complete and gets answered
    with confidence; an omitted one is visible and recoverable, so what does not fit
    is dropped and the injection **says how many are missing and how to ask for
    them**. Total measured over a 30-turn session: **87k → 26k tokens**.
  - The bill is auditable: `hipercampo log --accion tokens` and a `tokens` field in
    `hc_stats`. It is always an **estimate** and says so — see the correction below.

### Fixed
- **The noise was still getting in, through the door next to the one we closed.**
  `VOLUNTEER_MIN_SIM` guarded the "nobody asked" branch, but the "this is a question"
  branch injected with **no similarity bar at all** — and question detection accepted
  the Spanish interrogatives *without their accent*. Unstressed «que» is among the
  most frequent words in the language, so `"espera que termine la sesión"`, `"creo
  que esto está mal"` and `"lo que pasa es que no compila"` all counted as questions.
  Measured in a real session: **2 of 3 turns injected another project's memory with
  nobody having asked anything**. Question detection now has two confidence levels —
  accented or `¿?` is a real question and answers as before; unaccented gets the same
  bar as volunteering, so it still answers when the memory clearly fits and stays
  quiet when the «que» was just passing through. `"espera que termine…"`: 350 → 0 tok.
- **The token budget did not hold.** The "N memories did not fit" notice is appended
  *after* the budget is spent and was never charged against it: a budget of 40 came
  out at 52 real tokens, **30% over**. A budget that overruns is not a budget. The
  notice is now reserved up front, worst case first so the reservation can never fall
  short. Verified across five ceilings: 40→39, 60→58, 120→64, never above.
- **46 tokens to say nothing.** When no memory fit, the hook still injected a header
  plus "1 more did not fit" — costing as much as a useful memory, carrying no data,
  and leaving the model unable to tell what to ask for. It now stays quiet, which is
  free. (A notice only earns its keep next to something.)
- **An unreadable environment variable took the server down.** `int(os.environ…)` at
  import time turned a typo in `.mcp.json` into a `ValueError` traceback and a server
  that would not start — `budget` is imported by both the MCP server and the policy.
  It now warns on stderr and falls back to the factory value.
- **`main()` could start the server twice.** The `try` wrapped `anyio.run(...)`
  entirely — the whole life of the server, not just building the options — so an I/O
  failure mid-session landed in the `except` and called `mcp.run()`, raising a second
  stdio server over already-consumed input. The `try` now covers only the fragile
  preparation; a failure while serving propagates and kills the process, which is
  what the MCP client knows how to handle.

### Changed
- **The abstention threshold was measured, and it had never been a gate.** The
  ROADMAP asked to calibrate `MIN_RECALL_SCORE`; measuring it (new `scripts/calibrate.py`,
  a sweep of 30 in-domain queries + 30 unrelated ones at N=20/100/500) showed that knob
  is **inert** — moving it 0.03→0.08 changes neither MRR (≤0.002) nor false-recall (none).
  The real lever, `ANSWER_MIN_SCORE`, sat at **0.08 — below the 5th percentile of the
  *unrelated* queries (0.100)**: it let the whole negative distribution through, which is
  where false-recall 1.00 came from. The classes do separate at the median (positives
  0.327 vs strangers 0.160), so it is a placement problem, not an impossible one.
  Re-calibrated to **0.19** (lexical) and **0.17** (semantic): false-recall **1.00 → 0.17**
  (lexical, stable across N) and **~0.10** (semantic), while keeping synonym recall alive —
  the thing that separates hipercampo from BM25. This does cost some paraphrase recall
  (the measured price of the compromise, MRR 0.807 → 0.71 lexical); 0.28 would reach
  false-recall 0.00 but kills synonym entirely, so it was not taken. `RECALL_Z` turned out
  inert at scale (identical rows for z=2.0 and z=3.0 at N=500); it still bites on tiny
  memories, where it was put. A length-normalisation of the activation was built and
  **discarded after measuring it**: it seemed to rescue long memories (a fact buried in 60
  filler words is otherwise unrecoverable, 0/10) but, with false-recall held equal, it lost
  on *both* benchmarks at once — the apparent win was just answering more often. The honest
  fix for a long text is to split it into atomic facts, not to rescale; the finding is left
  documented in the code as a measured limit.
- **The token count is never exact, and now says so.** It was declared exact when
  `tiktoken` was installed. It is not: `cl100k_base` is *OpenAI's* tokenizer and what
  is being measured is what it costs **Claude**, whose tokenizer Anthropic does not
  publish — only their API can be exact. With `tiktoken` the estimate improves; it
  does not become exact. `es_estimacion()` now always returns `True`, and a new
  `metodo()` states what the count was made with. Claiming a precision we do not have
  is precisely what this project does not do.
- **It interrupted when nobody had asked.** Measured: "arregla el bug del botón"
  injected 645 tokens of unrelated project context. Two candidate fixes were tested
  and **both failed**: raising the score threshold would have killed legitimate
  recalls first (the noise scored 0.167, above a real question's 0.140), and
  z-contrast was worse still ("gracias, buen trabajo" scored the highest z of all).
  What separates cleanly is the **direct activation** — similarity alone, before
  propagation, strength and confidence are mixed in. `recall` now returns it as
  `sim` on every hit, and volunteering requires clearing a stricter bar than
  answering does: if nobody asked, staying quiet is free and being wrong costs the
  user hundreds of tokens. Waste in the measured session: 1/6 turns → 0/6, average
  244 → 89 tok/turn, with retrieval quality unchanged (MRR 0.807).

### Fixed
- **Accents arrived broken through the hook.** `json.load(sys.stdin)` decodes with
  the locale encoding — cp1252 on Windows — while Claude Code always sends UTF-8,
  so «¿añadelo?» became «Â¿aÃ±adelo?» *and was stored and logged that way*. The hook
  now reads bytes and decodes UTF-8 explicitly.

### Added
- **Physical purge: the deliberate counterpart to forgetting.** `hc_forget` and sleep
  only *dormant* a memory — reversible on purpose, it can resurface. That is memory, not
  erasure, and for a secret that should never have been stored (or a right-to-erasure
  request, or very old dormant clutter) it is not enough. New `hipercampo purge --ids …`
  / `--older-than DAYS` deletes for real: a **secure delete** (SQLite overwrites the freed
  content instead of leaving the text legible in free pages) followed by `VACUUM` to
  return the space to disk. It is irreversible and asks for confirmation first. `hc_unlearn`
  now also secure-deletes the working-identity it removes. `tests/test_purge.py` proves the
  hard part: after a purge the secret's bytes are **gone from the `.db` file**, not just
  unlinked from the table. SECURITY.md corrected — it previously claimed `hc_forget`
  deletes rows; it does not, and conflating the two is exactly the kind of false assurance
  this project avoids.
- **A much more detailed decision log.** `recall` now records how many memories were
  scanned, the best score, which ids won, which linked projects were consulted and
  the elapsed ms; an abstention records the threshold and the noise it was measured
  against (`mejor=0.061 · umbral=0.118 · ruido=0.043±0.037`); `remember` records what
  it resembled, with what similarity, and how many associations it created.
  A log that says "abstained" without saying *against what* explains nothing.
- **`hipercampo log` grew up**: `-f/--follow` (live), `-g/--grep` (accent- and
  case-insensitive — searching `abstencion` finds `abstención`), `-a/--accion`,
  `--hoy`, `--errores`, `--ruta`, and `-n 0` for everything. With no matches it
  lists which actions exist in the log.

### Added — working identity (the agent's own memory)
- **`hc_learn` / `hc_identity` / `hc_unlearn`.** Until now hipercampo stored memory
  *of the world* — facts, projects, gotchas. It did not store what psychology calls
  procedural and self memory: **what was learned about how to work**. Rules the user
  confirmed, lessons from mistakes, decisions already made and why, preferences.
  All of that died when the session closed, so the next one started from zero and
  tripped over the same stone.
- Lives in a reserved context (`__self__`) that is readable from **every** project
  (identity belongs to the agent, not to a project), is only written on purpose,
  and is **protected from active forgetting** — a lesson learned does not expire
  through disuse. Repeating a rule reinforces it instead of duplicating it: a rule
  repeated is a rule confirmed.
- **`SessionStart` hook**: at the start of a session there is no question to answer,
  so what it injects is *who you are when you work*. Also `hipercampo identity`.
- New suite `tests/test_identity.py` (9) — **29 suites**.

### Fixed
- **The identity leaked in through the linked-contexts door.** With
  `HIPERCAMPO_LINKED="*"` the wildcard enumerated *every* namespace in the file,
  `__self__` included, so working-identity entries surfaced in ordinary `recall`
  mixed with memories of the world. The isolation test only covered the direct
  path, not the linked one. `*` now means "all my projects", never "everything in
  the file", and `__self__` is refused even when named explicitly.
  Caught in production, by the hook, one minute after shipping it.
- `Hipercampo.close()` now closes the identity store too. Without it every hook
  invocation leaked a file handle (and on Windows locked the file).

### Fixed
- **`restore()` could destroy your live memory silently.** It overwrote the
  database with no copy of what it replaced, and without checking the source was
  even a valid memory. Now it verifies the copy first (`quick_check` + readable
  schema) and saves what it is about to overwrite to `<db>.antes-de-restaurar`.
  Restoring the wrong file is an easy mistake and an expensive one to notice late.
- A read-only database **could not be opened at all** (the constructor always wrote
  the schema), and `recall` crashed on one because it reinforces what it retrieves.
  Reinforcement is now best-effort: reading never fails for being unable to write.

### Added
- **Failure simulations** (`tests/test_failures.py`): read-only database, full
  disk at the exact moment of the write, and the process killed mid-write and
  mid-sleep in real subprocesses. Verified: it warns without lying, never
  corrupts, and a killed sleep does not claim to have slept.
- **Coverage gate in CI** (78% floor; currently 81%). New suites for the code that
  had none: `test_backup.py` (6), `test_cli.py` (8, the hook contract),
  `test_audit.py` (6, the decision log) — **28 suites**.

## [0.1.0a5] — 2026-07-22

### Added
- **Cross-project memory (linked contexts, read-only)**: `linked=` /
  `HIPERCAMPO_LINKED` ("proj1,proj2" or `*`). recall/muse/dream also read the
  linked projects and tag foreign results with `"project"`; every write, reinforce,
  update, consolidation and forgetting stays in the own project, and a non-linked
  project remains invisible. New suite `tests/test_linked.py` (8 tests) — 23 suites.

## [0.1.0a4] — 2026-07-22

Hardening release. **No new cognitive features** — this one makes what exists
predictable. Closes the four blockers raised in external review.

### Fixed
- **Link state machine.** The UPSERT only touched `weight`, so a dream hypothesis
  could overwrite the `type`/`status` of confirmed evidence, and `set_link_status`
  could reject *any* link between two memories — including a lexical one. Now a
  strict precedence decides (observed evidence > rejected > confirmed hypothesis >
  proposal): a real observation can **promote** an old rejected hypothesis, but
  re-proposing something already rejected neither resurrects nor reinforces it.
  `set_link_status` only ever moves `dream/proposed → confirmed | rejected`,
  returns the affected row count, and `hc_accept_bridge` / `hc_reject_bridge`
  now **report an error** instead of claiming success for a hypothesis that
  doesn't exist.
- **Retries are no longer blind.** `@resiliente` retried *any* `sqlite3.Error`,
  which could duplicate a write that had actually committed. Only transient
  failures (dropped connection, lock) are retried; corruption, read-only database,
  full disk or a broken schema are reported without retrying (`"reintentado": false`).
- **`hc_health` write check was a false positive.** It tested directory permissions
  (`os.access`), which sees neither a full disk nor a read-only `.db`. It now does a
  **real write** inside a `SAVEPOINT` and rolls it back. Default check is
  `quick_check` (cheap as the memory grows); `integrity_check` on demand via
  `hipercampo doctor --full` or `hc_health(full=True)`.
- **Autosleep could lie.** It reset the write counter and stamped the sleep time
  *before* knowing whether consolidate/forget/dream succeeded, and swallowed errors.
  Now the counter resets **only on success**, and `last_sleep_attempt`,
  `last_sleep_success` and `last_sleep_error` are recorded and surfaced by `hc_health`.
- Backup connection was left open (`with sqlite3.connect(...)` commits, it doesn't
  close) — a real file-handle leak on Windows.

### Added
- **Versioned migrations** (`PRAGMA user_version`, `SCHEMA_VERSION = 5`): five
  explicit, idempotent, transactional steps instead of ad-hoc column sniffing.
  A **backup is taken before touching the schema** (`<db>.bak-v<n>`), and an
  interrupted migration can be resumed — already-applied steps are no-ops.
  Migration 006 rewrites rows predating an `ALTER TABLE ADD COLUMN ... NOT NULL`:
  SQLite serves them the default on read, but the on-disk record lacks the column
  and some versions fail `integrity_check` with "NULL value in memories.confidence".
  Found by CI on Linux — it never reproduced on the development machine.
- `hipercampo doctor` now reports schema version and health.
- New suite `tests/test_estados.py` (13 tests) + 4 migration tests — **21 suites**.
- **CI now runs on Windows and macOS**, not just Linux: hipercampo is a local app.
  That alone caught three bugs that never reproduced on the dev machine.
- **`hipercampo servers` / `hipercampo restart`**: an MCP server is a long-lived
  process that loaded its code at startup, so after an upgrade it keeps serving the
  old version and nothing looks wrong. These list the live servers with their start
  time and terminate them; the MCP client relaunches them on next use, with the new
  code. No dependencies (psutil if present, system tools otherwise).


### Added
- **`hc_health`** — is the memory sound? Checks file integrity (`PRAGMA
  integrity_check`), schema, readability and write permission.
- **Self-recovery**: every public operation is wrapped in `@resiliente`. If SQLite
  fails it **logs the error, reconnects and retries once**; if it still fails it
  returns a readable error (`{"error": ..., "sugerencia": "run hipercampo doctor"}`)
  instead of crashing the MCP server.
- New suite `tests/test_resilience.py` (5 tests) — 20 suites in total.

### Changed
- `tests/helpers.py`: shared `memoria`/`limpiar`/`ejecutar` — 15 of 19 test files
  were duplicating their own open/clean logic.
- `Store.matrix()` replaces four repeated `stack_hvs([...])` call sites.
- `hipercampo hook` now strips IDE-injected blocks (`<ide_opened_file>`,
  `<system-reminder>`) before deciding: they are not the user's words.

## [0.1.0a3] — 2026-07-22

### Added
- **Typed, staged links**: associations now carry `type` (lexical | update |
  consolidation | dream) and `status` (proposed | confirmed | rejected).
- **`hc_dream` proposes, it doesn't assert**: `dry_run=True` by default; hypotheses
  are stored as `proposed` and **never propagate** in recall/muse until confirmed with
  `hc_accept_bridge` (or discarded with `hc_reject_bridge`). Imagination no longer
  contaminates evidence.
- **Creative-zone scoring**: bridges are ranked by `creative_fit` (peak at
  `DREAM_IDEAL`, zero outside the band) × common-path strength × confidence — the most
  dissimilar pair no longer wins by being absurd.
- Structured facts now cast a **textual shadow** into the living memory (`fact_id`),
  so they take part in recall/muse/forgetting; `ask_role` ignores forgotten facts.
- Release pipeline **validates the artifact before publishing**: `twine check`,
  tag/version match, clean-env wheel install, import, and MCP handshake.

### Fixed
- **Critical**: opening a database created by an older version crashed
  (`no such column: namespace`) because indexes were created before the migration.
  Now: tables → migration → indexes. Regression test included.
- `__version__` now comes from installed metadata (no more drift with PyPI).
- `MAX_MEMORIES` counts **physical** rows (dormant included) and prunes dormant
  low-value first; `stats()` reports `total` (current) and `total_fisico` (on disk).

## [0.1.0a2] — 2026-07-22
First release published to PyPI (trusted publishing + attestations). Adds dormant
memory (forgetting archives instead of deleting), `hc_muse` creative recall,
`hc_dream`, compositional role tools (`hc_remember_fact` / `hc_ask_role`) and the
baseline comparison against BM25 / embeddings.

## [0.1.0a1] — 2026-07-22

First public alpha. Local-first, single-user memory for Claude via MCP.

### Added
- **Memory cycle**: surprise-gated writing (double veto: redundant + predictable via
  an in-house incremental LM / MDL, with an *adaptive* threshold), spreading-activation
  recall with **abstention**, sleep **consolidation** (structural, optional summarizer),
  and **active forgetting** driven by a transparent retention value.
- **Four separated axes**: novelty, importance, reliability (`confidence`), utility.
- **Fact updates** (`hc_update`): safe supersession by id or minimum similarity.
- **Compositional roles** (`hc_remember_fact` / `hc_ask_role`): store subject-predicate-
  object facts and query by role via VSA unbinding (distinguishes a fact from its reverse).
- **Contexts**: namespace isolation (reads, id-writes and links), enforced in depth.
- **Reliability**: SQLite WAL + `busy_timeout`, reentrant transactions, input validation.
- **Performance**: vectorized similarity (native popcount) — ~5× faster scans.
- **Safeguards**: secret-detection warnings, injection flagging of recalled memories,
  optional secret **redaction** (`HIPERCAMPO_REDACT_SECRETS`) and per-context memory
  **cap** (`HIPERCAMPO_MAX_MEMORIES`).
- **Optional semantic hook** (SimHash bridge over sentence-transformers).
- Docs (EN/ES), SECURITY, ATTRIBUTION, ROADMAP; 16 test suites + CI (Python 3.11–3.13)
  running tests, benchmarks and a baseline comparison (BM25 / embeddings).

### Added (post-tag, unreleased)
- **Dormant memory & creative recall**: forgetting now *archives* memories as
  `dormant` (not deleted, like the human mind); `hc_muse` performs serendipitous
  recall — favoring indirect associations and resurfacing dormant memories to tie
  ideas together (insight/brainstorming).

### Known limits (declared, not hidden)
- Retrieval is linear (no ANN index): fine for hundreds–thousands of memories.
- Surprise counters are not fully persisted (rebuilt from stored memories on start).
- Benchmarks are small/synthetic — a signal, not proof at scale.
- Local, single-user scope: no auth/encryption/multi-user isolation.

[0.1.0a1]: https://github.com/armandojaleo/hipercampo/releases/tag/v0.1.0-alpha
