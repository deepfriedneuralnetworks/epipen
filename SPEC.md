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

`Packet` is deliberately small:

- trigger and git base/branch binding;
- effort and per-pass run metadata;
- per-packet scan roots, source set, hop/candidate limits, exclusions, and
  parse failures;
- claim/source deltas or an explicit no-change;
- verbatim grounding excerpts with source-bound locators;
- local impact items;
- deterministic checks and model findings, visually and structurally distinct;
- adversarial attacks, dissent, open questions, and a deterministic suggested
  disposition.

Claims may name a topic relation so code can discover a stale topic page, but
models cannot edit topic prose. Retiring a claim changes status to `refuted` or
`superseded`; it never erases history.

`DecisionRecord` and `IssueRecord` are separate and bind to the packet's
canonical SHA-256. Packet JSON is immutable once published. Unknown usage is
`null`, never zero.

## 4. Deterministic/model boundary

Code owns anything that should be reproducible from bytes:

- YAML/frontmatter parsing and delta application;
- stale-base/before-value validation;
- quote presence and source/locator binding, preferring raw ingested bytes;
- link resolution and exact file-diff/semantic-diff path hygiene;
- coverage arithmetic and status/evidence lints;
- deterministic, cycle-bounded, stable-order base/head-union neighborhoods;
- candidate generation, vote deduplication, hashes, and disposition arithmetic.

Models own semantic judgment:

- whether an excerpt supports a claim at its stated strength;
- whether population, timeframe, architecture, modality, or hedge changed;
- whether apparent contradiction is actually a scope mismatch;
- whether evidence is correlated rather than independent;
- whether a nearby item really needs reassessment;
- whether a source or proposal is gaming the process.

A model's repeated wording is not independent corroboration. The implementation
counts at most one raise per role/pass and ignores model-supplied vote counts.

## 5. Effort as fallible scrutiny

| Tier | Local scan | Check roles | Adversaries |
|---|---|---|---:|
| Focused | 1 hop, 8 candidates | general reviewer | 0 |
| Thorough | 1 hop, 16 candidates | + evidence verifier, ripple hunter | 1 |
| Adversarial | 2 hops, 32 candidates | + scope skeptic, source-gaming auditor | 3 |

Codex maps these to low, medium, and high reasoning effort. More compute is not
presented as more truth: the viewer shows both supported findings gained and
unsupported blockers gained, with dissent preserved.

The ladder makes that limit concrete. Focused has one check pass, while a
model blocker needs two independent roles to affect the suggestion. Focused
can therefore surface a concern but cannot corroborate it by itself. Higher
tiers buy opportunities for corroboration; they do not buy truth.

The sealed v1 comparison was negative. Across twelve reviews per arm, ordinary
and structured review each got 5 expected dispositions right and accepted 0/6
clean changes. Structured review found 20/24 seeded affected IDs versus 21/24,
while adding 7 unsupported blockers versus 4. A second scaling slice was also
non-monotonic: extra review raised affected-ID recall from 19/30 to 23/30 but
raised unsupported blockers from 3 to 6 and reduced correct dispositions from
5 to 4. This MVP therefore treats effort as a visible scrutiny budget and
makes no uplift claim.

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
cited-source bundle as the protocol. This preserves the rule that topic prose
is human-authored and avoids importing the upstream dangling related-claim
link.

The exhibit also includes:

- a qualifier-loss variant at all three effort tiers;
- a corroborated material defect that lands on Narrow;
- an arithmetic coverage-contract failure;
- a grounded no-change;
- a zero-key corrective challenge (Door 2);
- an adversarial source-instruction attempt treated as data;
- a source-grounded LHC transport-bridge case and a bounded Eggs estimand split
  through the same packet schema and viewer.

Every baseline is a careful ordinary Codex review of the corresponding
semantic-projection diff and cited-source bundle at matched-or-greater effort.
The six committed MVP baselines have live Codex provenance; the builder still
labels any missing future recording as a placeholder and excludes it from
uplift claims. `demo/results.json` is a traceable table of worked-example
outcomes, not a benchmark score.

Two small live exhibits are committed. Five independent Codex reviews of one
fixed, validated clean projection suggested Merge 5/5, with zero hard failures,
promoted findings, or unsupported blockers. A separate fresh full-pipeline
Codex run completed proposal, impact, three checks, and one adversary pass;
all six hard checks passed and the deterministic suggestion was Merge. One
uncorroborated material concern remains visible. The exact packets and hashes
ship under `demo/live/`. These observations establish that the path works on
this input; they are not an efficacy estimate. No live `DecisionRecord` was
created because model suggestions are not human decisions.

The LHC exhibit is no longer grafted onto attention-wiki. Its committed ledger
accounts for 11 authoritative sources: nine pinned arXiv abstracts entered
through the normal raw-byte/SHA-256 provenance path and two CERN records were
explicitly skipped after access failed. Six claims and three topics expose one
judge-readable crux: exposure alone is not the transport → capture → accretion
bridge. The MVP uses the plan's batch-validation fallback rather than claiming
a 20-PR live construction history it does not possess.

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

- **Exact PR #32 replay:** it would require automated topic prose and import a
  dangling link, contradicting the smaller protocol. The raw upstream diff is
  shown only as reference context, not used as the ordinary baseline input.
- **Manual resume plus Claude skill/agent harness:** the inherited resume path
  had no valid checkpoint state and duplicated orchestration. One Codex-native
  skill calling the same CLI is smaller and testable.
- **Repo-wide Codex configuration:** every live call instead uses explicit,
  isolated, read-only, ephemeral flags so local user configuration cannot
  silently change the protocol.
- **Live OpenRouter/Claude demos:** adapters remain, but live MVP evidence uses
  Codex as requested. OpenRouter is mocked; unknown usage remains honest.
- **Twenty-source/20-PR LHC crawl:** nine retrievable primary abstracts already
  cover every load-bearing edge. Press/FAQ/encyclopedia material and a flaky
  live PR-per-source history would add ceremony, not a clearer safety argument.
- **More showcase variants:** the flawed/stale PR #32 variants, three additional
  synthetic seeds, a separate audit-mode demo, a full Eggs KB, and live
  effort-scaling are deferred. The present rail demonstrates each catcher once;
  more cases would dilute the three-minute path.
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
review? This MVP makes that experiment executable; it does not claim the result
in advance.
