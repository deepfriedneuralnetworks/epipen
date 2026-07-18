# Epistemic PRs — protocol and reference MVP

## 1. Claim

The scarce layer in AI knowledge work is not first-pass synthesis. It is
governing how a living knowledge base changes without losing scope, nuance, or
accountability.

An Epistemic PR is an immutable, inspectable projection of a real git change.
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

Every Codex arm uses the same high per-call reasoning setting. Effort expands
bounded context breadth and increases replication sampling; improved precision
is the falsifiable prediction, not a result claimed here. Tier selection never
changes per-call reasoning, increases a model vote's authority, lowers the
within-role majority, or replaces the two-distinct-role promotion rule. Focused
can surface and preserve a concern but cannot corroborate it alone. Every
disposition remains deterministic advice; merge authority remains with the
separate human decision.

The inherited design history describes v1's union scaling as negative, but the
underlying per-run receipts are not committed in this repository. This version
therefore does not repeat its numeric summary as an empirical result. The v2
mechanism names union aggregation as the failure mode, preserves every sample,
and reduces only by within-role majority plus the unchanged cross-role rule.
Until the committed live scaling matrix exists, this repository treats effort
as a visible scrutiny budget and makes no scaling or uplift claim.

Scaling publication is deterministic and fail-closed. The publisher replays
the recorder's strict validation and comparison scoring from archived inputs
and results rather than trusting booleans copied into a final receipt. It emits
method-specific rows: a supported target catch is a matched precommitted defect
observation, while a non-Merge run with no target match is only an unmatched
non-Merge run. It is not thereby an unsupported objection. That count remains
`null` until finding-level adjudication exists. Incomplete cells retain their
plan/status rows with all score fields `null`, and the viewer renders only rows
whose complete-matrix gate passed. The current ledger has twelve such
incomplete planning rows and no completed/scored scaling result or curve.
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
from comparison claims. `demo/results.json` is a traceable table of designed
worked-example outcomes, not a benchmark score.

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

Rejected or deferred for the MVP:

- **W1 browser and timing acceptance:** static responsive and hardening tests
  pass, but two in-app browser attempts refused the local `file:` target and
  policy did not permit a localhost or data-URL workaround. A real 390 px rendering,
  zero-console browser run, and timed reader completion are therefore not
  claimed; the exact boundary is recorded in
  `docs/verification/w1-browser-blocked.json`,
  `docs/verification/w1-browser-blocked-20260718-02.json`, and
  `docs/verification_receipt.md`.
- **W2 v2 live head-to-heads:** the five existing-case comparison inputs and
  Thorough ordinary/EPR schedule are hash-bound in `demo/live-study-plan.json`.
  The publisher retains every final but promotes rows only for a complete,
  balanced matrix on one exact input fingerprint. The only v2 attempt failed
  before a model response and is ineligible; a fresh-ID retry was rejected by
  the host's external-data gate before process launch because it would send
  recorded KB context to the configured Codex service. No second attempt or
  result was fabricated. W2 remains deferred until that transfer is explicitly
  authorized. The exact boundary is recorded in `demo/live-results.json`,
  `docs/verification_receipt.md`, the failed `final.json`, and the separate
  non-attempt receipt
  `demo/live/v2/pr32-clean/20260718-epr-thorough-02.blocked.json`.
- **W3 S1/S2/S3 and scaling outcomes:** dedicated semantic micro-fixtures and
  byte-stable, hash-bound comparison inputs now exist for S1 correlated
  independence, S2 omitted undercutter, and S3 transport-bridge memory. The
  required ordinary/context-ablation/EPR schedule remains N≥3 per arm. S1 derives its
  shared-author lineage from a pinned, provenance-bound official arXiv Atom
  response; the ordinary diff and cited raw abstracts omit that author metadata,
  while the EPR corpus manifest exposes it. S2 keeps the independent SPC
  qualification out of the ordinary input and initial bounded context; the
  source is requestable in the manifest and the exact undercutter becomes
  visible only in a granted raw-source rerun. S3 proposes an honestly supported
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
  `s3-transport-bridge-memory` replacement avoids that confound and is bound in
  the study plan. The earlier Eggs S1 shared-author/unit pair and Eggs S2
  shared-neighbor proposal likewise remain rejected design history; they are not
  the current S1/S2 contracts.

  No W3 live arm has run. The scaling plan retains twelve method-specific
  incomplete planning rows across clean control and S3 at N=1/3/5, with score
  fields `null`; there is no completed/scored scaling row or curve. Focused's
  one enabled role also cannot promote a model-only concern under the unchanged
  two-role rule, so any eventual N=1 result must disclose that structural floor.
  External-transfer authorization is still required for all live execution.
  Inputs, plan rows, and viewer placeholders are not scenario outcomes or
  uplift evidence.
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
  synthetic seeds, and a separate audit-mode demo remain deferred. Uplift and
  effort-scaling outcomes ship only after every required arm and repetition is
  committed; incomplete planning rows and unrun input contracts remain visibly
  non-results.
- **Global graph, truth score, routing framework, React/Vite, database, or
  separate audit schema:** none improves the judge's first three minutes enough
  to justify the extra concepts.

## 9. Kill criteria and limits

Reframe the system if the ripple routinely exceeds roughly twelve useful
items, compute is interpreted as authority, a clean control is blocked without
grounded independent evidence, the schema grows into a world ontology, or a
reviewer cannot understand the representative change in about three minutes.

The most important unmeasured question remains the design brief's success
test: across blinded changes, do thoughtful reviewers catch more epistemic
defects and miss fewer downstream effects than with a careful ordinary model
review? This repository implements the hash-bound input, recorder, and
result-derivation machinery needed for that experiment. S1, S2, and S3 inputs
are bound, but every required successful live matrix remains outstanding, so
the repository does not claim the result in advance.
