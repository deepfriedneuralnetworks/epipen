# Epistemic Version Control

Change control for living AI knowledge bases.

An Epistemic PR turns a durable knowledge update into a reviewable object: what
changed, based on what evidence, what nearby knowledge is affected, and what
remains unresolved. Models suggest; a human decides. Accepted means reviewed
under the recorded protocol, not proven true.

## Judge in three minutes

```bash
uv sync
make demo
```

This rebuilds every committed packet, bakes one self-contained
`dist/index.html`, and opens it. No API key, server, or frontend toolchain.

The viewer opens on four living knowledge bases — LHC safety, eggs, COVID
origins, and attention — with their open Epistemic PRs visible at a glance.

**The three-minute path, same order as the report.** Open **attn-2** first: the
reviewer fabricated a quote *and* labelled a claim with a status the contract
does not define, and deterministic checks caught both before either reached a
merge suggestion. Then §5 of the report for the 0/3 → 3/3 context result and
the boundary stated beside it. Then **lhc-1**, a grounded refusal — the review
quoted the source and told the challenger the standard they invoked does not
govern this knowledge base.

The full walkthrough is [`docs/judge_report.md`](docs/judge_report.md); the
core is ~4,400 words and Appendix A is reference material outside it.

## The worked examples

**Flagship — new evidence arrives (door 1).** A genuinely new source enters the
LHC safety KB live. The review proposes qualifying an existing claim with
observer-selection and reference-class requirements, judges 3 of 9 scanned
candidates affected, passes 6/6 hard checks, and suggests merge. The model
reviewers raised nothing — on this change the deterministic ripple scan carried
the review. The decision belongs to the owner and is still pending, which is
the point.
([`demo/flagship/`](demo/flagship/))

**Eggs — doubt arrives (door 2).** A pre-registered challenge to an
`established` claim was **not substantiated** — but the review found a
different real defect: the two syntheses backing that status are not
independent. Suggested `narrow`. A wrong question produced a right correction.
([`demo/eggs-challenge/`](demo/eggs-challenge/))

Both KBs ship as git bundles, so you can inspect their real history:

```bash
git clone demo/flagship/lhc-kb.bundle /tmp/lhc-kb
git -C /tmp/lhc-kb log --oneline --all
```

## Use it on your knowledge base

Adoption needs none of the demo fixtures. `epr` is an installable CLI that
works on any repository matching the one-page
[KB contract](docs/kb_contract.md) — markdown claims/sources/topics with YAML
frontmatter, git as the only database.

```bash
cd your-kb
epr init                    # adopts in place: adds .epistemic/, issues/,
                            # coverage.yaml if missing. Never re-inits git,
                            # copies nothing, touches no existing knowledge.
epr challenge <claim-id> -m "why do we believe this?"
epr new <url|arxiv|file> -m "should this change what we hold?"
epr decide <pr_id> merge    # your decision, recorded as a --no-ff merge
epr view                    # browse your KB and its review register
```

Records land in your repository: packets in `.epistemic/packets/`, decisions in
`.epistemic/decisions/`, issues as greppable markdown. `epr audit <merged-pr>`
re-reviews an earlier merge against today's KB.

This path is tested end to end on a KB outside this repository that shares no
file with our fixtures (hand-authored for the test, so it is a mechanics
receipt, not an independent-adopter study) — see the stranger-test receipt in
[`docs/verification/`](docs/verification/).

## What the evidence shows

The controlled study is the mechanism check behind the product, not the
headline. Holding the change and model fixed, does recorded KB context change
what review finds?

| Fixed thorough scenario | Ordinary | No KB memory | EPR + KB memory |
|---|---:|---:|---:|
| S1 · correlated independence | 0/3 | 0/3 | 0/3 |
| S2 · omitted undercutter | 0/3 | 0/3 | 1/3 via `full_context` |
| S3 · existing equivalent claim | 0/3 | 0/3 | 3/3 via `full_context` |

One strong contrast, one weak signal, one null, on three constructed scenarios
with one configured model. This does **not** establish general causal uplift,
better human decisions, or a precision curve. In a separate set of four
target-bearing cases EPR caught 4/4 against ordinary's 0/4, but every catch was
already visible in the diff or the cited sources, so those are evidence about
review structure rather than about KB memory.

**Against a strong baseline:** replaying the exact recorded payload of an S3
ordinary attempt, under its committed hash, through Claude Opus 4.8 (n=3,
tool-less) produced a
*richer* review — 3/3 request-changes, three to four grounded findings per run
against one in the single recorded codex attempt — that still never surfaced
the target, because that fact lives only in the KB. On
this scenario the missing signal was recorded context, not model capability.

For the ledger:

```bash
jq '{attempts: .attempt_count, statuses: .status_counts,
     eligible: (.eligible_rows|length), head_to_head: (.head_to_head_rows|length)}' \
  demo/live-results.json
```

Expected: 91 committed attempts (63 recorded / 26 failed / 2 invalid), of which
37 publish as head-to-head rows. A predeclared deterministic eligibility rule
selects them: a result counts only inside a complete matched matrix. We wrote
that rule — its virtue is that it was committed before the results were
summarized and is applied by script rather than by hand. Failures were never
discarded, and excluded finals stay visible with their reason attached.

## What changes about the review object

```text
trigger → semantic deltas → exact grounding → bounded ripple
        → hard checks → independent model checks → adversarial passes
        → deterministic suggestion → separate human decision
```

- A claim-and-evidence diff makes qualifiers, provenance, and missing support
  visible without hiding the raw file diff.
- Deterministic checks own quote matching, coverage arithmetic, graph bounds,
  aggregation, and the suggestion ladder. Models raise grounded concerns; they
  never merge or veto.
- Packet, Decision, and Issue records are hash-bound and git-native, so a later
  challenge can reuse accumulated context without treating old conclusions as
  settled truth.
- Effort is four exposed knobs — `--roles`, `--samples`, `--adversary`,
  `--hops`/`--candidates` — buying variance reduction and independent
  corroboration, never authority. Roles stop at the five defined reviewers; the
  rest are unbounded. The six committed effort cells are non-monotone
  observations, not a scaling curve.

## Provenance labels

The keyless viewer mixes artifact types deliberately and labels every packet:

| Exhibit | What is actually established |
|---|---|
| Flagship & Eggs challenge | Live, pre-registered reviews on real source-grounded KBs — small committed fixtures with disclosed origins, not production wikis. Decisions are the owner's and are pending. |
| PR #32 designed cases | FakeRunner behaviors demonstrating the protocol (qualifier loss, coverage gaps, source gaming, honest no-change) — not live catches. |
| Live study (S1–S3) | Receipt-bound live results with complete matched matrices; boundaries stated above. |
| Historical receipts | Archived baselines and an older full-pipeline packet — reliability history, not v2 uplift evidence. |

## Implementation and verification

Python, Pydantic, PyYAML, git, and one baked HTML file with vanilla CSS/JS. No
runtime database, web server, frontend framework, global truth score, or
automated human decision. Versioned
[Packet/Decision/Issue JSON Schemas](schemas/README.md) are generated from the
canonical models and checked for drift.

Runners are explicit: `fake` is the committed keyless replay; `codex` uses
isolated read-only sessions with schema-bound output; `claude` is used for the
baseline reference arm; `openrouter` is implemented and mocked but not
live-tested here.

```bash
make verify
```

Regenerates the demo, replays the golden pipeline in a fresh git KB, validates
packet/manifest/ledger hashes, runs the full test suite, and rebakes the
viewer. Browser acceptance (four routes, desktop and 390 px, zero console
messages) is earned and receipted in
[`docs/verification/`](docs/verification/); a timed first-reader study is not
claimed.

## Host it yourself

`dist/index.html` is one self-contained file with no external requests, so any
static host serves it. [`vercel.json`](vercel.json) carries the build command
and a strict Content-Security-Policy (`default-src 'none'`), verified against
the real page rather than assumed:

```bash
uv sync && uv run python demo/build.py && uv run python viewer/build.py
python3 -m http.server --directory dist    # hash routes need no rewrite rules
```

`dist/` stays gitignored — it is a ~2.8 MB artifact regenerated by every build,
and committing it would bloat history fast.

Shortest audit trail: [`judge report`](docs/judge_report.md) →
[`claims audit`](docs/claims_audit.md) →
[`verification receipt`](docs/verification_receipt.md). [SPEC.md](SPEC.md) has
the protocol, threat model, effort rules, tradeoffs, and deferrals.

## License

MIT — see [LICENSE](LICENSE).
