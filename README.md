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

This regenerates eleven committed packets across nine exhibits using
schema-validated FakeRunner outputs, bakes one self-contained
`dist/index.html`, and opens it when the platform permits. No API key, server,
frontend build, or network is required.

Start with **PR #32 · faithful synthesis**. In about three minutes you can:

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
semantic-projection diff and the same cited-source bundle as the protocol; the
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

Live Codex runs send the assembled prompt and cited source material to the
configured Codex service. The offline demo does not.

## What to notice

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
- **One real case KB:** LHC uses 11 discovered primary/institutional records,
  nine pinned raw abstracts with SHA-256 provenance, six claims, and three
  topics. Two inaccessible CERN records are logged as skipped. Eggs remains a
  deliberately bounded estimand-split attempt, not a complete case KB.
- **Both doors and every suggestion:** the keyless rail includes new evidence,
  a corrective challenge, and Merge / Narrow / Request Changes / Open Issue.

`demo/results.json` shows direct rows—findings caught and unsupported blockers
gained—rather than a composite truth score. These are worked examples, not a
measured uplift estimate. The six ordinary-review comparison artifacts under
`demo/recorded-baselines/` were recorded with live Codex on the same bundled
semantic-projection diff and source inputs; their provenance is explicit and
their outputs remain examples, not efficacy measurements.

The committed clean-control experiment fixes the semantic projection and runs
five independent live Codex reviews: 5/5 suggested Merge, with no hard
failures, promoted concerns, or unsupported blockers. A separate fresh
full-pipeline Codex run (proposer through adversary) also suggested Merge with
all six hard checks passing; its exact packet is committed at
`demo/live/pr32-full-pipeline.json`. This is reliability evidence for one
worked input, not an uplift claim and not a human merge decision.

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
  ephemeral sessions, and effort mapped to low/medium/high reasoning.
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
