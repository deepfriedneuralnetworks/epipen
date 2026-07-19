# Epistemic PRs

Change control for living AI knowledge bases.

An Epistemic PR turns a durable knowledge update into a reviewable object:
which claims and evidence changed, the exact grounding, which nearby knowledge
may now be stale, what deterministic and model checks found, and what remains
unresolved. The file diff remains available; it is no longer the only review
object.

> Accepted means **reviewed under the recorded protocol**, not proven true.

## Judge in three minutes

```bash
uv sync
make demo
```

This rebuilds 12 committed packets across nine worked examples, bakes one
self-contained `dist/index.html`, and opens it when the platform supports a
local opener. No API key, server, frontend toolchain, or provider call is
needed for the replay.

The viewer now starts with the earned result. Read the three context cards,
open **S3** for the strongest contrast, then open **S1** for the null. Each case
stays linear: change → evidence → concern → suggestion. Raw diffs, runner
metadata, and receipts are under **Details**.

| Fixed Thorough scenario | Ordinary | No KB memory | EPR + KB memory |
|---|---:|---:|---:|
| S1 · correlated independence | 0/3 | 0/3 | 0/3 |
| S2 · omitted undercutter | 0/3 | 0/3 | 1/3 via `full_context` |
| S3 · existing equivalent claim | 0/3 | 0/3 | 3/3 via `full_context` |

What this earns is narrow: one strong context contrast, one weak signal, and
one null on three constructed scenarios with one configured model. It does
**not** establish general causal uplift, better human decisions, superiority
to top deep-research systems, or a population precision curve. S3 also has a
separate diff-visible scope concern. In the four target-bearing W2 cases,
ordinary review caught 0/4 and EPR caught 4/4, but every EPR catch was visible
in the diff or cited sources; W2 is review-structure evidence, not KB-memory
evidence.

For a compact ledger check:

```bash
jq '{
  attempts: .attempt_count,
  statuses: .status_counts,
  eligible_observations: (.eligible_rows | length),
  head_to_head_rows: (.head_to_head_rows | length),
  complete_matrices: (.matrix_status | map(select(.complete)) | length),
  complete_scaling_cells: (.scaling_status | map(select(.complete)) | length)
}' demo/live-results.json
```

Expected: 91 immutable terminal attempts, 63 recorded / 26 failed / 2 invalid,
45 eligible observations, 37 head-to-head rows, eight complete matrices, and
six complete effort cells. Thirteen exact incident-contaminated EPR finals and
five missing-model records remain visible but ineligible; failures were not
silently discarded.

## What changes about the review object

```text
trigger → semantic deltas → exact grounding → bounded ripple
        → hard checks → independent model checks → adversarial passes
        → deterministic suggestion → separate human decision
```

- A claim-and-evidence diff makes qualifiers, provenance, and missing support
  visible without hiding the raw file diff.
- Deterministic checks own quote matching, coverage arithmetic, graph bounds,
  aggregation, and the suggestion ladder. Models can raise grounded concerns;
  they never merge or veto.
- Packet, Decision, and Issue records are hash-bound and Git-native, so a later
  challenge can reuse the KB's accumulated context without pretending old
  conclusions are settled truth.
- Effort adds context breadth, independent samples, and adversarial scrutiny;
  it does not grant model authority. The six committed effort cells are
  non-monotone observations, not evidence that more compute always improves
  review.

## Run the demo

Offline, deterministic replay:

```bash
uv run epr init --demo
uv run epr run pr32-clean --runner fake --effort thorough --open
```

Door 1 — new evidence arrives:

```bash
uv run epr new https://arxiv.org/abs/2307.08691 \
  -m "Should this change the wiki, and what nearby knowledge needs review?" \
  --runner codex --effort thorough --open
```

Door 2 — doubt arrives:

```bash
uv run epr challenge claim:flash-attention-is-exact \
  -m "Does exactness conceal numerical differences from floating-point reordering?" \
  --runner codex --effort thorough --open
```

## Use it on your knowledge base

The demo above runs on bundled fixtures. Adoption is separate and needs none
of them: `epr` is an installable CLI that works on any repository matching the
short [KB contract](docs/kb_contract.md) — markdown claims/sources/topics with
YAML frontmatter, git as the only database.

```bash
cd your-kb
epr init          # adopts in place: adds .epistemic/, issues/, coverage.yaml
                  # (only if missing); never re-inits git, copies nothing
epr challenge <claim-id> -m "why do we believe this?"
epr decide <pr_id> merge   # your decision, recorded as a --no-ff merge
```

Records land in your repo: packets in `.epistemic/packets/`, decisions in
`.epistemic/decisions/`, issues as greppable markdown. What epr writes and
what it never touches is specified in the contract doc.

`epr audit <merged-pr-id>` uses the same challenge path against the current KB.
It creates a corrective PR, an explicit unresolved no-change packet, or a
grounded not-substantiated result; it does not replay historical deltas as new
changes. The keyless rail includes both trigger doors and all four suggestion
outcomes. Live Codex arms send their recorded payload to the configured model
service: diff and canonical cited texts for ordinary/context-ablation review,
plus recorded KB context for full-context EPR. FakeRunner sends nothing.

## Designed, historical, and case-KB exhibits

The keyless viewer deliberately mixes artifact types but labels every packet by
provenance:

| Exhibit | What is actually established |
|---|---|
| PR #32 designed cases | A qualifier-loss case changes from an unpromoted concern at Focused to Request Changes after independent corroboration at Thorough/Adversarial. Coverage-gap, honest-no-change, and source-gaming cases exercise hard gates, negative results, and hostile source text. These are FakeRunner behaviors, not live catches. |
| PR #32 projection | The worked input is a claim-and-evidence semantic projection. The 376-line upstream diff is reference-only; ordinary live review receives the projection diff and the same canonical cited-source texts, not archived KB metadata. |
| LHC KB | Six claims separate natural exposure from production → transport → capture → accretion. Its origin receipt records 12 discovered records, 10 canonical ingests, two canonical full texts, one separate CERN artifact, and three topics. |
| Eggs KB | Ten pinned sources support seven estimand-separated claims and three topics. The preserved construction boundary discloses a batch fallback and no fabricated PR-per-source human decisions. |
| Historical receipts | Six Codex-labeled baseline files remain archived. A separate fixed clean-control receipt records 5/5 Merge reviews, and an older full-pipeline packet records six passing hard checks and Merge. These are reliability/history artifacts, not v2 uplift evidence. |

[`demo/results.json`](demo/results.json) keeps designed and historical rows
separate and turns stale exact-input baselines into placeholders. The live
publisher instead derives rows from the hash-bound
[`demo/live-results.json`](demo/live-results.json), the
[`study plan`](demo/live-study-plan.json), exact
[`publication quarantine`](demo/live-publication-quarantine.json), and
[`scaling adjudication`](demo/live-scaling-adjudication.json).
The plan binds every W2/W3 input identity and worker-visibility boundary before
the corresponding result can enter a complete matrix.

## Implementation and verification

The stack is deliberately plain: Python, Pydantic, PyYAML, Git, and one baked
HTML file with vanilla CSS/JS. There is no runtime database, web server,
frontend framework, global truth score, or automated human decision.
Versioned [`Packet`, `Decision`, and `Issue` JSON Schemas](schemas/README.md)
are generated from the canonical models and checked for drift.

Runners are explicit: `fake` is the committed keyless replay; `codex` uses
isolated read-only sessions and schema-bound output; `openrouter` is implemented
and mocked but not live-tested here; `claude-code` has compatibility tests but
no submitted live evidence. The repository-native
[`epistemic-pr` skill](.agents/skills/epistemic-pr/SKILL.md) invokes the same
CLI and never makes merge decisions.

```bash
make verify
```

Verification regenerates the demo, replays the golden pipeline in a fresh Git
KB, validates packet/manifest/live-ledger hashes, runs the full test suite, and
rebakes the viewer. Browser-level desktop/390 px, console, and timed-reader
acceptance remain explicitly unearned because the permitted in-app browser was
blocked before local-page load.

For the shortest audit trail, read the
[`judge report`](docs/judge_report.md), then the
[`claims audit`](docs/claims_audit.md) and
[`verification receipt`](docs/verification_receipt.md). [SPEC.md](SPEC.md)
contains the protocol, threat model, effort rules, tradeoffs, and deferrals;
[`docs/implementation_plan.md`](docs/implementation_plan.md) is design history.
