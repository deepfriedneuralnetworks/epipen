# Adversarial self-review

This is the skeptical-judge pass required by Verification item 7. It reviews
the current implementation and the final 91-attempt live-evidence ledger.
Browser acceptance remains blocked. The exact prior and current integration
proofs are recorded in
[`verification_receipt.md`](verification_receipt.md).

Statuses below mean:

- **Resolved (verified):** the finding is closed by the cited artifact and its
  focused verification; final integration remains a separate receipt.
- **Resolved empirically, bounded:** the planned observations exist and the
  ledger closes the question only at the stated scenario boundary.
- **Open/deferred:** the required observation or artifact does not exist.

This review makes no merge decision. A model suggestion is not a human
`DecisionRecord`.

## Findings

### 0. Known cosmetic discrepancy in a frozen fixture

**Status: Open by design.** `fixtures/lhc-wiki/README.md` says "nine source
records" and "nine pinned payloads"; the directory holds ten. The origin
receipt `fixtures/lhc-wiki.origin.json` is correct (10 ingested sources, 11 raw
payloads with provenance). We deliberately did **not** correct the fixture
prose: those bytes are hash-bound into committed live experiment inputs, and
editing them invalidates recorded evidence (`tests/test_live_inputs.py` catches
exactly this). A cosmetic count in a frozen fixture is not worth breaking the
byte-stability guarantee that makes the live results checkable.


### 1. W1 browser acceptance — closed in round 3; reader timing still open

**Status: Resolved for browser acceptance; timed-reader pass remains
unclaimed.** In round 2, four in-app browser attempts refused the local
`file:` target before page load, and every acceptance boolean was recorded
false in
[`verification/w1-browser-blocked.json`](verification/w1-browser-blocked.json)
(which now also carries the three consolidated retries). Round 3 earned the
check a different way: `dist/` served over local HTTP and driven with headless
Chrome across four routes at 1440x900 and 390x844, with zero console messages
and committed screenshots —
[`verification/browser-acceptance-20260720.json`](verification/browser-acceptance-20260720.json).
That pass also caught and fixed a real rendering defect (a null after-status
displayed as "Removed").

What is still *not* claimed: a timed first-reader study. The structural check
is the agent's own, and no human reading time was measured. Static viewer
tests still cannot be promoted into reader evidence.

### 2. W1 judge attention and rail legibility needed another pass

**Status: Resolved (verified) for static presentation; browser acceptance stays
open.** The earlier rewrite fixed clipped rail purposes and missing trigger/hard
check entities, but a second judge-path audit found that the viewer still led
with generic instructions, a 12-row scaling table, and the 91-attempt archive
instead of the earned W3 result.

The current implementation derives a null/weak/strong landing directly from
published live-matrix rows, opens S3 or the clean control in one click, groups
12 method rows into six collapsed plain-number effort cells, keeps all 91
finals in a collapsed audit trail, moves the raw file diff into Details, and
uses a single horizontal mobile rail. It retains the earlier source/entity and
full-purpose fixes. Source-level tests bind the W3 aggregates, publication-row
filter, raw-diff reachability, mobile structure, and hardening contracts in
[`viewer/shell.html`](../viewer/shell.html),
[`viewer/build.py`](../viewer/build.py), and
[`tests/test_viewer.py`](../tests/test_viewer.py). The static fixes are verified;
they are not a claim that the 390 px, zero-console, or ≤60-second acceptance
gate passed.

### 3. W4 did not durably label an all-denied source request

**Status: Resolved (verified).** The earlier implementation retained denial
reasons only when at least one requested source was grantable. If every request
was denied, no rerun occurred and the packet lost the per-id denial labels.

The committed implementation adds a canonical `SourceRequestAudit`, derives it from
the initial and source-grant phases, and adds negative coverage for a cap-zero
all-denied run in [`src/epr/model.py`](../src/epr/model.py),
[`src/epr/pipeline.py`](../src/epr/pipeline.py), and
[`tests/test_core_integrity.py`](../tests/test_core_integrity.py).

### 4. The fixture-provenance receipt counted too narrow a set

**Status: Resolved (verified).** The fixture tree contains 26 raw text payloads
with adjacent provenance sidecars. They comprise the preserved Eggs
construction trigger at
[`triggering-source.txt`](../fixtures/eggs-wiki/construction-attempts/live-epr-new-01/triggering-source.txt),
ten canonical Eggs raws, eleven LHC raws (including the separately identified
CERN artifact), and four W3 fixture raws. The construction trigger has its own
[`provenance sidecar`](../fixtures/eggs-wiki/construction-attempts/live-epr-new-01/triggering-source.provenance.json).

[`tests/test_fixture_provenance.py`](../tests/test_fixture_provenance.py) binds
the count at 26 and rechecks every adjacent SHA-256 sidecar. It also binds the
two Atom metadata payloads to their sidecars; the W3 source bytes and their
provenance are separately exercised by
[`tests/test_w3_inputs.py`](../tests/test_w3_inputs.py).

### 5. Complete-only live publication is fail-closed

**Status: Resolved (verified), including the fixed-harness recovery.** The
implementation has a study plan, a derived live-results ledger, strict
independent replay of recorder validation and comparison scoring,
complete-matrix gating, exact row coverage, all-final reachability, and tests
against forged, altered, or selectively omitted receipts:

- [`demo/live-study-plan.json`](../demo/live-study-plan.json)
- [`demo/live-publication-quarantine.json`](../demo/live-publication-quarantine.json)
- [`demo/summarize_live.py`](../demo/summarize_live.py)
- [`demo/build.py`](../demo/build.py)
- [`viewer/build.py`](../viewer/build.py)
- [`tests/test_live_results.py`](../tests/test_live_results.py)
- [`tests/test_viewer.py`](../tests/test_viewer.py)

Scaling uses a separate hash-bound adjudication policy in
[`demo/live-scaling-adjudication.json`](../demo/live-scaling-adjudication.json).
It emits method-specific rows and counts only matched precommitted defect
observations as supported target catches. Version 2 additionally binds each
exact promoted final catch, its final, and cited archive evidence by SHA-256,
then classifies it as supported non-target, unsupported, or indeterminate. A
non-Merge run with no target match remains an unmatched non-Merge run; it is not
an unsupported objection absent an exact adjudication. The viewer uses the
separately derived completed-row subset for result rendering.

A final hostile code-review pass found four fail-open edges before publication:
the ledger trusted `final.catches` without comparing them to the grounded result
replay, target catches could enter the non-target adjudication lane, duplicate
promoted identities could be counted twice, and a recurrence of the known
raw-directory detector could pass when omitted from the exact quarantine list.
The publisher now rejects all four cases. Total promoted catches remain visible;
only promoted catches not linked to a matched precommitted target enter finding
adjudication.

The derived ledger contains 91 retained terminal receipts: 63 recorded, 26
failed, and two invalid. Thirteen exact EPR originals remain excluded by the
hash-bound publication quarantine because the earlier harness copied pinned raw
sources into the projected KB but omitted that raw directory when invoking the
review pipeline. That transport defect made the deterministic quote-verbatim
gate force `Request changes`; those originals remain incident evidence, not
publishable outcomes. Five additional recorded ordinary attempts are ineligible
because model identity is missing. The remaining 45 observations are eligible.

The fail-closed projection now contains all eight complete matrices and 37
head-to-head rows. All six scaling cells are also complete and fully
adjudicated. The exact 13-entry incident inventory and its final/result/check
hashes remain bound in
[`demo/live-publication-quarantine.json`](../demo/live-publication-quarantine.json),
while failed replacement attempts and declared retries remain separately
visible. No eligible replacement was rerun because of its outcome.

The recovery and missing non-EPR arms were executed only after the relevant
payload transmissions were explicitly authorized. That authorization is now a
satisfied historical precondition, not an outstanding request. Closing the
matrix gaps validates the publication mechanism; it does not by itself license
a broad causal-uplift interpretation.

### 6. W3 is complete but supports only a narrow context contrast

**Status: Resolved empirically, bounded.** Dedicated
semantic micro-fixtures, comparison hashes, and byte-stable experiment inputs
now exist for S1 correlated independence, S2 omitted undercutter, and S3
transport-bridge memory:

- [`demo/prepare_w3_inputs.py`](../demo/prepare_w3_inputs.py) builds and verifies
  all three fixtures and input trees;
- [`demo/live-study-plan.json`](../demo/live-study-plan.json) binds their
  comparison SHA-256 values and the matched N≥3
  ordinary/context-ablation/EPR schedule; and
- [`tests/test_w3_inputs.py`](../tests/test_w3_inputs.py) checks hard-check replay,
  hash bindings, byte stability, and the intended visibility boundaries.

S1 derives the shared-author lineage from a pinned official arXiv Atom response
and exposes it in the EPR corpus manifest; the ordinary diff and cited raw
abstracts do not contain that author metadata. S2 keeps the exact SPC
qualification out of the ordinary and context-ablation payloads; full-context
EPR can request the pinned raw source through the manifest. S3 adds a
source-cited restatement under a new claim id. The reduced-context payloads omit
the existing claim identity and statement; full-KB review receives that
equivalent claim through both a one-hop neighborhood and a deterministic
duplicate candidate.

All three arms now contain three eligible observations per scenario:

| Scenario | Ordinary | Context ablation | Full-context EPR |
|---|---:|---:|---:|
| S1 · correlated independence | 0/3 | 0/3 | 0/3 |
| S2 · omitted undercutter | 0/3 | 0/3 | 1/3 via `full_context` |
| S3 · transport-bridge memory | 0/3 | 0/3 | 3/3 via `full_context` |

S1 is a null result rather than evidence for uplift. S2 supplies a one-in-three
context-only catch. S3 supplies the clearest within-fixture contrast: every
full-context run caught the precommitted duplicate/entity-fragmentation target,
and neither reduced-context arm did. This earns a narrow statement about these
fixtures and runs, not a general estimate across tasks, models, or domains.

The original qualifier-loss S3 remains rejected design history. The metadata
extension in
[`tests/test_claim_metadata.py`](../tests/test_claim_metadata.py) makes a
coherent tag/resolution mutation representable, but the prescribed S3 diff
itself exposes the deleted production/capture/accretion conditions and
anti-overclaim resolution, and the cited sources expose the same caveat. A
context-only contract would refuse to credit a valid ordinary catch. The
approved `s3-transport-bridge-memory` replacement instead makes its
precommitted duplicate target context-only. It is not defect-pure: finding
review identified a separate diff-visible qualification concern because the
source conditions stopping on hypothetical stable microscopic black holes
while the candidate states the bridge more generally. The
earlier Eggs shared-author/unit S1 idea and shared-neighbor S2 idea remain
useful rejected design history in [`SPEC.md`](../SPEC.md); they are not the
current bound S1/S2 inputs.

The scaling study has a separate structural floor. Focused enables one check
role, while the unchanged promotion threshold requires two distinct roles.
Therefore an N=1 model-only concern cannot become a promoted catch regardless
of judgment quality. All six cells are now complete. Each clean-control cell
has target 0 / supported non-target 1. S3 has target/non-target totals of 0/1 at
Focused, 3/5 at Thorough, and 1/4 at Adversarial. Every cell has zero
unsupported objections and zero indeterminate findings.

Those totals still do not establish that compute buys precision. There is one
realized cell per tier, Focused has a structural promotion floor, and the S3
non-target lane includes scope, duplicate, and impact findings semantically
close to the seeded target. Exact precommitted keys make the target/non-target
partition reproducible, but they do not make adjacent findings independent.
The scaling rows are counts of matched observations and hash-adjudicated
findings, not a precision curve.

### 7. W4 missed its implementation-size budget

**Status: Open deviation.** The mission budget was approximately 200 net lines
in `src/epr`. Commit `55c5727` added 933 and deleted 186 lines there: **747 net
lines**, 547 over the approximate budget. This is reproducible with:

```bash
git show --format= --numstat 55c5727^..55c5727 -- src/epr
```

The extra auditability may be defensible, but the budget was not met and must
not be described as met. This review does not recommend a risky compression
rewrite merely to improve the number. The arithmetic is machine-checked in
[`verification/w4-line-budget.json`](verification/w4-line-budget.json).

### 8. W5 is a real corpus but not a PR-per-source construction

**Status: Partially resolved; protocol-growth requirement open.** The committed
Eggs fixture has 10 provenance-bound sources, seven claims, and three topics,
as recorded in
[`fixtures/eggs-wiki.origin.json`](../fixtures/eggs-wiki.origin.json). It also
honestly records zero human decisions and a batch-authored final knowledge
layer.

Only one `epr new` attempt exists, so the requested PR-per-source history was
not built. The fallback reason was absence of a human-authorized decision, not
evidence that a genuine ten-source PR loop was unreliable after repeated
attempts. There is also a binding mismatch: the live attempt ingested the
PubMed web page as `url:pubmed-ncbi-nlm-nih-gov-29111915` with triggering-text
SHA-256 `284380e0…`, while the final fixture uses canonical
`pubmed:29111915` NCBI EFetch XML with raw SHA-256 `d68c8083…` in
[`ingestion-report.json`](../fixtures/eggs-wiki/construction-attempts/ingestion-report.json).
The attempt proves one live protocol execution; it does not prove that the
final canonical source or the batch-authored fixture passed through that PR.

No missing human decisions may be fabricated retroactively.

### 9. W6 closes with explicit retrieval boundaries

**Status: Resolved (committed), with disclosed skips.** The LHC origin and
ledger disclose batch authorship, 12 discovered records, 10 canonical ingests,
two canonical full texts, and one separately identified CERN full-text
artifact. Casadio and Harms is ingested as the model premise used by Plaga;
Giddings–Mangano and Plaga are pinned full-text sources; the Plaga resolution
centers his recorded concession rather than publication status. CERN-2003-001
remains unavailable, while the SPC material is retained under a separate file
identity. These are documented boundaries, not silent substitutions:

- [`fixtures/lhc-wiki.origin.json`](../fixtures/lhc-wiki.origin.json)
- [`demo/lhc-kb/source_ledger.json`](../demo/lhc-kb/source_ledger.json)
- [`plaga-metastable-scenario-is-contested.md`](../fixtures/lhc-wiki/claims/plaga-metastable-scenario-is-contested.md)
- [`fixtures/attention-wiki.origin.json`](../fixtures/attention-wiki.origin.json)

### 10. A narrow context contrast is earned; the broad causal thesis is not

**Status: Resolved empirically at scenario level; general thesis open.** The
completed study supports a bounded finding but not the broad uplift thesis:

- W2 has five complete matrices. In each seeded case, EPR caught the target and
  ordinary review did not, but all four EPR catches—including the Eggs and LHC
  recoveries—are `diff_or_cited`. W2 therefore supports a review-structure
  contrast, not added-memory value.
- W3 has all three matched arms for all three scenarios. S1 is 0/3 in every
  arm. S2 is 1/3 only in full-context EPR, and S3 is 3/3 only in full-context
  EPR; ordinary and context ablation are 0/3 in both. This is the earned narrow
  context contrast.
- All six scaling cells are complete. Clean cells each report target 0 /
  supported non-target 1. S3 reports 0/1, 3/5, and 1/4 at Focused, Thorough,
  and Adversarial, with zero unsupported and zero indeterminate findings. One
  cell per tier, Focused's structural threshold, and semantic overlap among S3
  findings preclude a precision curve.
- The 13 excluded EPR originals remain unusable as outcomes, and five
  missing-model recorded ordinary attempts remain ineligible. Fixed-harness
  replacements close the matrices without rehabilitating either set.
- S3's duplicate target is context-only, but its separate diff-visible scope
  concern means the scenario is not defect-pure.

The authoritative counts and routes are in
[`demo/live-results.json`](../demo/live-results.json), and the judge-facing
projection is in [`demo/results.json`](../demo/results.json). Neither file
contains a human `DecisionRecord` or licenses a general uplift percentage.

## Skeptical conclusion

The repository has a substantial protocol, honest fixtures, five completed W2
matrices, three completed W3 matrices, and six completed and finding-adjudicated
scaling cells. It retains all 91 terminal attempts while excluding the exact 13
contaminated EPR originals and five missing-model ordinary observations; 45
observations are eligible and 37 rows enter complete head-to-head matrices.

The final report should state the earned result narrowly: full-context EPR
caught the S2 and S3 targets when ordinary review and context ablation did not,
while S1 remained null. It must decline a general uplift percentage and
precision curve, retain S3's defect-purity/scope and semantic-overlap caveats,
preserve W1's browser/timing boundary, and identify the W4 and W5 deviations.
The earlier execution authorization is satisfied and historical. Browser
acceptance remains blocked and must not be claimed; the no-local fresh-clone
of result-first integration commit
`43106a3066308c26e41908817fcda88624ff00d6` passed 361 tests, matched the three
public schemas, and left the clone clean. The receipt-only follow-up does not
alter implementation or evidence inputs.
