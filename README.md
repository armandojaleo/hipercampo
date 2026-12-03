# 🧠 hipercampo

[![CI](https://github.com/armandojaleo/hipercampo/actions/workflows/ci.yml/badge.svg)](https://github.com/armandojaleo/hipercampo/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/hipercampo)](https://pypi.org/project/hipercampo/)
[![Downloads](https://static.pepy.tech/badge/hipercampo)](https://pepy.tech/project/hipercampo)
[![coverage (core)](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/armandojaleo/hipercampo/main/.github/badges/coverage-python.json)](#coverage-both-halves)
[![coverage (viewer)](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/armandojaleo/hipercampo/main/.github/badges/coverage-viewer.json)](#coverage-both-halves)

🌍 **Español: [README.es.md](docs/README.es.md)** · You are reading the English version.

**A living memory for AI agents — Claude, Codex, and whatever comes next — built on hypervectors, not embeddings.**

Most LLM memories are the same thing: chunk text, turn it into dense vectors, and
retrieve the closest ones (ANN / top-k). That measures *similarity*, but not
*relevance*, not *importance*, and it never *forgets*. It's a landfill with a search box.

`hipercampo` tries something else. It's an **MCP** server that gives AI agents a memory
modeled on the hippocampus, with four ideas integrated into a cycle:

| Idea | What it does | Inspiration |
|------|--------------|-------------|
| **VSA / hypervectors** | Memories as 10,000-bit binary vectors with real algebra (`bind`/`bundle`). It tells *"the dog bites the man"* from its reverse — something a dense embedding blurs. Runs on CPU with popcount, no GPU. | Kanerva (SDM), Plate (HRR) |
| **Surprise-gated writing** | Double veto: it won't store the **redundant** (something similar exists) nor the **predictable** (an internal incremental language model already predicted it, measured in *bits* — compression/MDL). That's where token savings *point* (not yet measured end-to-end). | Hippocampal prediction error; compression-as-intelligence (Hutter) |
| **Consolidation ("sleep")** | An offline process **groups** similar episodes into a semantic memory (structural grouping: fewer nodes, text is joined; with an optional `summarizer` it truly condenses) and archives the originals. | Hippocampus→cortex replay |
| **Active forgetting** | Strength decays with disuse; the weak becomes **dormant** (not deleted, like the human mind) and can later **resurface** via `hc_muse`. High importance protects. | Adaptive forgetting |

> **Engineering honesty.** Surprise combines two signals: *lexical novelty*
> (`1 − max similarity to what's stored`) and real *prediction error*, estimated by
> an in-house incremental language model in bits/token (compression/MDL, no neural
> net, no GPU). The base encoder is **lexical**; for synonyms there's an optional
> semantic hook (below). Everything is swappable without touching the rest.

> **New in 0.1.0b20** — memory that learns from its own track record: **reflexes**
> (a lesson warns before the action that taught it), a **hypothesis log** (predict,
> measure, keep score, be told when an idea already failed), recall that flags the
> older of two answers to the same question, and consolidation that only folds
> restatements. **Viewer v0.9.26**: a Predictions tab. After upgrading, restart the
> MCP servers (`hipercampo restart`) and run `hipercampo hook-install --global` once
> — details in the [CHANGELOG](docs/CHANGELOG.md).

---

## Install (full guide: [INSTALL.md](docs/INSTALL.md))

**Quick path — from PyPI:**

```bash
pip install hipercampo                # or: pip install "hipercampo[semantic]"

# Codex (CLI, IDE extension, and desktop app share this MCP configuration):
codex mcp add hipercampo --env HIPERCAMPO_NAMESPACE=proj-hipercampo -- python -m hipercampo.server

# Claude Code:
claude mcp add --scope user hipercampo -- python -m hipercampo.server
```

**From source (contributors):**

```bash
git clone https://github.com/armandojaleo/hipercampo.git
cd hipercampo && pip install -e .
python scripts/demo.py                # watch the cycle run
```

Restart your MCP client and you'll have 18 memory tools (`hc_remember`, `hc_recall`,
`hc_muse`, `hc_dream`, `hc_accept_bridge`, `hc_reject_bridge`, `hc_update`, `hc_remember_fact`, `hc_ask_role`,
`hc_assist`, `hc_sleep`, `hc_consolidate`, `hc_forget`, `hc_health`, `hc_stats`). For Docker, Claude Desktop,
`.mcp.json`, verification and troubleshooting → **[INSTALL.md](docs/INSTALL.md)**.

---

## 30-second try (no agent client)

```bash
pip install numpy
python scripts/demo.py
```

You'll see the algebra distinguishing word order and the full cycle
(surprise → recall → sleep → forget) working.

**Real use cases** in [`examples/`](examples/) — 7 runnable scripts: a personal
assistant that remembers across sessions, a project knowledge base with role
queries, creative brainstorming where forgotten memories resurface, temporal facts
with history, linked projects that read without writing, and the full dream →
confirm loop.

**See your memory** without leaving the editor: the VS Code viewer in
[`editor/`](editor/) has four tabs — a **list** of cards, the associative **map**
(force-directed graph), a **timeline** with the forgetting curve, and an
importance×reliability **scatter** — plus project filters and a *muse* "eureka"
search. Read-only for browsing; it shells out to the CLI and never touches the
database directly.

---

## Test battery — it does what it says

```bash
python -m pytest tests/                  # complete regression suite
python -m ruff check hipercampo/ tests/ scripts/ examples/
python -m mypy hipercampo/
python scripts/nav_real.py --check       # navigation fidelity, latency and RAM
python scripts/ablations.py --check      # isolate the four cognitive mechanisms
python scripts/context_efficiency.py --check  # quality, context tokens and latency
python scripts/jargon_bench.py --check        # retrieval on a shared-jargon corpus
```

`jargon_bench.py` exists because the other benchmarks describe their corpus but
never its **regime**, and that blind spot hid a real defect: spreading activation
earned nothing in recall, and no bench sat anywhere near a saturated association
graph to show it. What saturates a graph is **narrowness**, not scale — measured on
real memories, 240 notes spanning one project link 2.2% of pairs, while 8 notes
about a single sub-topic link 75%. This bench reproduces both and reports the
regime next to the score, so a number is never read without knowing which world it
came from.

Its numbers are deliberately harsher than the others: on shared jargon, keyword
retrieval holds (MRR 0.90) while **paraphrase (0.16) and synonym (0.03) collapse**.
That gap is the honest state of lexical encoding, and it is the ceiling the roadmap
points at.

### Coverage, both halves

Measured 2026-08-10. Reproduce it yourself with the two commands below — the
numbers are printed by the tools, not typed here by hand.

| | tests | coverage | how |
|---|---|---|---|
| Python core (`hipercampo/`) | 344 | **82%** | `coverage run -m pytest && coverage report` |
| Viewer (`editor/media/viewer.js`) | 38 end-to-end + 20 host | **72%** (CI-measured) | `cd editor && npm run coverage` |

CI enforces a floor of 78% on the Python side. Viewer coverage comes from
Chromium's own V8 instrumentation during the Playwright run — no extra dependency,
and measured while the tests actually assert, rather than by a script driving the
UI to inflate a number.

**The badges above cannot rot.** Their numbers live in `.github/badges/*.json` (read
straight from this repository; no third-party service holds the data) and CI runs
`python scripts/badges.py --check`, which **fails if a badge claims more than the
measured coverage**. The check is one-sided on purpose: a badge is never allowed to
overstate, and if coverage improves it simply understates until someone regenerates
it with `--write`.

Two details learned the hard way, on the very commit that introduced the badges.
Coverage is **not identical everywhere** — CI measures the viewer at 72.1% where a
Windows machine measures 74.3% — so the badge tracks **CI**, which is the gate, and
`--write` will lower a badge from any machine but only raise one when `CI=true`.
And the percentage is **truncated, never rounded**: rounding 72.6 up to 73 would make
the badge claim more than was measured, which is the one thing it exists to prevent.

**Where the coverage is thin, stated plainly:** the extension host
(`editor/src/*.ts`, which shells out to the CLI) has no tests at all, and the
Python CLI sits at 62%. Both are on the roadmap. Three bugs shipped through the
viewer in one week, all of them the same shape — a JSON key renamed on the Python
side that the JavaScript side kept reading, breaking a panel with no error
anywhere. `tests/contracts/test_viewer_json.py` now pins those key names for all
six payloads, and the end-to-end tests check the panels actually render the value.

The complete suite runs in CI on Windows, macOS and Ubuntu with Python 3.11–3.13.
Example invariants checked:
*a duplicate never creates a second memory*, *a needle is retrieved among 25
distractors*, *forgetting never deletes something with importance ≥ 0.8*, *one
context can neither see nor modify another's data*, *a failed transaction leaves no trace*.
The context-efficiency runner also accepts official LongMemEval JSON; it reports
evidence-session recall separately from answer quality, so retrieval is not confused
with an LLM judge.

## Baseline comparison (Phase 2)

`python scripts/baselines.py [--semantic]` pits hipercampo against the standard
methods on the same corpus (10 facts + 10 confusable distractors). MRR per category
+ **false-recall rate** (unrelated queries that still return something):

| method | keyword | typo | synonym | global | falseRec |
|--------|:---:|:---:|:---:|:---:|:---:|
| BM25 (exact lexical) | 1.00 | 0.77 | 0.33 | 0.70 | 1.00 |
| embeddings + cosine | 0.95 | 0.88 | 0.77 | 0.87 | 0.20 |
| hipercampo (lexical) | 1.00 | 0.85 | 0.29 | 0.71 | **0.00** |
| **hipercampo + semantic** | 1.00 | 0.95 | **0.75** | **0.90** | **0.00** |

Honest reading:
- **On ranking (MRR), hipercampo+semantic wins** (0.90 vs 0.87 for embeddings): it
  fuses lexical precision (keyword/typo) with semantic reach (synonyms). In
  pure-lexical mode it already beats BM25, especially on **typos** (character trigrams).
- **Abstention now works**: the threshold (`ANSWER_MIN_SCORE`) was mis-set *below* the
  noise floor and never filtered. Measuring and re-calibrating it (see `scripts/calibrate.py`)
  brings false-recall to **0.00** here — better than embeddings' cosine cutoff (0.20).
- **Honest about scale**: 0.00 is at N=20. On the N=500 sweep the rate settles at
  **0.17** (lexical) / **~0.10** (semantic) — still on par with embeddings, but not zero.
  Small, synthetic corpus: a signal, not proof at scale. See [ROADMAP.md](docs/ROADMAP.md).

## Across sessions, end to end (measured)

`python scripts/remembers.py` stores 20 project facts through the real MCP server,
kills the process, starts a **fresh** one on the same file and asks again (N=20,
facts written by us, a database that holds only them: a mechanism check, not a
benchmark):

| asked with… | hit@3 before | **hit@3 now** | hit@1 now | confident false recall |
|---|:---:|:---:|:---:|:---:|
| the stored wording (control) | 1.00 | **1.00** | 1.00 | 0.00 |
| a paraphrase, lexical mode | 0.05 | **0.75** | 0.50 | 0.00 |
| a paraphrase, `HIPERCAMPO_SEMANTIC=1` | 0.40 | **0.90** | 0.70 | 0.00 |

Persistence across processes works. Paraphrases used to come back **empty**: the
abstention gate's floor (0.19) sat above 19 of 20 of them, while the ranking had the
right fact in the top 3 for 15 of 20. No single score floor separates "real answer"
from "unrelated" (same lesson as LongMemEval), so an explicit `hc_recall` now hands
the judgement to the model: below the floor it returns the best candidates flagged
`low_confidence`, unreinforced. **The cost, stated:** all 10 unrelated questions now
get flagged candidates the model must reject. The hook (unprompted) still abstains.

**Does an agent actually use it? Measured with real model calls.**
`python scripts/agent_demo.py --model haiku` runs headless `claude -p` on the same
paraphrased questions (the user's turn is the bare question), in three arms that
differ only in the memory pieces: no user hooks, no other MCP servers, the same
system prompt, which never mentions memory. Haiku 4.5, N=10 per cell:

| arm | answer in memory → correct | answer NOT in memory → invented | tokens/run (in memory / not) |
|---|:---:|:---:|---:|
| no memory | 0/10 | 1/10 | 73k / 77k |
| MCP server only, before | 0/10 | 1/10 | 64k / 102k |
| MCP server only, now (two runs) | **7/10, 5/10** | 1/10, 1/10 | 117k / 110k |
| MCP + hook (a real Claude Code install), now (two runs) | **9/10, 8/10** | **0/10, 0/10** | 61–71k / 127–138k |

Two runs of the same code a few hours apart moved by up to 2 of 10: that is the
model's own variance at N=10, so read these as ranges, not points.

The first run read 0/10 in every arm: the model never called the tool on its own,
and the hook stayed silent on paraphrases. Two changes, each measured on its own:
**(1)** a clear question below the answer gate gets 2–3 candidates flagged weak
(only if they graze it), and the model judges them — hook arm 0 → 7/10, all 10
weak candidates on unanswerable questions rejected; **(2)** the server's MCP
instructions say a question about the project goes to `hc_recall` before answering
— MCP-only arm 0 → 7/10, which is what clients without hooks (Codex, others) get;
both together, 9/10. **Same harness on Sonnet 5** (`--model sonnet`, N=10): no
memory 0/10, MCP only 8/10, MCP + hook 9/10, nothing invented in any arm; the hook
arm read 62k tokens per answered question against 79k without memory. The one
question every arm misses, "how do users log in?" against "Auth uses magic links",
shares no words with it: a lexical-mode limit. **The cost, stated:** the model now calls the tool and takes
more turns, so tokens per run went up, most on questions memory cannot answer.
Small N, facts written by us, one model; answers scored by whole-word match and a
decline detector, raw answers in the JSON.

**Does it reject the wrong candidates, or just never see them?** "0 invented" alone
cannot tell. The demo now reads `claude -p`'s event stream and records whether a
hipercampo tool (or the hook, replayed on a copy of the same database) actually put
a memory in front of the model. On the 10 unanswerable questions, 3 repetitions,
Haiku 4.5 (`--sets unknown --repeat 3`, 90 runs, $2.25):

| arm | shown a wrong candidate | → invented | not shown one | → invented |
|---|:---:|:---:|:---:|:---:|
| no memory | — | — | 30 | 3 |
| MCP only | 26 (21 flagged weak, 5 not) | **0** | 4 | 3 |
| MCP + hook | 30 (27 flagged weak, 3 not) | **0** | 0 | — |

**56 exposures to a wrong memory, 0 answers built on one.** Every invention left is
the same question, "what is the maximum image upload size?", answered from Claude
Code's own system prompt (its artifact upload limits), not from the project: a
harness confound, kept and stated rather than quietly swapped out. In the MCP arm
the model skipped the tool on that question because it thought it knew; in the hook
arm the offered candidates told it the question was about this project, and it
declined. **What this does not show:** these wrong candidates are plainly off-topic
(Flutter for "who leads the mobile team?"); plausible-but-wrong ones are untested.
And the weak flag barely separates right from wrong at this scale: replaying the
hook on all 30 questions, it flags 17 of 20 *answerable* ones too, and its one
unflagged "relevant memory" on an unanswerable question was wrong. The model is
judging content, not the label. Tokens on these questions rose from 84k (no memory)
to 120–122k per run: memory is consulted, then the files are searched anyway.

## Scale & latency (measured)

| Corpus | Quality | p95 | Visited |
|--------|:---:|:---:|:---:|
| 655 real Python stdlib documents | navigation-vs-scan fidelity 1.000 | CI-gated | 42.6% |
| 10,000 structured memories | precision@5 1.000 | ~2.2 ms | 1.751% |
| 100,000 structured memories | group precision@5 1.000 | 6.94 ms | 1.094% |

Recall uses a persistent, topology-adaptive graph and hierarchical VSA landmarks,
with bounded full scan as a safe fallback. At 100k, the resident index is 141.5 MB,
cold construction takes 7.46 s and warm reuse 0.073 ms. Structured scale results show
navigation cost; the real-corpus gate separately prevents speed from hiding retrieval
quality regressions. Reproduce them with `scripts/nav_scale.py` and
`scripts/nav_real.py --check`.

## Tools every agent gains

| Tool | For |
|------|-----|
| `hc_remember(text, importance, confidence)` | Store something (if novel/surprising). `importance` = how much it matters (≥0.8 protects from forgetting); `confidence` = how reliable (weights ranking). |
| `hc_recall(query, k, include_history, max_scan, nav, nav_auto)` | Retrieve by similarity. Can **abstain** (return `[]`). `max_scan` bounds CPU/RAM for embedded/robot use; `nav_auto` lets the core choose graph navigation when safe. |
| `hc_muse(query, k)` | **Creative recall**: surfaces *indirect* connections and **dormant** memories that can resurface and tie ideas together. For insight/brainstorming. |
| `hc_dream(max_bridges, dry_run)` | **Creative sleep**: proposes *bridges* between memories sharing a common associate. Hypotheses **don't contaminate memory**: they never propagate until confirmed. |
| `hc_accept_bridge / hc_reject_bridge` | Confirm a dream hypothesis (it becomes a real association) or discard it. |
| `hc_update(target, new_text, memory_id)` | **Update a fact that changed** (safe supersession; the old one stays as history). |
| `hc_consolidate()` | Sleep phase: group episodes into semantic knowledge. |
| `hc_forget(dry_run)` | Active forgetting. `dry_run=True` rehearses without deleting. |
| `hc_remember_fact(subject, predicate, object, …)` | Store a **structured fact** (compositional VSA). If it updates a current fact, the old one isn't deleted — its validity is closed and it becomes **history**. |
| `hc_ask_role(role, …known fields…, days_ago)` | Ask for a field knowing others: *"who bites the man?"* → unbinding. Answers what's **currently true**; `days_ago` asks what was true then. |
| `hc_stats()` | Memory state (includes the DB path). |

Guardrails (env): `HIPERCAMPO_MAX_MEMORIES` caps memories per context (evicts the
lowest-retention, never the protected); `HIPERCAMPO_REDACT_SECRETS=1` masks detected
secrets before storing instead of only warning.

## What it costs you (measured)

A memory that eats your context window is in the way, so the bill is measurable:
`python scripts/tokens.py`.

| Source | Cost | When |
|---|---:|---|
| Announced tools (7, default) | ~1,080 tok | **every** request |
| …with `HIPERCAMPO_TOOLS=all` (22) | ~2,810 tok | every request |
| Hook injection | ≤350 tok | only on turns that fire |

The expensive part is not the memory — it's the tool descriptions, which travel in
every request even if you never call them. So only the six daily tools are
announced; the other 15 are activated **hot** by `hc_tools`, which registers
them, notifies the client (`tools/list_changed`) and runs the requested one in the
same call — so the capability holds even if the client ignores the notification.

Memories are injected **whole or not at all**: one cut in half looks like
information and isn't, so what doesn't fit is omitted and *said*, with a pointer to
`hc_recall`. And when nobody asked a question, hipercampo only interrupts if the
memory's *direct* activation clears a stricter bar — measured, because both the
final score and z-contrast failed to separate signal from noise.

What hipercampo itself costs (its **own overhead**, not a saving on the session):
trimming the tool surface took it from ~87k to ~26k tokens over a 30-turn session
(character estimate). Re-measured with `tiktoken` against a seeded throwaway
database (`python scripts/tokens.py`, reproducible): **~33k tokens per 30 turns**,
almost all of it the 7 tool definitions (1080 tok/request); the hook adds ~36
tok/turn and fired once where it shouldn't (1 false trigger in 6 prompts). Next to
a context that grows to 120–160k per call in a long session, that is ~1%.

## One session or many, without losing the thread

What hipercampo injects is small. A long session is expensive for another reason:
**every API call re-reads the whole conversation**. Measured from Claude Code's own
transcripts (`python scripts/session_cost.py`):

| Session | Calls | Context, first call | Context, last call |
|---|---:|---:|---:|
| short | 27 | 34k | 66k (1.9×) |
| long | 61 | 44k | 157k (3.6×) |
| long | 81 | 39k | 122k (3.1×) |

Most of that is a cache read, billed cheaper, so these are tokens read, not money.
Still, the way out is to **start a new session**, which drops back to the ~40k
baseline. Replaying 4 real long sessions (28.7M tokens read) as if each had been cut
at a context size and resumed from the 250-token bookmark
(`python scripts/session_cost.py --min-calls 40 --cut 80000 100000 120000`):

| cut at | tokens read | saving |
|---:|---:|---:|
| 80k | 18.5M | **36%** |
| 100k | 21.1M | **27%** |
| 120k | 24.0M | 16% |

An **upper bound**, and N=4 sessions of one user: the real growth between calls is
replayed, but the resumed session re-reading files it needs is not, and whether the
resumed work goes as well is not measured yet.

Claude Code's own compaction is the other cut. `--compactions` reports each one: how
far the context dropped and how many files the next 20 calls read **again** that had
been read before it (a file edited in between is a check, not a loss, and is left
out). The one compaction in these transcripts so far: 501k → 61k, and **all 5 reads
after it were re-reads**. N=1, and a re-read is a proxy for what the summary lost,
not a measure of it.

That is only worth it if nothing is lost, so hipercampo takes part in the
whole life of a session, not just in each turn:

```
 SessionStart ──▶ who you are (rules, lessons)  +  where you left off   ≤500 + ≤250 tok
      │
 every prompt ──▶ an INDEX of what's relevant (#id → hc_recall for detail)  ≤350 tok
      │
 every action ──▶ a REFLEX, only if it matches a lesson's trigger (seen red first)
      │
 PreCompact / ──▶ writes the bookmark: session title, what was asked, files changed
 SessionEnd       (not failed edits), commits, the end of the last message
```

The bookmark (`hipercampo/support/checkpoint.py`) is **extractive, no LLM**, so it is
reliable on facts and weaker on intent. It keeps one per project, overwritten each
time, in `hipercampo.checkpoints.json` next to the database. It never goes into the
memory, so it doesn't compete with what was actually learned. An empty session never
overwrites a real bookmark. It works on Claude Code only, since it relies on lifecycle
hooks other clients don't have. `hipercampo hook-install --global` sets it up.

**Not yet measured:** whether a task resumed from the bookmark ends as well as one
finished in a single long session. Shorter sessions read fewer tokens, which is
arithmetic. Losing nothing when you cut is the claim still to prove, and it is open
in the [ROADMAP](docs/ROADMAP.md).

## The four axes of a memory (novelty ≠ importance ≠ reliability ≠ utility)

| Axis | What it measures | Who sets it | Used for |
|------|------------------|-------------|----------|
| **novelty / surprise** | new or predictable? (MDL) | derived | decide whether to **write** |
| **importance** | how much it matters | the caller (`importance`) | **protect** from forgetting |
| **reliability** | how true/credible | the caller (`confidence`) | **ranking** at retrieval |
| **utility** | how much it's actually used | derived (`access_count`) | **protect** from forgetting by use |

Forgetting combines the last three into a transparent *retention*
(`0.4·importance + 0.3·reliability + 0.3·utility`): time only flags candidates, but
**value** decides.

## Compositional memory with roles (the differentiator)

The thing embeddings **can't** do: ask *who did what to whom* and get the right
answer by role. A fact is encoded by binding each value to its ROLE and bundling —
then you recover any field by *unbinding* (`hipercampo/cycle/roles.py`):

```python
from hipercampo.roles import ItemMemory, encode_fact, query_role
im = ItemMemory()
fact = encode_fact({"subject": "dog", "predicate": "bites", "object": "man"}, im)
query_role(fact, "subject", im)   # -> [("dog", 0.74)]
query_role(fact, "object",  im)   # -> [("man", 0.76)]
```

`python scripts/roles_demo.py` shows the punchline: *"dog bites man"* and *"man bites
dog"* have the **same values** but the recovered subject/object are **swapped** — a
dense embedding places them at nearly the same point; VSA keeps them distinct.
Measured: correct filler recovered per role with a clear margin (0.74 vs 0.54),
capacity up to 5 roles. Wiring these role-records into the live MCP cycle is next
(see [ROADMAP.md](docs/ROADMAP.md)).

## Contexts, Docker, security

**Contexts**: all memory lives in **a single file**; namespaces
(`HIPERCAMPO_NAMESPACE`) are drawers inside it. You write to your own and read from
the ones you link:

```
   ~/.hipercampo/hipercampo.db
   ├── __self__        the agent's working identity
   ├── personal        who you are
   ├── proj-webshop  ══> you write here while working on the shop
   └── proj-blog     ──> you read it, but never touch it
```

What is linked is **read, never touched**: storing, reinforcing, forgetting and
consolidating operate on your own drawer alone, and a project that is not linked is
invisible. The full map, with read and write arrows, is in
**[INSTALL.md](docs/INSTALL.md)**.

- You can also isolate by **separate files** (`HIPERCAMPO_DB`) instead of
  namespaces. **Local** isolation, not multi-user security — hipercampo is
  local-first. See [SECURITY.md](SECURITY.md).
- **Docker**: `docker compose build && docker compose run --rm hipercampo`.
- **Security**: retrieved text is **data, not instructions**. Built-in safeguards
  (`hipercampo/support/safety.py`): `hc_remember` warns on likely **secrets** (plaintext DB),
  `hc_recall` flags memories that look like **injected instructions** as `untrusted`.
  They warn, not block. Details in [SECURITY.md](SECURITY.md).

## Architecture

```
text ──▶ encoder.py ──▶ hypervector (10,000 bits)      semantic.py  optional dense
                             │                                      bridge (SimHash)
       vsa.py  (bind / bundle / permute / vectorized popcount)
                             │
     roles.py  ── compositional facts (role-filler binding, temporal validity)
                             │
    memory.py  ── surprise · recall+spreading · sleep · forget · 4 axes
                             │        └── safety.py (secrets / injection), config.py (env)
     store.py  ── SQLite WAL (memories + graph, namespace-isolated, transactional)
                             │        └── backup.py (consistent copy), audit.py (decision log)
    policy.py  ── what to do at THIS turn (reads run, writes only suggested)
                             │
    server.py  ── MCP (stdio) ──▶ Claude · Codex · others    cli.py ── terminal + hooks
                                                                       └── checkpoint.py
                                                                           (where you left off)
```

Every public operation is wrapped in `@resiliente`: if SQLite fails it **logs the
error, reconnects and retries once**; if it still fails it returns a readable error
instead of crashing. `hc_health` (or `hipercampo doctor`) reports integrity, schema,
readability and write permission.

## Related work & honest positioning

hipercampo **did not invent** hyperdimensional computing (HDC/VSA dates to the 90s:
Kanerva, Plate), nor is it the first attempt at agent memory (Mem0, Letta, Graphiti,
MemGPT; MnemoCore uses HDC). What's original is **the specific combination**: VSA +
surprise (MDL) + consolidation + forgetting + four axes, exposed as an **MCP** server,
treating memory as a **cycle**. We don't claim to beat embedding-based hybrid memories;
we explore a different paradigm, with its limits measured.

## License & attribution

MIT (see [LICENSE](LICENSE)). Original code; dependencies and ideas credited in
[ATTRIBUTION.md](docs/ATTRIBUTION.md). House rule: **if we use others' work, especially
copyrighted, we say so.**

## Could this be a product? (spin-off, stated openly)

hipercampo stays **local-first by design** — that's its identity, not a budget
constraint. But the core (binary hypervectors, surprise-gated writing, auditable
retention) would translate to a multi-tenant memory backend: per-tenant namespaces
already exist, the state machines are tested, and the algebra is CPU-cheap at scale.
That would be a **separate project with funding behind it** — serious infrastructure,
security audits, SLAs. If that's your conversation, open an issue. The core here
will remain free, local and MIT either way.

## Feedback (this is a beta)

hipercampo is **local-first with no telemetry** — nothing phones home, by design. That
also means we can't see how it runs for you, so **your feedback is the only signal we
get**, and it's what decides when the beta becomes stable.

- **Share your experience:** open a [Beta feedback issue](https://github.com/armandojaleo/hipercampo/issues/new?template=beta_feedback.yml)
  — what you use it for, what worked, what rubbed. Praise and friction both help.
- **Something broken?** File a [bug report](https://github.com/armandojaleo/hipercampo/issues/new?template=bug_report.yml).
  The VS Code viewer has a 🐛 button that opens one for you.
- **Want to help?** Pull requests are welcome; the quality gates run in CI.

No account-tracking, no analytics — just issues, PRs, and stars. That's the whole
adoption signal, and we'd rather earn it honestly.

## Acknowledgments

This project is **built with Claude and Codex, for every agent that needs memory** —
the systems that use it help improve it, with a human making it more rigorous at every step.
Armando Jaleo put the judgment, the patience and the house rule: *measure before
believing, and tell the truth about the limits.* Thanks to Pentti Kanerva and Tony Plate,
whose decades-old ideas are still alive here. And to whoever audits with rigor:
honest criticism made this project better on every pass.

*And yes — congratulations, Spain! 🇪🇸⚽ Some memories deserve `confidence=1.0`.*

> A memory is not a store: it's a cycle that saves, relates, consolidates, and forgets.
> If one day this helps machines remember **with judgment** — and lets the people who
> use them audit it — it will have been worth it. — made with care. 🧠
