# Epistemic PRs — change control for living knowledge bases

## Abstract

A knowledge base is not a document; it is a position that must survive new
evidence. Yet the tools we use to change one — a wiki edit, a file diff, an
agent writing markdown — record only which bytes moved. Nothing records what was
claimed, on what evidence, what nearby knowledge the change puts in doubt, or
who decided.

**An Epistemic PR makes a knowledge change reviewable.** A trigger — new
evidence, or a doubt — produces a packet: the semantic delta, byte-verbatim
grounding in pinned sources, a bounded scan of what else is affected,
deterministic checks, independent model reviewers, and a suggested disposition.
A human decides. The record is git-native and hash-bound.

We ran twelve live reviews across four knowledge bases. They found real defects
— a claim whose statement contradicted its own evidence, a headline number that
overstated what its source supports — and refused four of nine challenges with
grounded reasons. In four of the twelve the *reviewer itself* erred, twice by
citing text that does not exist in the cited paper; a byte comparison caught
every one, and none reached a merge suggestion.

> **Accepted means reviewed under the recorded protocol, not proven true.**

---

## 1. Why

Three problems make knowledge bases decay, and none of them is a diffing
problem.

**A file diff cannot express a claim.** Changing "attention explains
predictions" to "attention weights are weakly correlated with feature
importance" is a semantic act with a scope, an evidentiary basis, and
consequences. As a diff it is four changed lines.

**Evidence detaches from assertions.** A citation is a string. Nothing normally
checks that the quote is in the paper, that the paper says what the claim says
it says, or that two "independent" sources are not the same result counted
twice. When an agent writes the knowledge, nothing checks at all.

**Nothing knows what else is now wrong.** A knowledge base is a graph. Correcting
one claim can strand three others, and the strandings are silent.

These get worse as more knowledge is machine-written. The failure is not that a
model is wrong occasionally — it is that a wrong claim, once written, is
indistinguishable from a right one. It carries the same confident prose and no
record of what it rests on.

So the unit of change should not be a file. It should be an argument about the
knowledge, reviewable on its merits, with the evidence attached and the
consequences enumerated — and with a human, not a model, holding the pen at the
end.

---

## 2. How it works

### The pipeline

```text
   epr new <source>                    epr challenge <claim>
   "should this change                 "I think this claim
    what we hold?"                      is wrong"
          │                                   │
          ▼                                   │
   ┌─────────────┐                            │
   │  INGEST     │  fetch · pin bytes         │
   │             │  SHA-256 · bind identity   │
   └─────────────┘                            │
          └───────────────┬───────────────────┘
                          ▼
                 ┌─────────────────┐
                 │  1. PROPOSE     │  model · 1 call
                 │  semantic delta │  claims, evidence edges,
                 │  + grounding    │  verbatim quotes
                 └─────────────────┘
                          │
                          ▼  deltas applied deterministically, committed
                 ┌─────────────────┐
                 │  2. HARD CHECKS │  CODE · no model
                 │                 │  quotes verbatim? links resolve?
                 │                 │  coverage floor met? status valid?
                 └─────────────────┘
                          │
                          ▼
                 ┌─────────────────┐
                 │  3. IMPACT      │  model · 1 call
                 │  bounded ripple │  1 hop, 16 candidates:
                 │                 │  what else is now in doubt?
                 └─────────────────┘
                          │
                          ▼
                 ┌─────────────────┐
                 │  4. REVIEW      │  model · roles × samples
                 │  5 families     │  fresh samples per role;
                 │                 │  within-role majority = one raise
                 └─────────────────┘
                          │
                          ▼
                 ┌─────────────────┐
                 │  5. ADVERSARY   │  model · N passes
                 │  refute it      │  survived / weakened / refuted
                 └─────────────────┘
                          │
                          ▼
                 ┌─────────────────┐
                 │  6. AGGREGATE   │  CODE · no model
                 │  + disposition  │  a concern promotes only if TWO
                 │                 │  distinct roles raise it
                 └─────────────────┘
                          │
                          ▼
                    ┌───────────┐
                    │  PACKET   │  hash-bound, on branch epr/<id>
                    └───────────┘
                          │
                          ▼
                    ┌───────────┐
                    │  HUMAN    │  epr decide → merge | narrow |
                    │  DECIDES  │  request_changes | open_issue
                    └───────────┘
```

Stages 2 and 6 involve no model. Recall and arithmetic belong to code; judgment
belongs to models; authority belongs to the human. A model never merges, never
vetoes, and never edits your markdown — it emits semantic deltas that `epr`
applies deterministically.

### A worked example, start to finish

The eggs knowledge base held this claim:

> Moderate egg intake is associated with lower incident cardiovascular risk
> across prospective-cohort settings.

Its own evidence ledger carried one supporting study, **two contradicting**, and
one qualifying. Its identifier said the direction *varies*. The statement, the
identifier, and the evidence disagreed with each other.

```bash
epr challenge moderate-egg-cvd-association-direction-varies-by-setting \
  -m "The statement asserts lower risk across settings, but this claim's own
      evidence carries one supporting, two contradicting, and one qualifying
      item. Does the statement overstate what the cited evidence supports?"
```

Twelve model calls later ([the packet](#/case/kbrun-eggs-1)):

| Stage | What came back |
|---|---|
| Propose | One modify-delta rewriting the statement to *"Associations … vary across prospective-cohort settings rather than consistently indicating lower risk"*, with 4 grounding quotes |
| Hard checks | 6/6 pass — every quote found byte-verbatim in the pinned source text |
| Impact | 25 candidates scanned at 1 hop, **8 judged affected**, including two cohort claims and the sources they share |
| Review | 5 families across 3 roles × 3 samples — no concern promoted |
| Adversary | 1 refutation pass — the change survived |
| Suggested | **merge** |

The packet is on branch `epr/challenge-moderate-egg-cvd-association-direction`,
bound to its own hash. Nobody has merged it. `epr decide` is the only path to a
`DecisionRecord`, and a merge is a `--no-ff` git merge that records which packet
hash was accepted, by whom.

### What it costs

Effort is a preset over four independent axes. The default is `focused`.

| Preset | Roles | Samples/role | Adversary | Model calls |
|---|---:|---:|---:|---:|
| `focused` (default) | 1 | 1 | 0 | **3** |
| `thorough` | 3 | 3 | 1 | **12** |
| `adversarial` | 5 | 5 | 3 | **30** |

A no-change outcome skips impact and adversary, so a rebutted challenge is
cheaper than a substantiated one. Each stage retries once on a schema failure,
so billed calls run above these floors — the twelve reviews below cost 138 stage
runs across 197 attempts.

---

### What you can check yourself

| Property | What it means | Where to check |
|---|---|---|
| **Provenance binding** | Every quote is verified byte-verbatim against pinned source bytes. A quote that cannot be found is a hard failure, not a warning. | `uv run epr run pr32-clean --runner fake --effort thorough`, then read `checks.hard` |
| **Human authority** | Models never merge or veto. `epr decide` is the only path to a `DecisionRecord`, and merge is a `--no-ff` git merge bound to the packet hash. | `src/epr/gitops.py::decide`, and twelve undecided packets |
| **Bounded ripple** | Impact scanning is deterministic and hop-limited. Every packet records its roots, hop limit, candidate limit, and exclusions. | any packet's `scan` block |
| **Corroboration gate** | A model concern reaches the disposition ladder only when two distinct roles raise it independently. | `src/epr/aggregation.py`, and [eggs-2](#/case/kbrun-eggs-2) |
| **Compounding record** | Packets, decisions, and issues are hash-bound files inside *your* repository, so a later challenge can reuse them without treating old conclusions as settled. | `epr audit <merged-pr-id>` |
| **No silent failures** | Every recorded attempt is committed, including the ones that failed. | [the audit trail](#/study) |

---

## 3. Results: twelve live reviews

Twelve Epistemic PRs against the four knowledge bases — nine challenges, three
new sources, `codex` at `--effort thorough`. Every target and rationale was
committed **before** the run
([pre-registration](../demo/kb-runs/preregistration.json)), every packet is
committed exactly as the pipeline wrote it, and **none has been decided**.

| | |
|---|---|
| Challenges | 9 — five substantiated, **four rebutted** |
| New sources | 3 — each qualified a claim; none overturned one |
| Suggested | 6 merge, 4 request changes, 2 narrow |
| Opened | 8 new open questions |

### What the reviews found

[eggs-1](#/case/kbrun-eggs-1) is the worked example above: a statement
contradicting its own evidence ledger, corrected.

[eggs-2](#/case/kbrun-eggs-2) found that a headline `established` claim — eggs
raise LDL-C "on average" — states an **incomplete estimand**, because the trials
it rests on estimate contrasts against specific comparators, not an intrinsic
effect of eggs. The knowledge base already held that principle in a separate
methods claim; the review applied it to a claim that had escaped it.

[covid-1](#/case/kbrun-covid-1) is the one that cost us. The COVID base claimed
six analyses "of substantially the same dispute" span 23 orders of magnitude.
The review found the source supports the range but records that the analyses use
different categories, especially for priors — so part of that spread is analysts
answering different questions, not disagreeing about one. **This report
described the claim the same overstated way, and has been corrected.**

### The reviews refuse

A reviewer that only confirms the person asking is worthless. Four of nine
challenges returned `no_change` with grounded reasons.

[lhc-1](#/case/kbrun-lhc-1) rejected the framing outright. The challenge argued
an `established` claim resting on one source was over-strong, citing other
knowledge bases that require two. The review quoted the source, showed the claim
clears the contract it is actually governed by, and answered: *"Standards used
by unspecified comparable KBs do not override the contract provided for this
KB."*

[attn-3](#/case/kbrun-attn-3) refused more usefully. It **agreed** the challenge
was right — a claim was filed `contested` while its evidence was uniformly
supportive — then declined to act, because no defined status fits a narrowly
scoped claim with one peer-reviewed source and no recorded contradiction, and
promoting it would breach the coverage floor. It recorded the gap as an open
question rather than inventing a status to fill it.

### Hallucination is caught mechanically, not trusted away

The standard objection to an LLM reviewer is that it will cite something that
does not exist. **In these runs it did, twice**, and both times a byte
comparison stopped it.

| Run | What the reviewer did | What caught it |
|---|---|---|
| [lhc-2](#/case/kbrun-lhc-2) | argued a sound rebuttal, supported by a quote that is **not in the cited paper** | `quote-verbatim` |
| [attn-2](#/case/kbrun-attn-2) | fabricated a quote, **and** labelled a claim with a status the contract does not define | `quote-verbatim`, `status-evidence-lint` |
| [covid-1](#/case/kbrun-covid-1) | proposed a duplicate evidence edge — one source counted twice | `coverage-contract` |
| [eggs-3](#/case/kbrun-eggs-3) | proposed a duplicate evidence edge | `coverage-contract` |

Four of twelve packets carry a hard-check failure caused by the reviewer's own
output, and **all four are suggested `request_changes`, not merge**. The
invented status is the most dangerous of them: every coverage rule is keyed on
`status=established`, so a claim relabelled to a status outside the contract
would have quietly stopped being subject to its own evidence floor.

None of this depends on the model behaving. Quote verification is a byte
comparison against pinned source text and runs whether or not anyone suspects a
problem.

The model layer also polices itself, but only on corroboration. In
[eggs-2](#/case/kbrun-eggs-2) two *independent* reviewer roles caught the
proposal's rationale calling a source an "independent synthesis" when it updates
prior work — two roles agreeing is what promoted the concern and moved the
suggestion to `narrow`. A single role's objection is recorded without
escalating.

### Designed and live, on identical material

Upstream PR #32 added the "attention is not explanation" debate to the attention
wiki, and this repository ships a **designed** packet for it, built with both
Jain & Wallace and the Wiegreffe & Pinter rebuttal in hand.
[attn-1](#/case/kbrun-attn-1) ran the same material **live**, with only the
first paper.

It scoped its claim to "the NLP experiments reported by Jain and Wallace", filed
it `contested`, and opened the question of whether the finding survives *under
alternative definitions of explanation* — which is the rebuttal's thesis, named
without the paper in hand. Two independent executions produced that behaviour.
The designed examples here are not doing work the live system cannot.

### The knowledge under review

Governance is worth nothing over knowledge that is not worth reading, so the
knowledge is a deliverable too: [COVID origins](#/kb/covid-origins) (30 claims),
[LHC safety](#/kb/lhc-safety) (21), [Eggs & cholesterol](#/kb/eggs) (21), and
the [Attention wiki](#/kb/attention) (21) — the last written by other people and
adopted as it stands.

They are built crux-first. The COVID base does not try to settle the question;
it captures the structure of the disagreement — the competing hypotheses, the
cruxes each side turns on, and which evidence is load-bearing rather than
rhetorical.

**This knowledge was not produced by the review protocol,** and every origin
receipt records `through_epistemic_pr_protocol: false`. Three of the four were
built here by retrieving each source and pinning its bytes;
`tests/test_living_kbs.py` enforces that every link resolves, every quote is
byte-verbatim against the retrieved bytes, every raw file carries a matching
SHA-256 sidecar, and every declared DOI or PMID appears in its own document.
Failed retrievals are recorded rather than hidden.

The attention wiki is the counter-case, held to a weaker standard because it
earns one: pinned at an upstream commit, shipping no retrieved bytes of its own.
Its inherited debt is measured rather than tidied away — 26 dangling references,
26 of its 40 quotes unverifiable against its own source records, 18 of 21
`established` claims below the floor `epr init` writes. Those figures are pinned
in tests so the debt cannot quietly grow. That is what adopting a real knowledge
base costs, and the checks surface all of it on contact.

---

## 4. Inference-time scaling: knobs, ceilings, runners

Effort is four independent axes, not one dial. Presets set all four; a flag
overrides one axis and leaves the rest.

```bash
epr challenge claim:x --effort thorough                  # a named preset
epr challenge claim:x --effort thorough --samples 7      # one axis overridden
epr new paper.pdf --roles 5 --samples 5 --adversary 3 --hops 2 --candidates 64
epr new paper.pdf --reasoning-effort medium              # per-call, codex only
```

| Axis | Knob | What the compute buys | Ceiling |
|---|---|---|---|
| Reviewer roles | `--roles` | independent perspectives — the only thing that can promote a finding | **5**, the defined roles |
| Samples per role | `--samples` | variance reduction inside a role | unbounded |
| Adversary passes | `--adversary` | independent attempts to refute the change | unbounded |
| Scan breadth | `--hops`, `--candidates` | more of the KB considered for ripple | unbounded |

A fifth setting, `source_request_cap` — pinned raw texts one sample may pull
in — still scales with the preset and has no separate flag.

**The mechanism.** Samples inside a role vote against noise: fresh samples that
disagree yield no raise, and the dissent stays in the packet. Roles vote
against blind spots: a concern reaches the disposition ladder only when two
*distinct* roles raise the same keyed concern independently. So a single role
cannot escalate itself by sampling harder. That is the whole trade — compute
buys lower variance and independent corroboration, and nothing else.

**A concrete case: what the third role bought.** In
[eggs-2](#/case/kbrun-eggs-2) the reviewer proposed a correct fix, and its
rationale described a source as an "independent randomized-trial synthesis"
when that source explicitly updates prior work already cited on the claim —
counting one line of evidence twice. Two *distinct* roles caught it
independently. Because promotion requires two distinct roles, that is exactly
the threshold at which it became a finding, and the suggestion moved from merge
to **narrow**.

At `--effort focused` only one role runs, so a two-role corroboration is not
reachable at all: the objection could have been recorded, but nothing could have
promoted it. The extra compute did not make the reviewer smarter — it bought a
second, independent look, which is the only thing that can turn one reviewer's
suspicion into a finding that moves the disposition.

**The ceiling is real.** `--roles` stops at the five defined reviewer roles.
It is a ceiling, not a slider: past five, additional budget goes into samples,
adversaries, and breadth, which have no such bound. A sixth role is a genuine
extension point — `stages.CHECK_ROLES` plus a role brief — and it is a code
change, not a larger number.

**An overridden run is `custom`.** Change any axis and the packet records
`tier: "custom"`, never the preset it started from, alongside all four values.
A reader can always reconstruct what was actually bought.

**What compute cannot buy.** Authority: corroboration moves the deterministic
*suggestion*, and the DecisionRecord remains the human's. Truth: five roles
agreeing is five model opinions that agreed, which is why every promoted
finding carries its grounding and every dissent survives into the record.
Reasoning depth: that is `--reasoning-effort` (codex, `high` by default), a
separate knob that no effort tier touches.

**What we measured, and did not.** Six committed effort cells on fixed
fixtures, non-monotone. Those are observations on those fixtures, not a
precision curve, and we do not extrapolate from them. The argument above is a
design argument about the mechanism; the empirical scaling question is open and
listed in §8.

**Runners take the same knobs.** Only the worker changes.

| Runner | What is established here |
|---|---|
| `codex` | extensively live-tested — the flagship, the eggs challenge, and every live study arm |
| `claude` / `claude-code` | live-tested on the baseline reference arm (one recorded payload, tool-less, n=3), not on a full pipeline run |
| `fake` | the committed keyless replay the demo and `make verify` run on |
| `openrouter` | implemented and unit-tested against a mocked endpoint; **not live-tested here** |

---

## 5. It travels: use it on your own knowledge base

The demo runs on bundled fixtures. Adoption needs none of them.

```bash
cd your-kb
epr init                        # adopts in place
epr challenge <claim-id> -m "why do we believe this?"
epr view                        # browse your KB and its review register
```

`epr init` validates the `claims/ sources/ topics/` layout, creates
`.epistemic/`, writes `coverage.yaml` only when absent, never re-inits git, and
copies nothing. The whole contract — layout, frontmatter fields, what epr
writes, what it never touches — is one page:
[`docs/kb_contract.md`](kb_contract.md).

**Earned, not asserted.** We ran the stranger test: a KB hand-authored for the
test in a scratch directory outside this repository, sharing no file with our
fixtures — written by us, so it is a mechanics receipt rather than an
independent-adopter study — `epr` installed as a wheel through `uvx`, adoption plus a
live `epr challenge` end to end, with zero references to this repository's
fixtures. The review caught that the test KB's cited quote did not appear in
its own source body and suggested `open_issue` — a real defect in a KB written
minutes earlier. Receipt:
[`docs/verification/stranger-test-20260719.json`](verification/stranger-test-20260719.json).

**Why not a submodule.** "Install epr onto your KB" could have been literal,
but `--recursive` clones, hosting URLs, and broken offline replay would tax the
one thing judges are told to do: run it. The flagship KB ships as a git bundle
instead — one file, `git clone` it, inspect the real history.

---

## 6. Supporting evidence: does KB memory change the review?

The constructed study is the **mechanism check**, not the product. It asks one
narrow question: holding the change and the model fixed, does recorded KB
context change what the review finds?

Three scenarios, three arms, n=3 each, matched inputs bound by hash.

| Fixed thorough scenario | Ordinary | No KB memory | EPR + KB memory |
|---|---:|---:|---:|
| S1 · correlated independence | 0/3 | 0/3 | 0/3 |
| S2 · omitted undercutter | 0/3 | 0/3 | 1/3 via `full_context` |
| S3 · existing equivalent claim | 0/3 | 0/3 | **3/3 via `full_context`** |

![Three dots per arm show the fixed W3 target-catch counts. Only full-context EPR records catches: one of three in S2 and three of three in S3.](report_assets/w3-context-contrast.svg)

*Exact eligible-run counts from
[`demo/live-results.json`](../demo/live-results.json). Each dot is one run, not
a percentage or an inferred population rate. The
[figure builder](report_assets/build_report_plots.py) fails if the three
matrices are incomplete or no longer have three runs per arm.*

One strong contrast, one weak signal, one null — reported as they happened,
using one configured model (`gpt-5.6-sol`).

**What this does not establish:** general causal uplift, better human
decisions, or a population precision curve. Three constructed scenarios, one
model. S3 additionally carries a separate diff-visible scope concern, so it is
not defect-pure. In the four target-bearing W2 cases ordinary review caught 0/4
and EPR caught 4/4 — but every one of those catches was already visible in the
diff or the cited sources, so **W2 is review-structure evidence, not KB-memory
evidence**, and we label it that way rather than letting it inflate the
headline.

### Anchoring against a strong baseline

The judging bar is "meaningfully better than off-the-shelf deep research or a
top-of-range Claude Code investigation." Round 2 never tested that, so we did.

We replayed the **exact recorded payload bytes** of an S3 ordinary attempt —
loaded under its committed hash, worker tool-less, so nothing this repository
knows can leak in — through Claude Opus 4.8, n=3.

**The result is a markedly richer review that still misses the target.** Opus
returned 3/3 `request changes`, with three to four grounded findings per run
(nine across the three runs) against one in the single recorded codex ordinary
attempt: stance overreach, a dropped stability antecedent, an
energy-comparability drift, an omitted conclusion from the same abstract. All
of them real. None of them the target defect — that the candidate
duplicates an existing KB claim — because that fact appears in neither the diff
nor the cited source. It exists only in the KB.

That sharpens the thesis: on this scenario the missing signal was **recorded
context, not model capability**. Bounded honestly: one scenario, one payload,
three runs, adjudicated against a stated criterion, with the full reviews
committed so a reader can disagree.
([`demo/baseline-arm-results.json`](../demo/baseline-arm-results.json))

### The audit trail

All 91 attempts are committed and reachable: 63 recorded, 26 failed, 2 invalid.
No failure was discarded.

What publishes is decided by a rule rather than by us: a result counts only as
part of a complete matched matrix, which leaves 37 head-to-head rows and 6
complete effort cells. Thirteen EPR finals are excluded because the harness
omitted a raw-source copy and so manufactured a hard failure; they stay visible,
hash-bound, and labelled with the reason.

```bash
jq '{attempts: .attempt_count, statuses: .status_counts,
     eligible: (.eligible_rows|length), head_to_head: (.head_to_head_rows|length),
     matrices: (.matrix_status|map(select(.complete))|length),
     effort_cells: (.scaling_status|map(select(.complete))|length)}' \
  demo/live-results.json
```

---

## 7. How this maps to the brief's layers

- **Ingestion** — `epr new` fetches one ref, pins its raw bytes with SHA-256,
  and binds identity (an arXiv PDF must carry its own id in the document
  front). Deliberately thin; this is not an ingestion stack.
- **Structure** — markdown claims, sources, and topics with typed frontmatter,
  an entity link graph, and a `coverage.yaml` contract that deterministic
  checks enforce.
- **Assessment** — hard checks (quote verbatim, coverage arithmetic, graph
  bounds), independent model reviewers across five families, adversarial
  passes, and a deterministic suggestion ladder that aggregates them.
- **Consumption** — the viewer is a KB browser first and a review register
  second, and it ships as `epr view` for any conforming KB. That is the layer
  the brief asks for, and the reason the viewer is product rather than exhibit.

---

## 8. Boundaries and the next tests that matter

**Named and bounded, not hidden:**

- A timed first-reader study is not claimed. Browser acceptance *is* earned —
  four routes at two viewports, zero console messages, screenshots committed —
  and it caught a real rendering defect in the process.
- The effort cells are non-monotone observations on fixed fixtures, not a
  scaling curve.
- Cost and latency are reported only where recorded. The codex CLI returns no
  usage, so those fields stay `null` rather than being estimated.
- Twelve reviews on four knowledge bases surfaced three defects in `epr`
  itself, each now fixed with a regression test that fails without the fix. The
  system had not previously been run hard enough to find them.
- No human decision has been recorded for any of the twelve packets. The
  mechanism is demonstrated; the decision study is not.

**What would move this furthest, in order:**

1. **A human-decision study.** Does an Epistemic PR change what a reviewer
   decides, and how long it takes? Twelve packets are waiting on a decision;
   what is missing is n, and a comparison against reviewing the raw diff.
2. **A blind, outside-authored holdout.** The constructed study scenarios were
   written by us. The attention wiki was not, and the reviews run against it
   hold up, but a case whose *defects* we did not choose is the honest test.
3. **A motivated-human red team.** Adversarial robustness currently rests on a
   source-injection case and a fail-closed publisher, not on a human actively
   trying to get bad knowledge merged.
4. **Repeated scaling cells** across scenarios, if a precision claim is ever
   wanted.

---

## Three-minute judge path

```bash
uv sync && make demo
```

1. **Open a knowledge base** — claims with status and evidence, sources with
   reliability, connections as links. (~60s)
2. **Read its Epistemic PRs** — real reviews, each pre-registered, each
   undecided. [attn-2](#/case/kbrun-attn-2) is the one to read: the reviewer
   fabricated a quote and invented a claim status, and the checks caught both.
   (~60s)
3. **Then the evidence** — [the controlled study](#/study) for S1/S2/S3 with the
   boundary stated, and the audit trail beneath it. (~60s)

To exercise it yourself:

```bash
uv run epr run pr32-clean --runner fake --effort thorough   # offline, keyless
cd /some/kb-of-your-own && epr init && epr challenge <claim>
```

**Verification.** `make verify` regenerates the demo, replays the golden
pipeline in a fresh git KB, validates packet, manifest, and ledger hashes, runs
the full test suite, and rebakes the viewer.
`.venv/bin/python docs/report_assets/build_report_plots.py --check` re-derives
the figure from the ledger. Claim-by-claim backing is in
[`claims_audit.md`](claims_audit.md); boundaries live in
[`verification_receipt.md`](verification_receipt.md) and
[`adversarial_self_review.md`](adversarial_self_review.md). The protocol,
threat model, and kill criteria are in [`SPEC.md`](../SPEC.md).

A local review can miss what only the knowledge base remembers — and on S3 a
strong general model, given the same bytes, still missed it. Putting that memory
into the review changed the result. That is worth building on, and it is not yet
a general uplift claim.
