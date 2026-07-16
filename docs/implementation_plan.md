# Epistemic PRs (epipenv2) — Implementation Plan (merged)

## Context

FLF "Lab Leaks, Black Holes, and Eggs" competition (due July 19). Building **Epistemic PRs — change control for living AI knowledge bases** per `docs/epistemic_prs_one_page_design_brief.docx`: the review object is the proposed *change in knowledge* — semantic diff, grounding, bounded impact, checks, open questions — not the file diff. Core loop: Trigger → Propose → Inspect → Decide (merge / narrow / request changes / open issue).

Priorities in order: **simplicity above all**, rubric alignment, taste/visual beauty, easy to reason through. This plan merges my draft with `docs/implementation_plan.md` (the other agent's plan). Timing is de-emphasized per user; build order + cut lines instead of a calendar.

**Judge north star** (adopted from other plan): a judge opens one preloaded change and within ~3 minutes can (1) say what changed *epistemically*, (2) inspect exact evidence and the limits of its support, (3) see a bounded, explained list of nearby claims needing reassessment, (4) distinguish deterministic failures from model concerns from reviewer disagreement, (5) merge/narrow/request-changes/open-issue.

### What I took from the other plan
Real attention-wiki PR #32 as the demo centerpiece with the merged version as clean control · per-packet **scan contract** (structured locality/coverage declaration) · **dissent preservation over majority-as-authority** · explicit **threat model** · five **check families** taxonomy · immutable packet + separate hash-bound DecisionRecord · named effort tiers with **distinct reviewer roles** · base/head-union neighborhood · visible ripple cap (~12) with labeled overflow · baseline arm = "careful off-the-shelf agent review, matched compute" · "deliberately small **schema**" wording · kill criteria & definition-of-done · fixture provenance handling.

### What I kept from mine (rejecting theirs, with reasons)
- **Live pipeline stays in scope.** The other plan ships viewer-only with hand-authored packets and defers all model execution. That guts the user's three explicit asks (LLM-agnostic runners, live effort knob, adversarial agent audits) and the rubric's "run it, don't just read it" / scalability dimensions. Judges still get a zero-key path via committed packets + FakeRunner replay; live runs are one flag away.
- **Python pipeline + baked vanilla-JS static viewer** (not React/Vite/TS): v1's proven patterns are Python; a single `file://`-runnable HTML beats a build step for judges; no framework = less code.
- **Model-generated semantic diffs** (propose stage), applied deterministically by code — hand-authoring diffs would undercut the product claim. All committed demo packets are still schema-validated and human-inspected.
- **Real git integration** in the CLI (branch/merge/revert = actual change control); the static viewer's decide buttons download records instead (it can't mutate, and that's fine).

## Framing decisions

1. **Packet = projection of a real git change.** KB is a git repo; each Epistemic PR is a branch. Models emit structured *deltas*; code applies them to markdown deterministically — file diff and semantic diff can never disagree.
2. **Code owns recall and arithmetic; models own judgment.** Candidate generation (impact neighbors, duplicate candidates, stale fan-out, coverage counting, quote verification) is pure code; models only adjudicate candidates.
3. **No model authority.** Votes across passes are shown as corroboration/dissent signal, never merge authority. Model findings can raise concerns or issues — never merge or veto. `suggested_disposition` comes from a deterministic ladder and is explicitly a suggestion; the human DecisionRecord is durable. "Accepted = reviewed under this recorded protocol, not proven true" appears in schema docs AND the UI.
4. **Honest scaling.** More effort may add signal *and* false blockers; the effort comparison shows both (supported findings gained vs unsupported blockers gained). This is the v2 answer to v1's negative result.
5. **Prompts are the single source of truth** — Python pipeline, Claude skill/agents, and Codex AGENTS.md all load the same `prompts/*.md`. One contract, four executors.
6. **Deliberately small schema** (not "small model") — frozen early; growth pressure becomes SPEC open questions (operationalizes the kill criterion).

## Repo layout (LOC budgets; `make verify` gates at 4k)

```
epipenv2/                      # git init this repo itself
├── README.md / SPEC.md (~8pp) / Makefile / pyproject.toml     # deps: pydantic v2, pyyaml
├── src/epr/
│   ├── model.py    (~340)  # packet schema — frozen once demo slice #1 works
│   ├── kb.py       (~300)  # attention-wiki parse/apply deltas, [[links]], base/head-union neighbors
│   ├── ingest.py   (~120)  # judge-facing source fetch: arxiv abs/API, generic URL, local file → raw text + provenance stub (stdlib urllib; pypdf optional extra)
│   ├── checks.py   (~240)  # ALL deterministic checks (pure functions)
│   ├── stages.py   (~220)  # stage contracts: prompt assembly + input bundle + output schema
│   ├── runner.py   (~340)  # Runner protocol + claude/codex/openrouter/fake/manual
│   ├── pipeline.py (~240)  # orchestration, effort tiers, finding grouping, disposition ladder
│   ├── gitops.py   (~140)  # branch/commit/merge/revert/issues (subprocess git)
│   └── cli.py      (~280)  # epr init|new|challenge|propose|run|resume|decide|audit|history
├── prompts/                # propose.md impact.md check_*.md adversary_*.md baseline_review.md
├── viewer/                 # build.py (~160) + shell.html + app.js (~750 vanilla) + style.css → single file:// dist/index.html
├── fixtures/attention-wiki/   # ALREADY DOWNLOADED, pinned 7898fc9 + attention-wiki.origin.json (CC-BY-4.0)
│                              # before packaging: export working tree, don't ship the nested .git
├── demo/                   # slices/ (seed scripts), packets/ (committed, immutable), manifest.json (packet hashes), results.json
├── tests/ (~450)           # golden-packet pipeline test, checks unit tests, kb round-trip + tests/golden/
├── work/                   # gitignored: live KB git repo + raw runs
├── .claude/skills/epistemic-pr/SKILL.md + .claude/agents/epr-*.md
└── AGENTS.md + .codex/config.toml
```

## Data model (`model.py`, pydantic v2 `extra="forbid"`)

**Packet** (immutable once written; SHA-256 recorded in `demo/manifest.json`, not inside itself):
- `schema:"epr.v1"`, pr_id, title, `trigger{kind: new_source|correction|audit|question, ref, note}`, `repo{base_commit, branch}`
- `effort{tier: focused|thorough|adversarial, check_passes, adversary_passes, hop_limit, candidate_limit}` + `runs: [{stage, role, runner, model, prompt_version, usage|None}]` (None ≠ 0)
- `scan` (per-packet coverage/locality contract, adopted): `{roots, source_set, hop_limit, candidate_limit, network: off|allowed, exclusions, parse_failures}` — what was and wasn't inspected, always visible
- `deltas: [ClaimDelta{op: add|modify|retire, claim_id, statement{before,after}, status{before,after}, evidence: [EvidenceDelta{op: add|remove|restance, source, stance, quote, note}], qualifiers_changed, rationale}]` — retire ≠ delete (status→refuted/superseded, history preserved)
- `no_change{is_no_change, reason}` — honest negative outcome, first-class
- `grounding: [Excerpt{source_id, reliability, quote, locator{file,heading}, why_relevant}]`
- `impact: [ImpactItem{target, tier: explicit|suggested, affected: yes|no|unclear, relationship, rationale, confidence, corroboration{raised_by, dissent}}]` — explicit = deterministic backlink/citation; suggested = model-proposed, provisional until reviewer confirms
- `checks.hard: [{check, family, status: pass|fail, detail, locations}]`
- `checks.model: [{check, family, target, status: pass|concern|insufficient, severity: blocking|material|minor, allegation, evidence_quote, smallest_fix, corroboration{raised_by: [role], dissent: [role]}}]` — grouped across passes; disagreement retained, not flattened
- `adversary{passes, attacks: [{target_delta, kind: refute|missed_impact|gaming, argument, evidence_quote, outcome: survived|weakened|refuted, raised_by}], strongest_alternative}`
- `open_questions[{question, would_resolve}]`, `suggested_disposition` (deterministic ladder; a suggestion)

**DecisionRecord** = separate artifact `{decision, by, at, rationale, packet_sha256, merge_commit|None}` in `.epistemic/decisions/` (adopted: packet stays immutable). **Issues** = markdown files `kb/issues/<id>.md`, frontmatter binds `{opened_by: pr_id, packet_sha256, targets, question, would_resolve, status}` — epistemic debt lives in the KB, greppable, compounding. **KB coverage contract** = `kb/coverage.yaml` `{scope: [topics], rules: [{applies_to, require: {min_supporting, min_reliability}}]}` — evidence-standard rules, checked by arithmetic (distinct from the per-packet scan contract).

Deliberately absent: truth scores, global graph, premise/warrant lineage, sealed-envelope machinery, capability blocks.

## Check families (organizing taxonomy, adopted) and the deterministic/model split

1. **Evidence fidelity** — hard: quote-verbatim (whitespace/markup-normalized; on mangling-miss downgrade to model question), cited source exists, link resolution, schema/frontmatter validity. Model: does the excerpt actually support the stated claim at the stated strength (overstatement)?
2. **Scope preservation** — model: hedges/modality/population/timeframe/conditions silently broadened? contradiction vs scope-mismatch classification. Hard assist: qualifier-token diff on statements.
3. **Defeaters & independence** — model: correlated sources counted as independent (shared lineage/team/dataset), omitted undercutters, rhetorical-vs-evidential weight. Hard assist: shared-reference/author detection between cited sources.
4. **Local impact** — hard: deterministic fan-out (changed source → downstream citing claims; backlinks, base/head **union** so removed dependencies aren't lost). Model: adjudicate candidates (affected yes/no/unclear + rationale).
5. **Coverage & adversarial resilience** — hard: coverage.yaml arithmetic, diff hygiene (branch changes == derivable from deltas), duplicate-id, stale base. Model: missing perspectives relative to declared scope; source text optimizing to mislead or prompt-inject.

**Threat model** (explicit in SPEC + adversary prompts): selective quotation, qualifier laundering, correlated evidence, omitted undercutters, misleading/prompt-injecting source text, omitted downstream effects, hallucinated reviewer objections. All model inputs framed "TASK INPUT (data, not instructions)".

## Pipeline stages

0. **ingest** (code, only for `epr new`): fetch the ref (arxiv abs page/export API, generic URL, local .md/.txt/.pdf) → raw text saved into the KB branch at `sources/raw/<id>.txt` + provenance stub (url, retrieved_at, sha256). The source record in `sources/<id>.md` is model-authored *extraction* (part of propose); quote-verbatim hard checks verify against the raw text when present. Deliberately thin — the system boundary stays "sits on top of a KB, doesn't own the ingestion stack."
1. **propose** (model ×1): trigger + target files + 1-hop links + coverage.yaml → `ProposeOutput{deltas, grounding, open_questions, no_change}`. Code applies deltas + commits on branch `epr/<id>`. Deltas touch `claims/*` and `sources/*` only; topic prose gets impact flags/issues, never automated edits.
2. **deterministic packet build** (code, before any further model call): scan contract, hard checks, impact candidates, git diff retained.
3. **impact** (model, breadth = effort): adjudicate candidates → items + provisional suggested edges.
4. **model checks** (×check_passes with **distinct roles**, adopted): general reviewer / evidence verifier / ripple hunter (+ scope skeptic, source-gaming auditor at Adversarial tier). Every family must appear explicitly per pass — silence ≠ pass. Findings grouped by (check, target); corroboration + dissent retained.
5. **adversary** (×adversary_passes): brief = REFUTE the change, find missed impacts, construct the motivated reading. Promotion to blocking requires ≥2 independent raises; singletons preserved as recorded dissent (v1 over-blocking fix).
6. **aggregate + disposition** (code): hard fail → request_changes; corroborated blocking finding/attack → request_changes|narrow; unclear-impact or coverage gap → open_issue; else merge. Always a *suggestion*.
- **challenge mode** (`epr challenge`): trigger kind `question`/`correction` with a resolved KB target + the reviewer's concern. Propose runs in investigate framing: scrutinize the target and its neighborhood against the concern; return corrective deltas if substantiated, else `no_change` with a grounded rebuttal, plus issue candidates for what stays unresolved. Impact/checks/adversary then run normally (on the current state if no deltas). Three honest outcomes: corrective PR · Issue · concern-not-substantiated.
- **audit mode**: a challenge sweep without a specific concern — rerun 4+5 against merged PRs + current KB (~30 LOC) — "audit old merges".

## Effort tiers (the visible compute knob)

| Tier | Scan | Model passes | Adversary |
|---|---|---|---|
| **Focused (1×)** | changed targets + first-order evidence, 8 candidates | 1 general reviewer | 0 |
| **Thorough (3×)** | 1-hop base/head union, 16 candidates | general + evidence verifier + ripple hunter | 1 |
| **Adversarial (5×)** | 2-hop capped, 32 candidates | + scope skeptic + source-gaming auditor | 3 |

Stamped into `packet.effort`; codex runner maps tier to `model_reasoning_effort`. Viewer switches among committed per-tier run sets and shows the honest scaling story: findings gained AND false blockers gained, with per-finding corroboration/dissent. UI ripple list caps visible items ~12 with labeled overflow.

## Runner abstraction (`runner.py`)

`Runner.run(stage, role, prompt, payload, schema, *, pass_index=0) -> RunnerResult{output, model, usage|None, attempts}`.
- **ClaudeCodeRunner (demo default)**: `claude -p --output-format json --max-turns 2 --tools ""`, schema-in-prompt, fence-strip + one retry with validation error (slim of v1 `src/execution/claude_code.py`).
- **CodexRunner**: `codex exec --sandbox read-only` + strict output schema (v1 `codex_cli.py`, drop sealing machinery).
- **OpenRouterRunner**: schema-in-prompt + `model_validate_json` + retry-nudge (slim of v1 `src/llm/client.py`).
- **FakeRunner**: canned `tests/golden/` outputs — CI + judge zero-key replay (`epr run --runner fake`).
- **ManualRunner**: writes self-contained `work/runs/<pr>/<stage>-<pass>/bundle.json`; `epr resume` validates `output.json` and continues. The skill files target this.

## Skill files (no-code agentic path)

`.claude/skills/epistemic-pr/SKILL.md` (find pending bundles → emit schema-valid JSON → `epr resume`; ground rules: quotes verbatim, silence ≠ pass, no verdict fields) · `.claude/agents/epr-{proposer,impact,checker,adversary}.md` referencing the same `prompts/*.md` · Codex `AGENTS.md` + `.codex/config.toml` (workspace-write, approval never) — v1's dual-harness pattern.

## Viewer (single baked HTML; use frontend-design + dataviz skills)

`viewer/build.py` bakes packets + cited KB texts + git diffs + baselines + manifest + results into a JSON island → `dist/index.html`, `file://`-safe, no framework. **One screen** (adopted layout): header (title · trigger · **File diff ↔ Epistemic diff toggle** · effort control Focused/Thorough/Adversarial) · left: semantic change cards (word-diffed before→after prose, status arrows, stance chips, rationale) + evidence panel (excerpt → full source at locator, one click, never a separate route) · right: checks (hard visually segregated from model findings; corroboration/dissent pips; smallest fix) + ripple list (explicit/suggested/not-affected, reasons, scan-contract note, ~12 visible + labeled overflow) + open questions/disagreement · sticky decision bar (Merge · Narrow · Request changes · Open issue → downloads schema-valid DecisionRecord/IssueRecord bound to packet hash). Progressive disclosure for raw diff, run metadata, full sources. Extra screens kept minimal: results table + history timeline. No dashboard, graph explorer, settings maze.

## Git integration

`epr init`: copy fixture → `work/kb`, `git init`, add coverage.yaml + issues/, baseline commit. Per PR: branch `epr/<id>`, apply deltas, commit content + packet. `epr decide`: merge = DecisionRecord + `git merge --no-ff`; narrow = record + branch stays; issue = `issues/<id>.md` on main; revert = `git revert -m 1` + revert record. `git log --first-parent` + packets + decisions IS the audit trail.

## Judge-initiated PRs — the two doors (featured invocations)

Two commands cover the two real-world triggers: new evidence arrives, or doubt arrives.

**Door 1 — new evidence** (`epr new`): "here's a new source; should we add it? what's the epistemic impact?"

```
uv run epr new https://arxiv.org/abs/2307.08691 \
  -m "new FlashAttention-2 paper — should we add it? what's the epistemic impact?" \
  --effort thorough --open
```

Flow: ingest (stage 0) → trigger `{kind: new_source, ref: <url>, note: <the -m text>}` → the standard pipeline end-to-end → compact terminal summary (deltas, top findings with corroboration, suggested disposition, open questions) → `--open` rebuilds the viewer with the new packet in the PR rail. `-m` optional (passed to propose as the reviewer's framing question); accepts arxiv/URLs/local files; `--effort` defaults to focused.

**Door 2 — doubt** (`epr challenge`): "hey KB, I think there's an issue with <source/claim/page> — figure it out."

```
uv run epr challenge claim:flash-attention-is-exact \
  -m "I think this overstates — didn't FlashAttention change numerics?" --open
```

Target = claim/source/topic id, a file path, or fuzzy text resolved against ids+statements (with "did you mean" disambiguation, ~30 LOC). Runs challenge mode (see pipeline): substantiated → corrective PR; unresolved → Issue with `would_resolve`; not substantiated → grounded rebuttal packet (the `no_change` analog — guards against motivated flagging).

These are the README's "most informative invocations." Both require a live runner (`claude` CLI present, or an API key) — the zero-key path remains preloaded packets + `--runner fake` replay. Both showcase honest negative outcomes as first-class packets.

## Demo plan

**Centerpiece (adopted): real attention-wiki PR #32** (`c693184`, "attention as explanation" — Jain&Wallace vs Wiegreffe&Pinter; 339-line diff, contested claim + two opposed sources + synthesis page):
- **Clean control** = the real merged change (regression test against false blockers — answers v1's over-blocking result)
- Flawed variants: (a) qualifiers dropped (faithful-vs-plausible distinction laundered), (b) rebuttal flattened into false consensus, (c) linked interpretability page left stale

**Plus synthetic seeds** on other fixture claims:

| # | Defect | Seed | Catcher |
|---|---|---|---|
| 1 | Overstated claim (qualifier loss) | "FlashAttention gives 3× speedup" unqualified vs `arxiv-2205.14135.md` "up to ~3×, IO-bound" | model evidence-fidelity (quote-verbatim passes — hard checks alone don't suffice) |
| 2 | Near-duplicate claim | restatement of `flash-attention-is-exact` | deterministic candidate + model adjudication |
| 3 | Correlated evidence as independent | FlashAttention + FlashAttention-2 (same lineage) as two confirmations | independence check |
| 4 | Coverage-contract gap | promote to `established` on one vendor blog vs coverage.yaml rule | pure arithmetic hard check |
| 5 | Honest no-change | strong confirming source correctly warrants no change — produced live via `epr new` (the featured invocation) | propose returns `no_change`; checks green |

PR #32 variant (a) and seed #1 run at **all three effort tiers** (scaling exhibit). One challenge demo: `epr challenge` against the claim seeded with the coverage gap (#4) → substantiated → corrective PR; SPEC notes the not-substantiated rebuttal path with the FlashAttention-numerics example. Every demo PR gets baselines: raw git diff · careful off-the-shelf agent review (ordinary prompt, matched-or-greater compute — the rubric's anchor) · Epistemic PR. v1's sealed negative result cited in SPEC as prior; uplift labeled honestly (worked examples, not measured claims).

**Official cases (after core works, same pipeline + schema):** LHC (dependency-heavy closed safety argument — stale dependency / missing inferential bridge rippling through the bounded impact view) and Eggs (contested-mundane — population/outcome scope inflation, correlated evidence). Author small KB slices in attention-wiki format reusing v1's frozen source texts (`/Users/hkamdar/Documents/personal/projects/epipen/cases/`); run the same seeded-defect + clean-control recipe. Thin COVID subclaim packet only as bonus.

## Build order with cut lines

1. **Spine**: model.py → kb.py → checks.py + tests → runner.py (Fake + Claude) → pipeline.py + gitops → PR #32 clean control end-to-end on FakeRunner (golden test), then live via `claude -p`. Freeze schema here.
2. **Surface**: viewer (top visual priority, timeboxed); all demo slices live at Thorough; effort triples for the two scaling exhibits; baselines; decision/issue record downloads.
3. **Breadth**: OpenRouter + Codex runners; ManualRunner + skill files; audit-old-merges demo.
4. **Cases**: LHC + Eggs slices through the identical pipeline.
5. **Honesty + packaging**: SPEC.md (methodology, tradeoffs, named uncertainty, threat model, v1 negative result, kill criteria) + judge-first README; results table; fixture working-tree export (no nested .git); fresh-checkout dry run; submit.

**Cut order if squeezed**: live-tested Codex runner → audit mode → OpenRouter runner → COVID bonus → synthetic seeds #2/#3. **Never cut**: viewer, precomputed packets, hard checks, Claude runner, adversary stage, effort knob with ≥1 comparison, PR #32 slice + clean control, LHC/Eggs attempt, SPEC.md.

## Definition of done (adopted, condensed)

Fresh user reaches the preloaded demo in one command, no API key · a judge can initiate their own PR from a source link (`epr new`) or challenge any claim/source (`epr challenge`) with one command (live runner) · representative change understandable <3 min · evidence, scan limits, deterministic/model provenance visible · all effort tiers inspectable from committed packets with run metadata · decide actions download schema-valid hash-bound records · LHC and Eggs run through the same schema and viewer · README points to one first interaction and 2–3 memorable catches · uplift claims honest (worked examples; unmeasured labeled as such).

## Kill criteria (SPEC + operational)

Ripple view regularly exceeds ~12 useful items or can't explain inclusion · compute presented as truth rather than fallible scrutiny · clean control blocked without strong evidence · schema growing toward global ontology · UI needs >1 screen or >3 min · reviewers do no better than a vanilla diff (make the negative explicit rather than hiding it).

## Verification

- Golden pipeline test: FakeRunner + canned stage outputs → byte-stable packet vs committed golden (no timestamps in comparison).
- checks.py unit tests (tripping + passing micro-fixture per check); kb.py round-trip (parse→apply→reparse).
- `make verify`: revalidate demo packets against model.py + manifest hashes, rebuild viewer, LOC gate (>4k fails).
- Judge zero-key: `epr run --runner fake` replays the real pipeline offline; live = one flag. Live smoke per runner before batch runs.
- End-to-end: `make demo` on clean checkout → viewer opens with all slices, diff toggle, effort comparison, decision downloads working.

## Key risks

`claude -p` JSON drift (extract+retry; FakeRunner unblocks dev) · quote-match false negatives (normalize; downgrade not hard-fail) · viewer time sink (timeboxed; baked-island pattern derisks plumbing) · schema creep (frozen after slice #1; creep → SPEC open questions) · adversary inventing blockers (≥2-raise promotion; clean controls as standing regression) · nested fixture git repo shipped accidentally (export working tree + origin.json).
