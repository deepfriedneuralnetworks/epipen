# Epistemic PRs — change control for living knowledge bases

**What this is.** A protocol and a working tool that turn a change to a
knowledge base into a reviewable object: what changed, on exactly what
evidence, which nearby knowledge is now in question, what the checks found, and
what remains unresolved. Models propose and scrutinize; a human decides. The
record is git-native and hash-bound.

> **Accepted means reviewed under the recorded protocol, not proven true.**

**Where to start.** `uv sync && make demo` bakes one self-contained
`dist/index.html` with no API key. It opens on four knowledge bases. Open any
one and its **Epistemic PRs** tab holds real reviews — twelve of them, each
pre-registered before it ran, none of them decided.
[The controlled study](#/study) sits one quiet link away.

---

## 1. Twelve live reviews

Twelve Epistemic PRs were run against the four knowledge bases — nine
challenges, three new sources, `codex` runner at `--effort thorough`. Every
target and rationale was committed before the run, every packet is committed
exactly as the pipeline wrote it, and **none has been decided**.

| | |
|---|---|
| Challenges | 9 — five substantiated, **four rebutted** |
| New sources | 3 — ingested with pinned bytes; each qualified a claim, none overturned one |
| Suggested | 6 merge, 4 request changes, 2 narrow |
| Cost | 138 stage runs, 197 attempts |

### The failure everyone expects is caught mechanically

The standard objection to an LLM reviewer is that it will cite something that
does not exist. In these runs it did — twice — and both times a deterministic
check stopped it before it reached a disposition.

In [lhc-2](#/case/kbrun-lhc-2) the reviewer argued a well-reasoned rebuttal and
supported it with a quote that is not in the cited paper. In
[attn-2](#/case/kbrun-attn-2) it fabricated a quote *and* labelled a claim with
a status the contract does not define — a status that would have exempted the
claim from the evidence floor every coverage rule is keyed to.
[covid-1](#/case/kbrun-covid-1) and [eggs-3](#/case/kbrun-eggs-3) each proposed
a duplicate evidence edge.

Four of twelve packets carry a hard-check failure caused by the reviewer's own
output, and every one of those four is suggested `request_changes` rather than
merge. None of this depends on the model behaving: quote verification is a byte
comparison against pinned source text, and it runs whether or not anyone
suspects a problem.

The model layer also polices itself, but only on corroboration. In
[eggs-2](#/case/kbrun-eggs-2) two independent reviewer roles caught the
proposal's rationale calling a source an "independent synthesis" when it updates
prior work; two roles agreeing is what promoted the concern and moved the
suggestion to `narrow`. A single role's objection is recorded without
escalating.

### The reviews refuse

A reviewer that only ever confirms the person asking is worth nothing. Four of
nine challenges came back `no_change` with grounded reasons.

The sharpest is [lhc-1](#/case/kbrun-lhc-1). The challenge argued that an
`established` claim resting on one source was over-strong, citing other
knowledge bases that demand two. The review quoted the source, showed the claim
clears the contract it is actually governed by, and rejected the comparison:
*"Standards used by unspecified comparable KBs do not override the contract
provided for this KB."*

[attn-3](#/case/kbrun-attn-3) refused more interestingly. It agreed the
challenge was correct — a claim was filed `contested` while its evidence was
uniformly supportive — then declined to act, because no defined status fits a
narrowly scoped claim with one peer-reviewed source and no recorded
contradiction, and promoting it would breach the coverage floor. It recorded the
gap as an open question instead of inventing a status to fill it.

### What the reviews found

The substantiated challenges are corrections a careful reader would want.

[eggs-1](#/case/kbrun-eggs-1) is the cleanest: a claim asserting moderate egg
intake *is associated with lower* cardiovascular risk, while its own evidence
ledger held one supporting, two contradicting, and one qualifying item, and its
identifier said the direction *varies*. The statement now matches its evidence.
[eggs-2](#/case/kbrun-eggs-2) found a headline claim that eggs raise LDL-C "on
average" states an incomplete estimand, because the trials estimate contrasts
against specific comparators.

[covid-1](#/case/kbrun-covid-1) is the one that cost us something. The COVID
base claimed six analyses "of substantially the same dispute" span 23 orders of
magnitude. The review found the source supports the range but records that the
analyses used different categories, especially for priors — so the span partly
measures analysts answering different questions. **This report described that
claim the same overstated way, and has been corrected.**

### Designed and live, on identical material

Upstream PR #32 added the "attention is not explanation" debate to the attention
wiki, and this repository ships a **designed** packet for it built with both
Jain & Wallace and the Wiegreffe & Pinter rebuttal in hand.
[attn-1](#/case/kbrun-attn-1) ran the same material **live**, with only the
first paper.

It scoped its claim to "the NLP experiments reported by Jain and Wallace", filed
it `contested`, and opened the question of whether the finding survives *under
alternative definitions of explanation* — which is the rebuttal's thesis, named
without the paper. Two independent executions produced that behaviour, so it is
not a sampling artifact. The designed examples in this repository are not doing
work the live system cannot.

---

### The knowledge under review

Governance is worth nothing over knowledge that is not worth reading, so the
knowledge is a deliverable too. There are four knowledge bases — one for each
case in the brief, plus one written by other people:

- [COVID origins](#/kb/covid-origins), 30 claims
- [LHC safety](#/kb/lhc-safety), 21 claims
- [Eggs & cholesterol](#/kb/eggs), 21 claims
- [Attention wiki](#/kb/attention), 21 claims — external prior art, adopted as
  it stands

They are built crux-first. The COVID base does not try to settle the question;
it captures **the structure of the disagreement** — the competing hypotheses,
the cruxes each side's conclusion turns on, which evidence is load-bearing
rather than rhetorical, and why
[six published analyses land 23 orders of magnitude apart](#/kb/covid-origins/claims/six-origin-estimates-span-twenty-three-orders).
`status: contested` does real work there, and dissent is preserved rather than
averaged away.

**This knowledge was not produced by the review protocol,** and every origin
receipt records `through_epistemic_pr_protocol: false`. Three of the four were
built here by retrieving each source and pinning its bytes. What
`tests/test_living_kbs.py` enforces on those, rather than asserts: every link
resolves, every evidence quote is byte-verbatim against the bytes actually
retrieved, every raw file carries a provenance sidecar whose SHA-256 matches,
every declared DOI or PMID appears in its own document, and the counts in each
receipt reconcile with disk. Failed retrievals are recorded rather than hidden —
publisher 403s, anti-bot responses, and three video caption attempts that
returned nothing. No video is quoted as if its text had been read.

The attention wiki is the counter-case, and it is held to a weaker standard
because it earns one: written by other people, pinned at an upstream commit, and
shipping no retrieved bytes of its own. Its inherited debt is measured rather
than tidied away — 26 dangling references, 26 of its 40 evidence quotes
unverifiable against its own source records, and 18 of 21 `established` claims
below the two-source floor `epr init` writes. Those figures are pinned in tests
so the debt cannot quietly grow. That is what adopting a real knowledge base
costs, and the checks surface all of it on contact.

---

## 2. Properties a judge can check by running the code

| Property | What it means | Where to check |
|---|---|---|
| **Provenance binding** | Every quote is verified byte-verbatim against pinned source bytes. A quote that cannot be found is a hard-check failure, not a warning. | `uv run epr run pr32-clean --runner fake --effort thorough`, then read `checks.hard` |
| **Human authority** | Models never merge or veto. `epr decide` is the only path to a `DecisionRecord`; merge is a `--no-ff` git merge bound to the packet hash. | `src/epr/gitops.py::decide`, and twelve undecided packets |
| **Memory in review** | Full-context review receives recorded KB context, not only the diff. This is the mechanism the study isolates. | [§4](#/study) and `demo/live-results.json` |
| **Bounded ripple** | Impact scanning is deterministic and hop-limited; each packet records roots, hop limit, candidate limit, and exclusions. | any packet's `scan` block |
| **Compounding records** | Packets, decisions, and issues are hash-bound files inside *your* repository, so a later challenge can reuse them without treating old conclusions as settled. | `epr audit <merged-pr-id>` |
| **Bounded effort** | Four independent scaling axes, each an exposed CLI knob. More compute buys noise reduction and independent corroboration; promotion still requires two distinct roles, and authority still requires a human. | §6 |
| **Adoption** | The CLI runs on a knowledge base outside this repository that shares no file with our fixtures. | §3 |

---

## 3. It travels: use it on your own knowledge base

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

## 4. Supporting evidence: does KB memory change the review?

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

## 5. How this maps to the brief's layers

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

## 6. Inference-time scaling: knobs, ceilings, runners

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
listed in §7.

**Runners take the same knobs.** Only the worker changes.

| Runner | What is established here |
|---|---|
| `codex` | extensively live-tested — the flagship, the eggs challenge, and every live study arm |
| `claude` / `claude-code` | live-tested on the baseline reference arm (one recorded payload, tool-less, n=3), not on a full pipeline run |
| `fake` | the committed keyless replay the demo and `make verify` run on |
| `openrouter` | implemented and unit-tested against a mocked endpoint; **not live-tested here** |

---

## 7. Boundaries and the next tests that matter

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
   undecided. [attn-2](#/case/kbrun-attn-2) is a good one: the reviewer
   fabricated a quote and invented a claim status, and the checks caught both.
   (~60s)
3. **Then the evidence** — ["Controlled study & evidence"](#/study) for S1/S2/S3
   with the boundary stated, and the audit trail beneath it. (~60s)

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

The conclusion is the same as the opening. A local review can miss what only
the knowledge base remembers — and on S3 a strong general model, given the same
bytes, still missed it. Putting that memory into the review changed the result.
That is worth building on, and it is not yet a general uplift claim.
