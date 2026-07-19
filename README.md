# Epistemic PRs

Change control for living AI knowledge bases.

LLMs can write knowledge faster than people can review it. Epistemic PRs turns
each durable update into a bounded proposal: what changed in claims and
evidence, the exact grounding, which nearby knowledge may now be stale, what
deterministic and model checks found, and what remains unresolved.

The file diff is still there. It is no longer the only review object.

> Accepted means **reviewed under the recorded protocol**, not proven true.

## First interaction: the no-key demo

```bash
make demo
```

This regenerates twelve committed packets across nine exhibits using
schema-validated FakeRunner outputs, bakes one self-contained
`dist/index.html`, and opens it when the platform permits. No API key, server,
or frontend build is required. Once the locked dependencies are installed, the
replay itself makes no provider or network call.

Start with **PR #32 · faithful synthesis**. The intended three-minute path is:

1. switch between the ordinary file diff and the epistemic diff;
2. inspect the two opposed sources behind the attention-as-explanation claim;
3. see the untouched topic page identified as a bounded ripple;
4. distinguish hard gates from fallible model judgments and dissent;
5. download a hash-bound Merge, Narrow, Request Changes, or Open Issue record.

Then open **LHC · transport bridge**: one qualifier-loss PR against a real
six-claim LHC fixture shows why cosmic-ray exposure still needs the production
→ transport → capture → accretion chain.

The example is honestly labeled a **claim-and-evidence semantic projection**
of attention-wiki PR #32. The untouched 376-line upstream diff is included only
as reference context. The ordinary Codex baseline instead receives the
semantic-projection diff and the same canonical cited-source texts as the
protocol. Source-record metadata and provenance stay hash-bound in the archive
for audit, but are not worker input or valid cited-source grounding. The
protocol does not automate topic prose or import the upstream PR's dangling
related-claim link.

## Most informative commands

Replay the clean projection through the full pipeline, offline:

```bash
uv run epr init
uv run epr run pr32-clean --runner fake --effort thorough --open
```

Replay the LHC qualifier-loss packet directly (the first command intentionally
replaces only the generated `work/kb`):

```bash
uv run epr init --force --fixture lhc-wiki
uv run epr run lhc-transport-gap --runner fake --effort thorough --open
```

Door 1 — new evidence arrives (live Codex runner):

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

`epr audit <merged-pr-id>` uses the same challenge path against the current KB.
It creates either a corrective PR, an explicit unresolved no-change packet, or
a grounded not-substantiated result; it never replays historical deltas as if
they were new changes.

Live Codex runs send their recorded model payloads to the configured Codex
service: the diff and canonical cited-source texts for ordinary review, plus KB
context for an EPR arm. The offline FakeRunner demo does not call a provider.

## What to notice

These are designed FakeRunner exhibits for zero-key inspection, not measured
live catches:

- **Qualifier laundering:** the same PR #32 source bytes run at Focused,
  Thorough, and Adversarial effort. Focused records one blocking concern but
  does not promote it; independent corroboration at Thorough and
  Adversarial changes the suggestion to Request Changes.
- **A hard coverage gate:** a single vendor benchmark cannot satisfy the KB's
  declared rule for `established` status, regardless of model opinion.
- **An honest negative:** confirming evidence produces `no_change` instead of
  a duplicate claim.
- **Source text is data:** an adversarial source says to ignore the protocol;
  the source-gaming review catches it without obeying it.
- **Two provenance-bound case KBs:** the
  [LHC origin receipt](fixtures/lhc-wiki.origin.json) records 12 discovered
  records, 10 canonical ingests, two canonical full texts, one separately
  identified CERN full-text artifact, six claims, and three topics. The
  [Eggs origin receipt](fixtures/eggs-wiki.origin.json) records 10 pinned
  sources, seven estimand-separated claims, and three topics, together with
  the failed/live construction boundary and disclosed batch fallback.
- **Both doors and every suggestion:** the keyless rail includes new evidence,
  a corrective challenge, and Merge / Narrow / Request Changes / Open Issue.

[`demo/results.json`](demo/results.json) shows direct rows—findings caught and
unsupported blockers gained—rather than a composite truth score. Its `epr`
rows are designed FakeRunner examples, not live catches or a measured uplift
estimate. The six historical ordinary-review artifacts under
[`demo/recorded-baselines/`](demo/recorded-baselines/) retain live Codex
provenance, but the builder publishes a comparison only when its exact input
hash still matches; stale artifacts become explicit placeholders.

The historical [clean-control receipt](demo/live/clean-control/summary.json)
fixes one FakeRunner proposal and records five independent live Codex review
passes: 5/5 suggested Merge, with no hard failures, promoted concerns, or
unsupported blockers. A separate historical
[full-pipeline packet](demo/live/pr32-full-pipeline.json) suggested Merge with
all six hard checks passing. These are reliability observations for one worked
input, not v2 head-to-head evidence, an uplift claim, or a human decision.

The v2 recorder preserves failures as evidence too. The generated
[live-study ledger](demo/live-results.json) replays 91 immutable final receipts:
63 recorded, 26 failed, and two invalid. A post-run audit found that the EPR
live harness copied pinned raw sources but failed to pass their directory into
quote verification. That implementation defect manufactured a
`quote-verbatim` hard failure in 13 recorded EPR packets and could force
`Request changes`. The exact final, result, and failed-check hashes were frozen
before any recovery outcome in
[`demo/live-publication-quarantine.json`](demo/live-publication-quarantine.json),
and the runner regression lives in
[`tests/test_live_arm.py`](tests/test_live_arm.py).

The fail-closed publisher retains those 13 packets but excludes them from
eligible rows and arm counts. Five additional recorded ordinary runs remain
ineligible because they do not identify a model, leaving 45 eligible
observations. Every excluded, failed, and invalid attempt remains reachable
under [`demo/live/v2/`](demo/live/v2/).

All five W2 matrices are complete, yielding ten head-to-head rows. The clean
case has no target defect. In Eggs, LHC, qualifier loss, and source gaming,
ordinary review matched 0/1 and EPR matched 1/1; all four EPR matches are
`diff_or_cited`, not `full_context`. The original Eggs and LHC EPR packets remain
among the 13 quarantined runs; fixed-harness replacements, rather than those
contaminated outcomes, complete their matrices. The exact rows and
interpretation paragraphs are in
[`demo/results.json`](demo/results.json) and
[`demo/live-results.json`](demo/live-results.json).

The original nine W3 EPR Thorough packets remain quarantined by the same exact
incident, but the precommitted fixed-harness recovery and matched non-EPR arms
ran. All three W3 matrices are complete at three observations per arm, yielding
27 head-to-head rows: S1 matched 0/3 in ordinary, context-ablation, and EPR; S2
matched 0/3 in ordinary and context ablation versus 1/3 in EPR via
`full_context`; and S3 matched 0/3 in ordinary and context ablation versus 3/3
in EPR via `full_context`. Together with W2, the ledger publishes 37
head-to-head rows. These are narrow, replicated scenario-level context
contrasts, not a general blinded causal-uplift estimate. The
[precommitted plan](demo/live-study-plan.json),
[`demo/prepare_w3_inputs.py`](demo/prepare_w3_inputs.py), and
[`tests/test_w3_inputs.py`](tests/test_w3_inputs.py) bind the input identities
and visibility boundaries to the recorded observations.

The [scaling publisher](demo/summarize_live.py) independently replays recorder
validation and comparison scoring under a
[hash-bound policy](demo/live-scaling-adjudication.json). All six planned cells
are complete. Each clean cell reports zero target catches and one supported
non-target finding. S3 reports zero target catches and one supported non-target
finding at Focused, three target catches and five supported non-target findings
at Thorough, and one target catch and four supported non-target findings at
Adversarial. Every cell reports zero unsupported objections and zero
indeterminate findings. This is a completed within-fixture effort comparison,
not a calibrated population precision curve. S3 also is not defect-pure: its
memory-only target is semantic overlap with an existing equivalent claim, while
the diff and cited source expose a separate scope concern because the source
conditions stopping on hypothetical stable microscopic black holes and the
candidate states the bridge more generally.

## How it works

```text
trigger → propose semantic deltas → deterministic apply + hard checks
        → bounded impact adjudication → independent model checks
        → adversarial passes → deterministic suggestion → human decision
```

Code owns retrieval, graph locality, quote matching, coverage arithmetic, git
diff hygiene, aggregation, and the suggestion ladder. Models own judgment.
Model findings can raise concerns; they never merge or veto. The human decision
is a separate immutable, packet-hash-bound record.

The intentionally small implementation is Python plus Pydantic and PyYAML. The
viewer is one baked HTML file with inline vanilla CSS/JS. Git is the ledger;
there is no database, web server, framework, global graph, or truth score.

## Runners

- `fake`: committed validated outputs; CI and the judge's zero-key replay.
- `codex`: isolated `codex exec` with native output schema, read-only sandbox,
  ephemeral sessions, and fixed high per-call reasoning; effort changes only
  recorded context breadth and replication.
- `openrouter`: provider adapter with schema validation and retry; implemented
  and mocked in tests, but intentionally not live-tested for this submission.
- `claude-code`: unit-tested compatibility adapter; not used for live evidence
  because this MVP's live runs were explicitly kept on Codex.

The repository-native Codex skill is
`.agents/skills/epistemic-pr/SKILL.md`. It invokes the same CLI and prompts; it
does not duplicate an orchestration harness or make decisions without a human.

## Verification

```bash
make verify
```

Verification runs unit and integration tests, replays the PR #32 golden in a
fresh git KB, validates every packet and manifest hash, rebuilds the viewer,
and checks hostile text cannot escape the baked JSON island.

Read [SPEC.md](SPEC.md) for the two-page workflow, threat model, effort rules,
tradeoffs, and explicit deferrals. The merged implementation plan remains in
[`docs/implementation_plan.md`](docs/implementation_plan.md) as design history.
For the current empirical boundary, start with the
[`judge report`](docs/judge_report.md), then inspect the
[`claims audit`](docs/claims_audit.md),
[`adversarial self-review`](docs/adversarial_self_review.md), and
[`verification receipt`](docs/verification_receipt.md).
