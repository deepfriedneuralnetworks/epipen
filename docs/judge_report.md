# Epistemic PRs: put the knowledge base’s memory into review

*A narrow live study of what recorded context changes—and what it does not.*

## Bottom line

An ordinary review sees the proposed change and the sources it cites. That is
often enough—and when it is, Epistemic PRs should not pretend otherwise. The
harder case is a change that looks clean in isolation but conflicts with what
the knowledge base already knows. This project asks whether putting that memory
into the review changes what gets caught.

The answer, on the committed study, is: sometimes. On three precommitted,
matched-input Thorough scenarios using one configured model
(`gpt-5.6-sol`), full-context EPR produced one strong fixed-scenario
contrast, one weak signal, and one null.

- In S3, full-context EPR caught the target in 3/3 runs. Ordinary review and the
  matched no-memory arm caught it in 0/3.
- In S2, full-context EPR caught the target in 1/3. Both controls were 0/3.
- In S1, every arm was 0/3.

![Three dots per arm show the fixed W3 target-catch counts. Only full-context EPR records catches: one of three in S2 and three of three in S3.](report_assets/w3-context-contrast.svg)

*Figure 1. Exact eligible-run counts from
[`demo/live-results.json`](../demo/live-results.json). Each dot is one run,
not a percentage or an inferred population rate. The
[figure builder](report_assets/build_report_plots.py) fails if the three
matrices are incomplete or no longer have three runs per arm.*

What this earns is narrow. It shows that bounded KB memory can add
review-relevant information on these fixtures. It does not show a general
uplift percentage, better human decisions, or superiority to top Claude or
off-the-shelf deep-research systems. The study uses one model and three
constructed scenarios. S3 also has a separate diff-visible qualification
concern, so it is not defect-pure.

That boundary matters. The competition asks for a system that improves
epistemic process, compounds, generalizes, scales, survives attack, and is
transparent enough to inspect—not just a polished demo. Those are the
[published judging criteria](https://docs.google.com/document/d/1wtKAjpvEiMWn-RpFDi_2Vqcvt5i3sCFPmUt3MtsKOjo/edit?tab=t.v8o9nnadfvtm),
and the [competition brief](https://www.lesswrong.com/posts/frizRHnA6AZpJSDqw/lab-leaks-black-holes-and-eggs-epistemic-case-study)
also asks entrants to anchor claims against good baselines and make the code
easy to run. This report therefore leads with the contrast, keeps every null
and failure visible, and separates what was built from what was actually
measured.

## The problem: a sentence can be locally fine and globally wrong

AI has made first-pass synthesis cheap. It can read a source, draft a claim,
and make the prose sound settled. The scarce part comes later: governing how a
living knowledge base changes without losing qualifiers, lineage, dissent, or
accountability.

A file diff helps, but it answers a narrow question: which bytes changed? A
durable knowledge update needs more:

- Which claim changed, at what strength, and with which qualifiers?
- Does the quoted evidence support that exact wording?
- Is the source actually independent, or another output from the same team or
  evidence chain?
- Does the new claim duplicate, contradict, or stale something nearby?
- Which concern changed the recommendation, and which concern remained
  unresolved?
- Who made the final decision?

The file diff is not the only review object. Consider S3. Its proposed claim
about the transport bridge from natural exposure to safety is readable and
source-cited. The local text does not reveal that the KB already contains the
same proposition under another id. A reviewer needs stored claim identity and a
bounded neighborhood to notice that the new entry fragments one idea across
two entities. More fluent reading of the same local bundle does not create that
missing fact.

This is the central insight behind the project: memory only counts as the
reason for a catch when the catch disappears under a matched no-memory arm.
Otherwise it may still be a useful review catch, but it is not evidence for the
value of KB context.

## The review object

An Epistemic PR is an immutable, inspectable projection of a real Git change.
It records the proposed semantic delta, exact grounding, bounded local impact,
review protocol, disagreement, and open debt. The raw file diff stays
available. The packet adds the information needed to review the change as a
knowledge change.

The protocol has two entry doors:

- `epr new` when new evidence arrives;
- `epr challenge` when somebody doubts an existing claim, source, topic, or
  path.

Both doors use the same eight-stage path:

```mermaid
flowchart LR
    A["Ingest"] --> B["Propose semantic delta"]
    B --> C["Build bounded context"]
    C --> D["Inspect local impact"]
    D --> E["Run hard and model checks"]
    E --> F["Run adversarial passes"]
    F --> G["Compute suggestion"]
    G -. "separate authority" .-> H["Human decision"]
```

In plain pseudocode:

```text
record trigger, Git base, input bytes, and hashes
propose the smallest claim/source delta, or explicit no-change
validate every before-value and exact evidence quote
build a bounded base/head neighborhood and candidate list
ask fresh reviewer samples about evidence, scope, independence, and ripple
retain dissent; reduce votes by within-role majority and cross-role agreement
apply the public suggestion ladder in deterministic code
publish the immutable packet
if a human decides, write a separate hash-bound DecisionRecord
```

The system draws three boundaries clearly.

| Boundary | What owns it | Why |
|---|---|---|
| Reproducible facts | Code | Parsing, quote matching, hashes, graph bounds, coverage arithmetic, source grants, vote reduction, and the suggestion ladder should give the same answer from the same bytes. |
| Semantic judgment | Models | Support strength, scope changes, correlated evidence, real local impact, and source gaming require interpretation. |
| Authority | Human | Models suggest `Merge`, `Narrow`, `Open issue`, or `Request changes`. They never merge, veto, or write the human decision. |

For sampled work, the payload is the record. Workers are tool-less. Each phase
stores the normalized payload, payload hash, exact model run, raw response,
validated response, and any source grant. If a requested raw source is granted,
the rerun starts in a fresh session and both phases remain visible. A finding
cannot acquire extra weight by appearing in several unrelated samples: code
first requires a strict within-role majority on the same keyed concern, then
requires two distinct roles before promotion.

The result is not a truth machine. “Accepted” means reviewed under the recorded
protocol. A separate [`DecisionRecord`
schema](../schemas/epr.v1/decision-record.schema.json) can record what a human
did; none was created for the live study because model suggestions are never
human decisions.

## How the study isolates memory

There are two live studies, and they answer different questions.

W2 asks whether the full review structure catches seeded issues on existing
case inputs. It compares one ordinary review with one EPR review on five exact
Thorough inputs. W3 asks the narrower causal-mechanism question: did stored KB
context supply the information behind a catch? It adds a matched EPR
context-ablation arm and runs three observations per arm.

The W3 arms are:

| Arm | Worker-visible material | What it tests |
|---|---|---|
| Ordinary review | Proposed diff and canonical cited texts; one baseline reviewer | The recorded local-review baseline without the EPR schedule or KB memory |
| Context ablation | Candidate/diff/cited bundle through the EPR review schedule, without the full KB | Whether the EPR structure alone explains the catch |
| Full-context EPR | The matched EPR schedule plus the bounded KB neighborhood, duplicate candidates, manifest, and requestable pinned sources | Whether recorded KB memory adds the missing information |

The hidden comparison contract never goes to the workers. Before publication,
each scenario binds the candidate, diff, cited bundle, fixture, full-context
tree, accepted finding key, and accepted grounding lane by SHA-256. A catch
counts only when a promoted finding matches both the precommitted key and its
allowed grounding. The [study plan](../demo/live-study-plan.json), exact
[S1](../demo/experiment-inputs/s1-correlated-independence/v1/comparison.json),
[S2](../demo/experiment-inputs/s2-omitted-undercutter/v1/comparison.json), and
[S3](../demo/experiment-inputs/s3-transport-bridge-memory/v1/comparison.json)
contracts, [input generator](../demo/prepare_w3_inputs.py), and
[visibility tests](../tests/test_w3_inputs.py) make this boundary inspectable.

These are constructed semantic micro-fixtures, not a randomized benchmark.
That is a strength for isolating the intended mechanism and a weakness for
external validity. The retired qualifier-loss version of S3 is a useful
example: its diff and cited source already exposed the qualification, so it
could not honestly test context-only memory. It was replaced with the disclosed
transport-bridge entity-fragmentation scenario.

## What happened

### W3: one null, one weak signal, one strong contrast

S1 tests correlated evidence. The proposal treats two operator-family results
as independent corroboration, while stored lineage shows a shared author. That
lineage is present in the EPR corpus manifest and absent from the ordinary
bundle. No arm caught the precommitted concern. The correct reading is not
“memory has no value.” It is simpler: the three full-context runs did not turn
the available lineage into the precommitted key-and-grounding match. S1 is a
real null and an immediate target for better reviewer prompts or deterministic
lineage checks.

S2 tests an omitted undercutter. The proposed closure says no material
empirical qualification remains and no further confirmation is needed. An
independent SPC review says that properties used by the neutron-star argument
do require confirmation. The source is outside the local bundle but
requestable from the full-context manifest. Full-context EPR caught the target
once; the other eight arm-runs did not. That is a weak, unstable signal. It
shows a possible retrieval-and-use path, not reliable performance.

S3 tests context-only transport-bridge memory. The candidate adds a
source-cited restatement of an existing claim under a new id. The ordinary and
ablation bundles omit the existing entity. Full-context review exposes it in
the one-hop neighborhood and duplicate-candidate lane. EPR caught the
precommitted entity-fragmentation target in all three runs; both controls were
zero. This is the cleanest evidence in the repository that stored memory
changed what the review could see.

But S3 is not a perfect causal specimen. A later finding audit identified a
separate local qualification problem: the cited source conditions part of its
argument on hypothetical stable microscopic black holes, while the proposed
claim states the bridge more generally. That issue is visible in the diff and
cited source. It does not erase the context-only grounding of the duplicate
target, but it means the scenario contains more than one concern.

### W2: useful catches, but not memory evidence

W2 contains five complete ordinary/EPR matrices. The clean case has no target
defect. In Eggs, LHC, qualifier loss, and source gaming, ordinary review caught
0/4 targets and EPR caught 4/4. At first glance that looks like a large uplift.
It is not the memory result.

Every W2 EPR catch is classified `diff_or_cited`. The information needed was
already in the change or its cited texts. W2 therefore supports the claim that
the structured review protocol can surface useful issues on supplied inputs.
It does not isolate added KB memory. Keeping W2 and W3 separate is one of the
most important methodological choices in the submission.

### Effort: observations, not a precision curve

Effort changes bounded context, independent samples, enabled roles, and
adversarial passes:

| Tier | Local scan | Check roles | Samples per role | Raw grants | Adversaries |
|---|---:|---:|---:|---:|---:|
| Focused | 1 hop / 8 candidates | 1 | 1 | 0 | 0 |
| Thorough | 1 hop / 16 candidates | 3 | 3 | 2 | 1 |
| Adversarial | 2 hops / 32 candidates | 5 | 5 | 4 | 3 |

The six committed clean/S3 effort cells are mixed:

| Fixture | Focused | Thorough | Adversarial |
|---|---:|---:|---:|
| Clean control | 0 target / 1 supported other | 0 / 1 | 0 / 1 |
| S3 | 0 target / 1 supported other | 3 / 5 | 1 / 4 |

Each entry sums the ordinary and EPR methods within that fixture/tier cell; it
is a finding count, not a per-run rate.

Every cell has zero adjudicated unsupported and zero indeterminate findings.
That is encouraging for these exact receipts, but the design has one realized
cell per fixture/tier, different run counts, and a structural floor: Focused
enables one role while promotion still requires two distinct roles. The counts
are non-monotone. They are fixed-fixture observations, not a precision curve.

Compute buys scrutiny, not authority. More calls do not make a model vote
truer, lower the promotion rule, or authorize a merge.

## Compounding and shareability

The project’s strongest non-outcome claim is about the artifact boundary. An
EPR does not leave only prose and a recommendation. It leaves:

- a versioned [`Packet` schema](../schemas/epr.v2/packet.schema.json) with
  semantic deltas, exact excerpts, bounded scans, findings, dissent, attacks,
  and run traces;
- separate [`Decision` and `Issue` schemas](../schemas/README.md), both
  hash-bound to the packet rather than folded into model output;
- raw source bytes, provenance, availability, and SHA-256;
- Git history that keeps superseded claims, excluded attempts, and later
  challenges reachable;
- `epr challenge` and `epr audit` paths that reevaluate current knowledge
  instead of replaying an old conclusion as truth.

That is how the work can compound. A later reviewer can see which source bytes
were available, which nearby claims were scanned, which objection survived,
and what a human eventually decided. Open issues remain durable debt. A
superseded claim is retired, not erased.

Shareability is less complete. The wire objects are public JSON Schemas and the
demo is Git-native, but the implementation still assumes this repository’s
Markdown/frontmatter convention. There is no bring-your-own-KB adapter, no
external adoption study, no interoperability test against another knowledge
system, and no repository license yet. The artifact design is portable in
principle; portability in practice remains to be earned.

## Robustness and methodological transparency

The threat model is concrete: fabricated quotes, qualifier laundering,
correlated sources passed off as independent, omitted undercutters, stale
neighbors, prompt injection inside sources, repeated model votes, and a
semantic display that does not match the file diff.

The main defenses are correspondingly plain. Code verifies quote presence and
locators against pinned raw bytes. Source requests are capped. Source and KB
text is framed as data, not instructions. Each role gets fresh samples.
Unsupported attacks cannot affect the suggestion; survived attacks are
recorded. Hard failures and two-role promotion feed a public deterministic
ladder. The viewer keeps the raw diff and receipts available under Details.

The live ledger also fails closed. Its evidence accounting is:

```mermaid
flowchart TB
    A["91 immutable terminal attempts"]
    A --> B["63 recorded"]
    A --> C["26 failed"]
    A --> D["2 invalid"]
    B --> E["45 eligible observations"]
    B --> F["13 exact protocol quarantines"]
    B --> G["5 missing-model quarantines"]
    E --> H["37 head-to-head rows"]
    E --> I["8 additional scaling-only observations"]
```

This is evidence accounting, not a quality funnel. All 91 terminal attempts
remain reachable. Thirteen EPR finals were contaminated by a harness error: raw
sources were copied into the projected KB but the raw directory was not passed
to quote verification, manufacturing a deterministic hard failure. The exact
finals were hash-bound in the
[publication quarantine](../demo/live-publication-quarantine.json), excluded,
and replaced with new immutable attempts. Five older recorded ordinary attempts
were ineligible because model identity was missing. Failed, invalid, excluded,
and replacement attempts were not rewritten into a cleaner story.

This incident does not improve the efficacy result. It does show why an
append-only ledger and strict publisher matter. A loose spreadsheet could have
silently deleted the bad runs or counted their forced dispositions as model
success. Here the publisher replays input validation and comparison scoring
from archived bytes, then rejects any unbound or contaminated final.

Residual risks remain. Semantic support is still model judgment. Bounded graph
scans can miss distant dependencies. Independent roles can share the same model
biases. The hostile-source test is not a motivated-human red team. No
cross-model red team or downstream-model interrogation was run. A live provider
receives the disclosed review payload.

## Breadth and implementation boundary

The same packet shape and pipeline are exercised across three knowledge shapes:

| Case | What is present | Honest boundary |
|---|---|---|
| Attention / PR #32 | A semantic projection with opposed evidence, qualifier-loss, clean, coverage, and source-gaming variants | Designed FakeRunner examples demonstrate protocol behavior; they are not live catches. |
| LHC safety | Six claims and three topics separate production from transport, capture, and accretion; its ledger records 12 discovered records, 10 canonical ingests, two canonical full texts, and one separate CERN artifact | The KB was batch-authored, and retrieval gaps remain visible. |
| Eggs | Ten pinned sources, seven estimand-separated claims, and three topics | Construction used a disclosed batch fallback; no PR-per-source human decision history was fabricated. |

This is useful breadth, not domain-general validation. No COVID or lab-leak case
was built. The study remains tied to one configured model and supplied or
constructed fixtures.

The implementation is deliberately plain: Python, Pydantic, PyYAML, Git, and a
self-contained HTML viewer. `make demo` needs no API key, server, or frontend
toolchain. Public Packet, Decision, and Issue schemas are checked against the
canonical models. The Codex runner supplies the submitted live evidence;
OpenRouter is implemented and mocked, while Claude Code has compatibility tests
but no submitted live evidence.

Two misses should stay visible. First, the worker-context implementation is
functional but added 747 net `src/epr` lines, above the approximate 200-line
target. Second, static viewer and hardening tests pass, but browser-level
desktop/390 px rendering, console silence, and timed first-reader acceptance
were blocked before local-page load and remain unearned. The exact receipts are
in the [verification report](verification_receipt.md).

## Alignment with the rubric

This is a repository self-audit, not an organizer score.

| Rubric dimension | What is earned now | What remains |
|---|---|---|
| Epistemic uplift | Exact grounding and the W3 memory ablation show one clear context contrast, one weak signal, and one null. W2 shows four structured-review catches. | A human decision study and matched top-Claude/deep-research baseline. No general uplift estimate is justified. |
| Generalizability | One case-agnostic protocol runs across Attention, LHC, and Eggs knowledge shapes. | Blinded outside-case fixtures, more domains, more models, a lab-leak/COVID case, and evidence beyond this Markdown/Git convention. |
| Compounding and shareability | Immutable packets, separate decisions/issues, source hashes, Git history, and challenge/audit paths preserve reusable context. | A license choice, external adoption, a BYO-KB adapter, and live DecisionRecords. |
| Scalability | Bounded 1/3/5 sampling, explicit source caps, role reduction, adversarial passes, and six completed effort cells are implemented. | Repeated matched cells, equal denominators, cost/latency reporting, and evidence of behavior on larger KBs. The current cells are not a curve. |
| Methodological transparency | Inputs, hashes, worker visibility, nulls, failures, exclusions, replacements, adjudication, and claim limits are committed. | Independent replication and a strongest-agent baseline. Browser/timed-reader acceptance also remains open. |
| Adversarial robustness | Hostile source text, hard quote checks, capped grants, fresh roles, two-role promotion, clean controls, and fail-closed quarantine are exercised. | Motivated-human and cross-model attacks, plus broader prompt-injection and poisoned-KB trials. |
| Insight contribution | The project separates diff-visible catches from memory-only catches and treats the review packet—not model prose—as the durable object. | Evidence that other teams adopt this boundary and that it improves later decisions over time. |

The alignment is clearest on methodological transparency, adversarial protocol,
and artifact compounding. It is partial on the competition’s most important
outcome questions: whether thoughtful people reason better, whether the method
generalizes, and whether added compute scales reliably. The repository should
be judged as a runnable methodological submission with narrow empirical
support—not as a broad claim of transformed epistemic performance.

## The next tests that matter

The next run should not add more polish to the same three fixtures. It should
attack the claim boundary:

1. Compare matched payloads against the strongest available deep-research or
   top-Claude baseline, not a generic ordinary prompt alone.
2. Build a blinded holdout set owned by someone who did not author the protocol,
   with defect-free controls and memory-only targets.
3. Measure whether human reviewers change decisions, calibration, or identified
   cruxes after reading an EPR.
4. Repeat the effort cells with equal denominators across several models and
   larger KBs; report cost and latency with the findings.
5. Give the schemas and adapter boundary to an outside team, then observe what
   survives contact with a different KB.

Those tests would move the project from “the mechanism worked here” toward an
actual uplift claim.

## Three-minute judge path

From the repository root:

```bash
uv sync
make demo
```

The generated viewer opens when the platform supports a local opener; otherwise
`make demo` prints its path. It starts on the earned result. Read S3 for the
strongest contrast, then S1 for the null. Each case follows one line: change →
evidence → concern → suggestion. Open Details only when you want the raw diff,
worker payload, hashes, or attempt ledger.

For the compact evidence boundary:

```bash
jq '{
  attempts: .attempt_count,
  statuses: .status_counts,
  eligible: (.eligible_rows | length),
  head_to_head: (.head_to_head_rows | length),
  matrices: (.matrix_status | map(select(.complete)) | length),
  effort_cells: (.scaling_status | map(select(.complete)) | length)
}' demo/live-results.json
```

Expected: 91 attempts; 63 recorded, 26 failed, and two invalid; 45 eligible
observations; 37 head-to-head rows; eight complete W2/W3 matrices; and six
complete effort cells.

Then run:

```bash
make verify
.venv/bin/python docs/report_assets/build_report_plots.py --check
```

The most recent bound integration and clean-clone receipts each passed 361
tests, regenerated 12 packets across nine worked examples, rebuilt the viewer,
and matched all three public schemas. See
[`verification_receipt.md`](verification_receipt.md),
[`claims_audit.md`](claims_audit.md), and
[`adversarial_self_review.md`](adversarial_self_review.md) for the exact
receipts and remaining objections.

The short conclusion is the same as the opening. A local review can miss facts
that only the knowledge base remembers. On S3, putting that memory into the
review changed the result in all three runs. On S2 it helped once; on S1 it did
nothing. That is worth building on. It is not yet a general uplift claim.
