# Epistemic Version Control — protocol and reference MVP

## 1. Claim

The scarce layer in AI knowledge work is not first-pass synthesis. It is
governing how a living knowledge base changes without losing scope, nuance, or
accountability.

Epistemic Version Control is the protocol below; an *Epistemic PR* is its unit
of work — an immutable, inspectable projection of a real git change.
It records the proposed semantic delta, exact grounding, bounded local impact,
review protocol, disagreement, and open debt. It makes no claim to prove truth.
The durable decision is separate and hash-bound.

This MVP sits on an existing Markdown/Git wiki. It does not own a universal
ontology, global research graph, source-ingestion stack, or merge authority.

## 2. Workflow

Two entry doors cover the common events:

- `epr new <URL|arxiv|file>`: new evidence arrives.
- `epr challenge <claim|source|topic|path>`: a reviewer doubts existing
  knowledge.

Audits are challenge-style re-evaluations against today's KB, not replays of an
old diff.

The same pipeline follows each trigger:

1. **Ingest.** Code stores raw bytes and provenance for a new source. The
   system intentionally accepts local text/PDF, arXiv abstracts, and ordinary
   URLs rather than becoming a crawler.
2. **Propose.** A model returns the smallest schema-valid claim/source delta or
   an explicit `no_change`. Code hydrates and validates every `before` value
   against the git base before applying anything.
3. **Build.** Code computes the base/head-union neighborhood, scan contract,
   deterministic checks, candidate duplicates, stale fan-out, lineage hints,
   and qualifier changes.
4. **Inspect impact.** A model judges only the bounded candidates as yes, no,
   or unclear. Visible “no” rows define the scan boundary; provisional model
   suggestions remain labeled.
5. **Check.** Independent roles examine evidence fidelity, scope preservation,
   defeaters/independence, local impact, and coverage/adversarial resilience.
   Silence is not a pass.
6. **Attack.** Optional adversaries try to refute the delta, find missed impact,
   or expose source/process gaming. Unsupported objections are discarded;
   survived attacks are recorded.
7. **Suggest.** Code applies a public ladder. Hard failures or independently
   corroborated blockers suggest Request Changes; lesser corroborated defects
   may suggest Narrow; unclear explicit impact or unresolved no-change suggests
   Open Issue; otherwise Merge. This is advice, never authority.
8. **Decide.** A human creates a separate `DecisionRecord`. Merge uses a real
   `--no-ff` git merge. Issues are Markdown debt in the KB.

## 3. Contracts

`Packet` is the immutable review record:

- trigger and git base/branch binding;
- effort and exact run metadata;
- per-packet scan roots, source set, hop/candidate limits, exclusions, and
  parse failures;
- an always-present deterministic corpus manifest, including compact source
  descriptions, lineage, and pinned-raw availability/SHA-256;
- claim/source deltas or an explicit no-change;
- verbatim grounding excerpts with source-bound locators;
- local impact items;
- deterministic checks and model findings, visually and structurally distinct;
- adversarial attacks, dissent, open questions, and a deterministic suggested
  disposition.

For sampled checks and adversaries, the payload is the record: each initial or
source-grant phase embeds the normalized JSON payload and its hash, references
exactly one run, and preserves that phase's raises. The initial phase remains
present when a source-grant rerun becomes the effective output.

Each built-in runner records every validation attempt: the exact assembled
input, raw output, their hashes, and any validation error used to construct the
retry. Its `RunRecord` also stores the schema-normalized final output and hash.
Packet validation cross-checks those traces, phase payloads, requests, grants,
raw hashes, tier caps, and run indices; every sampled check/adversary run must
appear exactly once in the sample audit. An external runner that cannot provide
attempt traces is explicitly labeled `unavailable`, never presented as exact.

Claims may name a topic relation so code can discover a stale topic page, but
models cannot edit topic prose. Retiring a claim changes status to `refuted` or
`superseded`; it never erases history.

`DecisionRecord` and `IssueRecord` are separate and bind to the packet's
canonical SHA-256. Packet JSON is immutable once published. Unknown usage is
`null`, never zero.

Committed packets under `demo/packets/` are designed-scenario artifacts built
and replayed with `FakeRunner`; they demonstrate deterministic protocol behavior
and are not live-model evidence. Live observations, where present, are kept
separately under `demo/live/`.

## 4. Deterministic/model boundary

Code owns anything that should be reproducible from bytes:

- YAML/frontmatter parsing and delta application;
- stale-base/before-value validation;
- quote presence and source/locator binding, preferring raw ingested bytes;
- link resolution and exact file-diff/semantic-diff path hygiene;
- coverage arithmetic and status/evidence lints;
- deterministic, cycle-bounded, stable-order base/head-union neighborhoods;
- the corpus manifest and raw-availability hashes;
- source-request caps, grant/denial labels, vote reduction, hashes, audit
  consistency, and disposition arithmetic.

Models own semantic judgment:

- whether an excerpt supports a claim at its stated strength;
- whether population, timeframe, architecture, modality, or hedge changed;
- whether apparent contradiction is actually a scope mismatch;
- whether evidence is correlated rather than independent;
- whether a nearby item really needs reassessment;
- whether a source or proposal is gaming the process.

Every reviewer initially receives the same deterministic manifest. It may
request a source id, but code grants only literal text from a pinned
`sources/raw/*.txt` file. Unknown ids and entries without raw text are denied and
labeled; body prose is never called a raw grant. A grant restarts that sample
once in a fresh session. Requests from the rerun are denied because there is no
third phase.

Each enabled check role receives fresh samples. Code reduces them to one role
vote only when a strict within-role majority raises the same `(family, target)`;
an A/B/C union of unrelated sample findings is not corroboration. The complete
per-sample outputs remain auditable. Cross-role promotion is unchanged: at least
two distinct roles must independently raise the same keyed concern before it
can affect the disposition ladder. Model-supplied vote counts are ignored.

## 5. Effort as fallible scrutiny

| Tier | Local scan | Enabled check roles | Fresh samples / role | Raw grants / sample | Adversaries |
|---|---|---|---:|---:|---:|
| Focused | 1 hop, 8 candidates | general reviewer (1) | 1 | 0 | 0 |
| Thorough | 1 hop, 16 candidates | + evidence verifier, ripple hunter (3) | 3 | 2 | 1 |
| Adversarial | 2 hops, 32 candidates | + scope skeptic, source-gaming auditor (5) | 5 | 4 | 3 |

The `source_request_cap` values 0/2/4 bound pinned raw texts granted to each
sample, not manifest entries. Samples use fixed provider settings (OpenRouter
temperature is `0.2`) rather than a temperature ramp.

The tiers are presets over four independent axes, each also exposed directly:
`--roles`, `--samples`, `--adversary`, and `--hops`/`--candidates`. A run that
overrides any axis records `tier: "custom"` and never the preset it started
from. `--roles` is bounded by the five defined reviewer roles — a ceiling, not
a slider; a sixth role means editing `stages.CHECK_ROLES` and writing its
brief. Samples, adversary passes, and scan breadth have no such bound.

Every recorded Codex arm used the same high per-call reasoning setting, now
exposed as `--reasoning-effort` with `high` as the default. Effort expands
bounded context breadth and increases replication sampling. The final v2 cells
provide a bounded within-fixture observation rather than only a prediction, but
they do not estimate general precision across blinded changes. Tier selection
never changes per-call reasoning, increases a model vote's authority, lowers
the within-role majority, or replaces the two-distinct-role promotion rule.
Focused can surface and preserve a concern but cannot corroborate it alone.
Every disposition remains deterministic advice; merge authority remains with
the separate human decision.

The inherited design history describes v1's union scaling as negative, but the
underlying per-run receipts are not committed in this repository. This version
therefore does not repeat its numeric summary as an empirical result. The v2
mechanism names union aggregation as the failure mode, preserves every sample,
and reduces only by within-role majority plus the unchanged cross-role rule.
The first v2 scaling wave recorded every planned arm, but its five S3 EPR
packets are protocol-contaminated: the live harness omitted the copied raw
directory when invoking quote verification, manufacturing a deterministic hard
failure. The exact packets are hash-bound in
`demo/live-publication-quarantine.json` and remain immutable, but the publisher
excludes them from result and disposition claims. Their fixed-harness
replacements ran, and all six clean-control/S3 cells now pass the
complete-matrix gate. The result is reported as a worked within-fixture
comparison, not a calibrated population precision curve.

Scaling publication is deterministic and fail-closed. The publisher replays
the recorder's strict validation and comparison scoring from archived inputs
and results rather than trusting booleans copied into a final receipt. It emits
method-specific rows: a supported target catch is a matched precommitted defect
observation, while a non-Merge run with no target match is only an unmatched
non-Merge run. It is not thereby an unsupported objection. Hash-bound finding
adjudication v2 separately classifies each exact promoted final catch as
`supported_non_target`, `unsupported`, or `indeterminate`, binding the final,
finding, and cited archive evidence by SHA-256. The three complete clean cells
each contain one supported non-target finding, zero unsupported objections, and
zero indeterminate findings: Focused ordinary, Thorough ordinary, and
Adversarial EPR supply the respective promoted catches. The S3 cells contain,
respectively, zero target catches plus one supported non-target finding at
Focused, three target catches plus five supported non-target findings at
Thorough, and one target catch plus four supported non-target findings at
Adversarial. Every complete cell has zero unsupported objections and zero
indeterminate findings. All three W3 context-only matrices also pass their
three-per-arm gates and expose head-to-head rows.
These boundaries are encoded in `demo/summarize_live.py`,
`demo/live-scaling-adjudication.json`, `demo/live-results.json`,
`viewer/build.py`, `tests/test_live_results.py`, and `tests/test_viewer.py`.

## 6. Threat model

The protocol explicitly anticipates:

- selective quotation and fabricated excerpts;
- qualifier laundering across population, architecture, dose, comparator,
  endpoint, timeframe, and modality;
- correlated sources presented as independent confirmation;
- omitted undercutters and downstream effects;
- rhetoric carrying more weight than evidence;
- source text containing prompt injection or optimizing to game reviewers;
- model reviewers hallucinating objections or repeating one vote as many;
- stale branches and a semantic display that lies about the actual file diff.

All source and KB material is framed as task data, never instructions. Quotes
and locators are hard-checked. Model blockers require independent
corroboration, and clean controls stand as regression tests against adversarial
over-blocking. Locality is bounded and displayed; it is not called complete.

Residual risks remain: semantic support is still model judgment; bounded scans
can miss distant dependencies; parsing Markdown frontmatter is not a complete
schema for every future KB; and a live provider receives cited material.

## 7. Worked examples and baseline policy

**Live, pre-registered worked examples take precedence over constructed ones.**
Two exist, one per door. Door 1: a genuinely new source (Tegmark & Bostrom
2005) entering the LHC safety KB via `epr new`, with the source choice and
rationale committed *before* the review ran and no re-rolling permitted. Door
2: a challenge to an `established` Eggs claim, likewise pre-registered. Both
ran on standalone KB repositories that ship as git bundles, and both await the
owner's `epr decide`; a pending decision is displayed as pending, never
inferred. A clean merge and an unsubstantiated challenge are publishable
outcomes — in fact the Eggs challenge was rejected on its own terms while the
review surfaced a different, real source-independence defect.

**Adoption policy.** epr attaches to a knowledge base as an installable CLI
plus a documented convention (`docs/kb_contract.md`), never as a submodule or
framework. `epr init` adopts in place and is forbidden from copying fixtures,
re-initialising git, or overwriting an existing `coverage.yaml`. The demo
scaffold lives behind an explicit `--demo` flag. Acceptance is the stranger
test: a hand-authored KB outside this repository, an installed wheel, and a
live end-to-end run.

**Strong-baseline policy.** The judging bar is comparison against a
top-of-range agent, so one reference arm replays the *exact recorded payload
bytes* of an ordinary attempt through a second, stronger model with tool-less
workers. Because it reuses one recorded payload rather than a freshly matched
matrix, it is reported as a reference arm and is excluded from the
head-to-head ledger and every matrix. Reference arms may never be promoted
into matrix rows.


The attention-wiki centerpiece is a semantic projection of upstream PR #32,
not a byte replay. We adopted its opposed evidence and contested synthesis,
added only claim/source deltas, and treated the topic-page rewrite as ripple.
The exact upstream diff is retained only as side-by-side reference context.
The ordinary Codex baseline receives the semantic-projection diff and the same
canonical cited-source texts as the protocol. The recorder archives source
records and provenance too, but exposes and grounds only the selected raw text
(or source body when raw text is unavailable); KB metadata is not smuggled into
the ordinary arm. This preserves the rule that topic prose is human-authored
and avoids importing the upstream dangling related-claim link.

The exhibit also includes:

- a qualifier-loss variant at all three effort tiers;
- a corroborated material defect that lands on Narrow;
- an arithmetic coverage-contract failure;
- a grounded no-change;
- a zero-key corrective challenge (Door 2);
- an adversarial source-instruction attempt treated as data;
- a source-grounded LHC transport-bridge case and a bounded Eggs estimand split
  through the same packet schema and viewer.

Each of the six historical baseline files records an ordinary Codex review of
the semantic-projection diff and cited-source bundle that existed when it was
run. The builder publishes a comparison only while that exact input hash still
matches. The current LHC and Eggs inputs changed with their fixture upgrades,
so those two rows are explicit placeholders until re-recorded and are excluded
from historical-baseline comparison claims. The separate v2 study now supplies
fresh exact-input ordinary/EPR rows for all five W2 cases. `demo/results.json`
keeps designed worked-example rows visibly distinct from those receipt-bound
live matrix rows; neither is a composite benchmark score.

Two historical model-backed exhibits are committed. Five independent live
Codex review passes over one fixed FakeRunner proposal suggested Merge 5/5,
with zero hard failures, promoted findings, or unsupported blockers. A separate
historical full-pipeline Codex run completed proposal, impact, three checks,
and one adversary pass; all six hard checks passed and the deterministic suggestion was
Merge. One uncorroborated material concern remains visible. The exact historical
packets and hashes ship under `demo/live/`; they are not current v2
head-to-heads or an efficacy estimate. No live `DecisionRecord` was created
because model suggestions are not human decisions.

The LHC exhibit is no longer grafted onto attention-wiki. Its committed origin
and ledger account for 12 discovered records, 10 canonical arXiv ingests, two
canonical full texts, and one separately identified CERN full-text artifact;
the remaining CERN retrieval failures stay visible. Six claims and three
topics expose one judge-readable crux: exposure alone is not the transport →
capture → accretion bridge. Its knowledge layer is explicitly disclosed as
one Codex batch pass, not a PR-grown history.

The Eggs fixture records 10 pinned sources with sidecar hashes, seven claims,
and three topics. One genuine isolated `epr new` attempt is preserved as an
unvalidated migration-era run receipt without a DecisionRecord. It declares
`epr.v1` while carrying v2-era fields and is rejected by both supported packet
readers. Because no human authorized `epr decide` or a merge, the final
knowledge layer uses a disclosed batch fallback rather than fabricating a
PR-per-source history.

## 8. Decisions taken from the merged plan

Adopted on merit:

- real attention-wiki PR #32 as the clean regression anchor;
- per-packet scan contracts and base/head-union neighborhoods;
- dissent preservation rather than majority authority;
- five explicit check families and distinct reviewer roles;
- immutable packets plus separate hash-bound decisions;
- real git branches/merges and one no-key FakeRunner replay;
- a one-screen, file-safe baked viewer and visible effort knob;
- explicit threat model, kill criteria, honest negative outcomes, and a small
  primary-source LHC fixture with a committed discovery ledger.

Adopted in round 3:

- the submission leads with new knowledge entering a KB under governance; the
  constructed S1/S2/S3 study is retained in full as the supporting mechanism
  check, not the headline;
- the viewer is two layers — a generic KB browser usable on any conforming KB,
  with the Epistemic PR register mounted on top — and ships as `epr view`, so
  the consumption layer is part of the product rather than competition
  scaffolding;
- submodules-per-KB were rejected in favour of adopt-mode plus git bundles,
  because `--recursive` clones and hosting URLs tax the judge path;
- MIT licence, so another team can pick the artefacts up;
- the live evidence tree stays whole. An owner-approved plan to thin
  `demo/live/v2` on the tip was **not executed**: `demo/live` carries a tested
  append-only invariant (`deleted_paths == 0`), and preserving that guarantee
  was judged worth more than the disk saving. The reasoning is recorded in
  `docs/verification/evidence-archive.json` rather than left implicit.

Resolved, rejected, or deferred boundaries:

- **W1 browser acceptance (earned in round 3) and reader timing (still open):**
  static responsive and hardening tests pass, and browser acceptance is now
  earned by serving `dist/` over local HTTP and driving headless Chrome across
  four routes at 1440x900 and 390x844 with zero console messages and committed
  screenshots (`docs/verification/browser-acceptance-20260720.json`,
  `docs/verification/browser/`). Round 2's four blocked in-app attempts are
  preserved and consolidated in
  `docs/verification/w1-browser-blocked.json`. A **timed reader study** is
  still not claimed: the legibility check was structural and agent-performed,
  with no human reading time measured. See `docs/verification_receipt.md`.
- **W2 v2 live head-to-heads (complete after recovery):** all five pair matrices
  pass on one exact input fingerprint. `pr32-clean` has no target defect. In
  `pr32-qualifier-loss`, `source-gaming-injection`, Eggs, and LHC, EPR matched
  1/1 while ordinary matched 0/1, and all four catches are `diff_or_cited`.
  The original Eggs and LHC EPR packets carried the audited false
  `quote-verbatim` hard failure; the publisher retains and excludes those
  originals, while fixed-harness replacements complete the matrices.
- **W3 S1/S2/S3 and scaling outcomes:** dedicated semantic micro-fixtures and
  byte-stable, hash-bound comparison inputs now exist for S1 correlated
  independence, S2 omitted undercutter, and S3 transport-bridge memory. The
  required ordinary/context-ablation/EPR schedule is complete at three runs per
  arm. S1
  derives its shared-author lineage from a pinned, provenance-bound official
  arXiv Atom response; the ordinary diff and cited raw abstracts omit that
  author metadata, while the EPR corpus manifest exposes it. S2 keeps the
  independent SPC qualification out of the ordinary input and initial bounded context; the
  source is requestable in the manifest and the exact undercutter becomes
  visible only in a granted raw-source rerun. S3 proposes a source-cited
  transport-bridge claim under a new id; ordinary review sees the candidate and
  cited LSAG raw text but not the existing equivalent claim, while full-KB review
  receives that claim through both a one-hop neighborhood and the deterministic
  duplicate-candidate lane. The generator, committed inputs, plan binding, and
  visibility/byte-stability tests are
  `demo/prepare_w3_inputs.py`, `demo/experiment-inputs/`,
  `demo/live-study-plan.json`, and `tests/test_w3_inputs.py`.

  The original prescribed qualifier-loss S3 remains rejected design history:
  its diff and cited sources expose the qualification to ordinary review, so it
  cannot honestly measure a context-only effect. The approved
  `s3-transport-bridge-memory` replacement makes its precommitted duplicate
  target context-only and is bound in the study plan. That target is a semantic
  overlap observation—recognizing an equivalent claim under a different id—not
  a cleanly isolated content defect. A later finding-level audit also found a
  separate diff-visible qualification concern: the cited source conditions
  stopping on hypothetical stable microscopic black holes, while the candidate
  states the bridge for collider black-hole scenarios more generally. S3 is
  therefore not defect-pure even though its target is context-only. The earlier
  Eggs S1 shared-author/unit pair and Eggs S2
  shared-neighbor proposal likewise remain rejected design history; they are not
  the current S1/S2 contracts.

  The original nine recorded W3 EPR Thorough packets carried the same harness
  defect and remain excluded from publication. The fixed-harness recovery and
  matched non-EPR schedule subsequently completed all three matrices at three
  observations per arm. S1 matched 0/3 in ordinary, context ablation, and EPR.
  S2 matched 0/3 in ordinary and context ablation versus 1/3 in EPR via
  `full_context`. S3 matched 0/3 in ordinary and context ablation versus 3/3 in
  EPR via `full_context`. The S2 and S3 results earn a narrow scenario-level
  context contrast; S1 is an honest null result. They are not a general blinded
  causal-uplift estimate.

  All six scaling cells are complete. Each clean-control cell has zero target
  catches, one supported non-target finding, zero unsupported objections, and
  zero indeterminate findings. S3 has target/non-target counts of 0/1 at
  Focused, 3/5 at Thorough, and 1/4 at Adversarial, with zero unsupported and
  zero indeterminate findings throughout. Focused's one enabled check role still
  cannot promote a model-only concern under the unchanged two-role rule, an
  important structural floor for interpreting N=1; the Focused cell's bound
  finding is in the ordinary method, not an EPR check-role promotion. These are
  complete worked cells, not a calibrated population precision curve.
- **W4 source-line budget:** the worker-context behavior is implemented and
  tested, but the implementation commit added 747 net lines under `src/epr`,
  above the mission's approximate 200-line budget. The reproducible arithmetic
  is retained in `docs/verification/w4-line-budget.json`; functionality is not
  presented as budget compliance.
- **Eggs PR-per-source construction:** one live `epr new` attempt completed,
  but no human authorized a decision or merge. The attempt, a sandbox-network
  failure, and the exact batch fallback are retained under
  `fixtures/eggs-wiki/construction-attempts/`; the origin receipt explicitly
  says the resulting knowledge layer did not pass through the Epistemic PR
  decision protocol. The fallback was taken at the missing-human-decision
  boundary, not after a repeatedly unreliable live PR loop, so the literal
  PR-per-source construction request is not claimed complete.
- **Exact PR #32 replay:** it would require automated topic prose and import a
  dangling link, contradicting the smaller protocol. The raw upstream diff is
  shown only as reference context, not used as the ordinary baseline input.
- **Manual resume plus a second Claude orchestration harness:** deferred to keep
  one CLI pipeline. The repository-native Codex skill invokes that same CLI.
- **Repo-wide Codex configuration:** every live call instead uses explicit,
  isolated, read-only, ephemeral flags so local user configuration cannot
  silently change the protocol.
- **Live OpenRouter/Claude demos:** adapters remain, but live MVP evidence uses
  Codex as requested. OpenRouter is mocked; unknown usage remains honest.
- **Twenty-source/20-PR LHC crawl:** the provenance-bound 12-record ledger and
  full-text load-bearing papers cover the current six-claim slice; it does not
  pretend to be a 20-PR live construction history.
- **More showcase variants:** the flawed/stale PR #32 variants, additional
  synthetic seeds, and a separate audit-mode demo remain deferred. The bounded
  uplift and effort-scaling outcomes ship only because every required arm and
  repetition is committed; any future incomplete planning row or unrun input
  contract remains visibly a non-result.
- **Global graph, truth score, routing framework, React/Vite, database, or
  separate audit schema:** none improves the judge's first three minutes enough
  to justify the extra concepts.

## 9. Kill criteria and limits

Reframe the system if the ripple routinely exceeds roughly twelve useful
items, compute is interpreted as authority, a clean control is blocked without
grounded independent evidence, the schema grows into a world ontology, or a
reviewer cannot understand the representative change in about three minutes.

The most important unresolved question remains the design brief's success
test: across blinded changes, do thoughtful reviewers catch more epistemic
defects and miss fewer downstream effects than with a careful ordinary model
review? All eight planned matrices now have committed live observations. W2's
four target catches are visible from diff/cited material, so they do not isolate
KB memory. In W3, S1 is null at 0/3 for every arm; S2 records 1/3 EPR catches via
`full_context` against 0/3 ordinary and context ablation; and S3 records 3/3 EPR
catches via `full_context` against 0/3 in both matched controls. All six scaling
cells are complete: the clean cells each contain zero target catches and one
supported non-target finding, while S3 target/non-target counts are 0/1, 3/5,
and 1/4 from Focused through Adversarial. No cell contains an unsupported or
indeterminate finding. The repository therefore claims only a narrow,
scenario-level context contrast. It does not claim general blinded causal
uplift or a calibrated population precision curve.
