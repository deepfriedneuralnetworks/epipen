# Epistemic PRs: implementation plan

**Working thesis:** Epistemic PRs are a portable review protocol for changes to living knowledge bases. The `Epistemic Change Packet` is the product contract; the single-screen viewer is its reference implementation.

**Submission shape:** protocol/specification plus a runnable, read-only reference viewer. This is deliberately not a full Git host, ingestion platform, or truth engine.

**Deadline assumption:** the competition closes July 19, 2026, with no time zone stated. Treat July 18 as the practical deadline and July 19 as submission buffer only.

## 1. Outcome to optimize

A judge should be able to open one preloaded knowledge-base change and, within three minutes:

1. say what changed epistemically, not merely which lines changed;
2. inspect the exact evidence and the limits of its support;
3. see a bounded, explained list of nearby claims/pages that may need reassessment;
4. distinguish deterministic failures from model-authored concerns and reviewer disagreement;
5. merge, narrow, request changes, or preserve an unresolved question as an issue.

The demo must make a credible, testable case that this is better than a raw Git diff and a careful off-the-shelf agent review of the same material.

## 2. Product decisions

These are the recommended choices for the first build.

| Decision | Choice | Reason |
| --- | --- | --- |
| Primary artifact | Versioned JSON `Epistemic Change Packet`, rendered for humans | Portable, inspectable, replayable, and interoperable without requiring our UI |
| Canonical corpus | Existing Markdown/Git wiki | Git already provides snapshots, history, branching, reversibility, and merge mechanics |
| Unit of review | One bounded change containing one or more semantic changes | More flexible than forcing every repo into a universal claim ontology |
| Impact view | Ranked local neighborhood, normally one hop and capped | Honest and legible; no global graph or completeness claim |
| AI role | Propose and audit findings in the protocol; committed outputs in the deadline demo | Models do not own truth or merge authority, and the judge path needs no credentials |
| Scaling control | One `Review effort` control: Focused, Thorough, Adversarial | Makes inference-time compute visible without exposing orchestration clutter |
| Issues | A downloadable record produced from review | Preserves dissent and epistemic debt without building a second product or write API |
| Runtime | React + Vite + TypeScript, loading hand-authored, schema-validated packets | One language, static judge path, strong UI ergonomics, no server or database required |
| Submission framing | Protocol/spec + reference implementation | Supports two strong official-case demonstrations while avoiding a claim that this is a full platform |

Terminology change: replace “uses a deliberately small model” in the brief with **“uses a deliberately small schema.”** The system is agnostic to model size and provider.

### What is actually new

Attention Wiki already has reviewed file PRs. The earlier `epipen` already had provider-neutral structured review packets, evidence binding, multiple review depths, and LHC/Eggs fixtures. The defensible delta is narrower:

1. a compact, portable **semantic change packet**, not a new knowledge ontology;
2. a reproducible **base/head-union local ripple** with an explicit coverage contract;
3. **preserved reviewer dissent** as compute scales, instead of union/majority becoming merge authority;
4. a judge-focused **file diff versus epistemic diff** interaction on one screen;
5. separate decision and issue records that preserve uncertainty without claiming that merge establishes truth.

The legacy structured PR is therefore a baseline and negative prior, not code to repackage.

## 3. The end-to-end loop

```mermaid
flowchart LR
    A["Git base + proposed head"] --> B["Build deterministic packet"]
    B --> C["Propose semantic changes"]
    C --> D["Focused / Thorough / Adversarial review"]
    D --> E["One-screen human inspection"]
    E --> F{"Human decision"}
    F -->|Merge / narrow / revise| G["Download DecisionRecord"]
    F -->|Preserve uncertainty| H["Download IssueRecord"]
    G -. post-deadline CLI .-> A
```

### Trigger

Input is a Git base/head pair or a working-tree change. The first version supports Markdown files, YAML frontmatter, ordinary Markdown links, and `[[wikilinks]]`.

### Build the deterministic packet

Before any model call:

- record repository identity and exact base/head commits;
- compute file and excerpt hashes;
- retain the ordinary Git diff;
- parse changed pages, citations, links, and backlinks in both the base and head;
- verify that cited local sources and exact quoted excerpts exist;
- create the base/head union of the local neighborhood so removed dependencies are not lost;
- record the explicit locality and coverage contract.

### Propose semantic changes

The protocol allows an adapter to turn the file change into a small set of semantic before/after records. For the deadline build, these records are authored manually from the exact diff and then schema-validated. Each record states:

- the proposition or synthesis that changed;
- added, removed, or narrowed scope/qualifiers;
- why the change is proposed;
- which evidence excerpts support, contradict, or qualify it;
- what is unresolved.

The file diff remains available, but it is not the primary review object.

### Inspect

Run deterministic checks first, then optional independent model passes. Model passes produce localized findings only. Similar findings are grouped, but disagreement is retained rather than flattened into a vote or veto.

### Decide

The human chooses `merge`, `narrow`, `request_changes`, or `open_issue`. The static viewer downloads a separate `DecisionRecord` or `IssueRecord` that binds the immutable packet hash and records a rationale. It does not write the repository. A post-deadline CLI may verify the bound base/head and cited bytes, persist the record, and delegate mutation to Git.

## 4. Portable change packet

Keep one schema with a few nested records. Do not recreate the earlier project’s lattice, workflow envelopes, dispatch store, or dozens of schemas.

```ts
type EpistemicChangePacket = {
  schemaVersion: "0.1";
  id: string;
  title: string;
  repository: { origin?: string; base: string; head: string };
  coverage: {
    roots: string[];
    sourceSet: string[];
    hopLimit: number;
    candidateLimit: number;
    network: "off" | "allowed";
    exclusions: string[];
  };
  changes: SemanticChange[];
  evidence: EvidenceExcerpt[];
  impact: ImpactCandidate[];
  findings: AuditFinding[];
  issueCandidates: IssueCandidate[];
  runs: ReviewRun[];
};
```

Required semantics:

- **Semantic change:** target path/id, operation, before, after, rationale, qualifiers, evidence refs.
- **Evidence excerpt:** stable source id, path/URL, exact quote, locator, content hash, and stance.
- **Impact candidate:** affected target, relationship, inclusion reason, base/head provenance, and `candidate | confirmed | dismissed` state.
- **Audit finding:** check type, `pass | concern | unknown`, smallest required repair, exact target/evidence refs, author (`deterministic` or review run), and corroborating/dissenting runs.
- **Issue candidate:** question, why it matters, linked changes/evidence, and what would resolve it.
- **Review run:** adapter, requested model, role, effort, prompt version, input hash, token/latency telemetry when available, and raw output reference.
- **Decision record:** a separate artifact with human action, rationale, actor, timestamp, and packet hash.
- **Issue record:** a separate artifact promoted from an issue candidate and bound to the packet hash.

The packet is immutable. Its SHA-256 is stored beside it in the demo manifest, not inside the packet itself. This avoids a self-referential hash and lets decisions/issues bind an exact packet cleanly.

Storage is Git-native:

```text
.epistemic/
  packets/<id>.json
  issues/<id>.json
  decisions/<id>.json
```

Accepted means “reviewed under this recorded protocol,” not “proven true.” That sentence should appear in both the schema documentation and the UI.

## 5. Locality and coverage contract

The impact view must never imply global coverage. Every packet declares:

- which directories and source ids were inspected;
- whether network search was disabled or allowed;
- which links/backlinks were followed;
- the hop and candidate limits;
- why every candidate was included;
- exclusions, parse failures, and unscanned regions.

Default algorithm:

1. Seed with every changed page/claim.
2. Add direct citations, outgoing links, and backlinks from both base and head.
3. Rank by explicit link type, changed-neighbor overlap, and lexical similarity.
4. Cap the visible set at 12; label overflow and exclusions.
5. Permit a model to propose additional edges, but label them provisional until a reviewer confirms them.

The UI should use a compact “ripple list” or small fixed layout, not a force-directed world graph.

## 6. Provider-agnostic review and inference scaling

The protocol defines one executor boundary:

```ts
interface ReviewAdapter {
  run(task: ReviewTask, config: ReviewConfig): Promise<ReviewRun>;
}
```

The deadline viewer only loads committed review runs for a credential-free judge path and deterministic tests. The interface is still specified so later executors can interoperate:

- `openrouter`: a future live HTTP implementation;
- `command`: a future generic local command adapter for Codex, Claude Code, or an agent/skill wrapper that reads a task file and writes validated JSON.

Provider and model selection belong in packet metadata or a future advanced drawer, not the main review screen. Automated semantic-diff generation is also post-deadline; the submitted packets are manually authored, source-linked, and validated.

### The visible compute knob

| Review effort | Neighborhood | Independent model passes | Purpose |
| --- | --- | --- | --- |
| Focused (1x) | Direct changed targets and first-order evidence | One general review | Fast default |
| Thorough (3x) | One-hop links/backlinks, capped | General reviewer + evidence verifier + ripple hunter | More recall and cross-checking |
| Adversarial (5x) | Up to two hops/top 12, still bounded | Thorough passes + scope skeptic + source-gaming auditor | Motivated-edit and misleading-source pressure test |

The committed packets persist provider, model, roles, prompt versions, neighborhood limits, and usage for each precomputed run. The effort control switches among those fixed run sets; it does not make live calls. Increasing effort may add signal **and** false blockers. The UI therefore shows support and dissent per finding; it never treats union, majority, or model confidence as epistemic authority.

## 7. Review checks and adversarial threat model

Keep five check families. Three should be excellent before adding more.

1. **Evidence fidelity:** Does the cited excerpt exist, and does it say what the change claims?
2. **Scope preservation:** Were hedges, modality, population, timeframe, conditions, or alternative definitions silently broadened?
3. **Defeaters and independence:** Were contrary evidence, correlated sources, or rhetorical moves mistaken for independent evidential weight?
4. **Local impact:** Which linked or dependent pages plausibly need reassessment, and which proposed ripples are unsupported?
5. **Coverage and adversarial resilience:** Relative to the declared contract, what perspectives are missing? Is source text attempting prompt injection or optimizing to mislead?

Deterministic checks include stale base/head, broken links, missing cited sources, quote mismatch, duplicate ids, invalid schema, and locality-limit reporting. Model-authored checks must cite packet material, name uncertainty, and propose the smallest required fix. They can create a concern or issue, never merge or veto by themselves.

The threat model explicitly covers selective quotation, qualifier laundering, correlated evidence, omitted undercutters, misleading or prompt-injecting source text, omitted downstream effects, and hallucinated reviewer objections.

## 8. One-screen judge experience

```text
┌ PR title · status · File diff / Epistemic diff · Review effort: 1x 3x 5x ┐
├────────────────────────────────────────────┬───────────────────────────────┤
│ Semantic changes                           │ Checks                        │
│ before → after, scope, rationale            │ deterministic vs model labels │
│                                            ├───────────────────────────────┤
│ Evidence                                   │ Local ripple                  │
│ exact excerpt + source context             │ ranked items + reasons/limits │
│                                            ├───────────────────────────────┤
│                                            │ Open questions / disagreement │
├────────────────────────────────────────────┴───────────────────────────────┤
│ Merge                Narrow     Request changes               Open issue  │
└────────────────────────────────────────────────────────────────────────────┘
```

Visual rules:

- one warm, restrained palette and strong typography;
- semantic before/after uses prose, not raw JSON;
- evidence is always one click away and never hidden behind a separate route;
- fixed labels distinguish fact, model judgment, reviewer decision, and unknown;
- progressive disclosure for raw diff, run metadata, and full source context;
- no dashboard, repository browser, graph explorer, settings maze, or workflow trace.

Issues are opened from a finding or question with prefilled evidence and “what would resolve this,” then downloaded as an `IssueRecord`. There is no separate issue-management surface or repository write path in the first build.

## 9. Demo knowledge bases and change slices

### Development/generalization fixture: Attention Wiki

The public Attention Wiki has been downloaded under `fixtures/attention-wiki` and pinned at commit `7898fc946c94669cb97121c1f0a5246c034e554d`. It contains 32 topic pages, 28 claim pages, and 25 source pages. Its existing Hugging Face pull-request protocol is prior art and the natural baseline, not part of our contribution.

The current download retains its nested Git history for inspection. Before packaging the parent project, export the pinned working tree as ordinary fixture files, preserve upstream URL/commit/license in `fixtures/attention-wiki.origin.json`, and do not ship an accidental embedded repository.

Use real commit `c69318497449c6748b84ba0ee172fc4ec2419c96` / PR #32 (“attention as explanation”) as the first slice. It touches two opposed sources, a contested claim, and a synthesis page, producing a 339-line file diff with a compact epistemic meaning.

Manually author and schema-validate a clean control plus minimal flawed variants:

- drop the BiRNN/faithful-vs-plausible qualifiers;
- omit or flatten the rebuttal into false consensus;
- leave a linked interpretability page stale.

This case demonstrates interoperability and catches false blockers because the original merged update is the clean control.

### Official judged slices

Frame the submission as protocol/spec + reference implementation and demonstrate it on two differently shaped official cases:

- **LHC:** a closed, dependency-heavy safety argument. Showcase a missing inferential bridge or stale dependency and the bounded ripple view.
- **Eggs:** a mundane, contested evidence base. Showcase population/outcome scope inflation, an omitted undercutter, or correlated evidence.

Reuse only the earlier project’s frozen source texts and fixture ideas; do not port its lattice or workflow system. A thin COVID packet is a bonus only after the two primary official slices, evaluation, and judge path are complete.

Include one honest `no_change` or issue-only outcome to show that the system does not reward constant mutation.

## 10. Baseline evaluation

The earlier prototype’s sealed experiment is a hard design prior: its structured arm did not improve disposition accuracy or defect localization and generated more unsupported blockers; depth-three conservative unions rejected every case. Do not claim that structure alone creates uplift.

Use the legacy sealed experiment as the main negative baseline: structure alone did not help and deeper conservative review increased unsupported blockers. Add at most one explicitly preregistered deadline spot-check using the Attention Wiki clean/qualifier-loss pair. Give each view the same changed files and source material:

1. raw Git/Hugging Face diff;
2. the legacy structured packet/result as a historical baseline;
3. a careful off-the-shelf agent review with an ordinary prompt and matched or greater compute;
4. the compact Epistemic PR view and protocol.

Minimum spot-check protocol: one clean update and its single qualifier-loss variant, counterbalanced across two independent reviewers if available. Record raw outcomes only; do not claim statistical uplift. If independent reviewers are unavailable, publish the protocol and label uplift as unmeasured.

Spot-check measures:

- seeded-defect recall;
- false blockers on clean controls;
- expected downstream-impact recall;
- time to a defensible decision;
- number of source opens/jumps;
- whether the reviewer can state what changed, why, and what remains uncertain.

Descriptive scaling measures for the committed 1x/3x/5x runs:

- additional supported findings per pass;
- additional unsupported blockers per pass;
- reviewer agreement/disagreement;
- incremental token and latency cost.

Publish raw counts and examples. If the compact view does not help in the spot-check, make the negative result and the signal-versus-false-blocker tradeoff part of the submission rather than hiding it. Do not make a measured epistemic-uplift claim without the independent review.

## 11. Rubric alignment

| Rubric | Concrete evidence in the submission |
| --- | --- |
| Epistemic uplift | Legacy negative baseline, preregistered spot-check if feasible, exact evidence, scoped semantic changes, clean control |
| Generalizability | Attention Wiki plus LHC and Eggs, one adapter contract, minimal schema |
| Compounding/shareability | Portable packets, versioned issues, decision history, Git-native storage |
| Scalability | Visible 1x/3x/5x effort, independent passes, widening bounded search, scaling curve |
| Methodological transparency | Coverage contract, prompt/config manifests, deterministic/model boundary, raw results |
| Adversarial robustness | Explicit threat model, independent adversarial pass, preserved dissent, no autonomous merge |
| Insight contribution | The scarce object is governed semantic change; the prior negative result bounds what PR structure alone can achieve |

## 12. Repository shape

```text
README.md
package.json
src/
  app/                  # the one-screen viewer
  core/schema.ts        # one change-packet schema
  core/records.ts       # downloadable decisions and issues
  core/locality.ts      # deterministic base/head link neighborhood
scripts/
  build-locality.ts
  validate-packets.ts
data/
  packets/              # hand-authored, validated judge-ready packets
  manifests/            # hashes and fixture provenance
fixtures/
  attention-wiki/
tests/
docs/
  methodology.md
  evaluation.md
```

No database, authentication, embeddings, queues, hosted collaboration, generalized ingestion, global ontology, graph CRUD, autonomous merge, or admin UI.

## 13. Three-day execution plan

### July 16 — freeze the protocol

- Finalize this plan, packet schema, coverage contract, and review-effort mapping.
- Pin and document Attention Wiki and the PR #32 demo slice.
- Select the LHC and Eggs clean/flawed fixture pairs.
- End the day with no unresolved architecture decisions.

### July 17 — prove the vertical slice

- Scaffold the TypeScript/Vite app and fixture tests.
- Manually author and validate a packet from the real Attention Wiki commit.
- Build the semantic/file diff toggle, evidence panel, ripple list, checks, and sticky decision bar.
- Load Focused/Thorough/Adversarial committed runs and preserve their disagreement.
- Make decision and issue actions download validated records; do not add a write API or Git mutation.
- End the day with a judge-complete Attention Wiki demo.

### July 18 — cases, evidence, and polish

- Manually author and validate compact LHC and Eggs packets using existing source material.
- Preregister and run only the minimum Attention Wiki spot-check if independent reviewers are available; otherwise publish the protocol and limitation.
- Write the short methodology, pseudocode, limitations, and judge-first README.
- Add one-command local static demo. Hosting is optional and must not displace QA.
- Test from a clean checkout, visually inspect the complete judge path, and freeze features by noon ET.

### July 19 — buffer only

- Smoke test, verify links/licenses/attribution, capture screenshots, and submit.
- No new features unless they fix a submission blocker.

## 14. Definition of done and kill criteria

The submission is ready when:

- a fresh user can reach the preloaded demo in one command and without an API key;
- the representative change is understandable in under three minutes;
- evidence, coverage limits, and deterministic/model provenance are visible;
- 1x/3x/5x results are inspectable from committed packets with exact run metadata;
- merge/narrow/request-changes/open-issue actions download schema-valid records bound to the packet hash;
- LHC and Eggs slices work through the same schema and viewer;
- the README points to exactly one first interaction and two or three memorable catches;
- the evaluation section reports the preregistered spot-check if run; otherwise it carries forward the legacy raw results and labels new uplift as unmeasured.

Cut or reframe if:

- the local impact view regularly exceeds 12 useful items or cannot explain inclusion;
- increased compute is presented as increased truth rather than additional, fallible scrutiny;
- the clean control is blocked without strong evidence;
- the packet schema begins growing into a global ontology;
- the UI needs more than one screen or three minutes to explain;
- the evaluation shows no practical advantage and the negative result is not made explicit.

## 15. Later, not now

After submission, possible extensions are automated semantic-diff generation, live OpenRouter and command adapters, a safe CLI for persisting decisions and applying Git merges, repository adapters beyond Git/Markdown, collaborative review identities, richer issue lifecycle, continuous background audits, remote GitHub/Hugging Face PR integration, additional domain fixtures, and longitudinal studies of whether merged packet history helps later investigators. None belongs in the deadline build.
