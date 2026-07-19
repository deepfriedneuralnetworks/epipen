# Adversarial self-review

This is the skeptical-judge pass required by Verification item 7. It reviews
the current implementation and committed live-evidence artifacts. The final
integrated commit, `make verify` count, and fresh-clone regeneration must be recorded in
[`verification_receipt.md`](verification_receipt.md) after the current changes
are committed; the earlier proof in that receipt is not promoted into a proof
of this working tree.

Statuses below mean:

- **Resolved (verified):** the finding is closed by the cited artifact and its
  focused verification; final integration remains a separate receipt.
- **Open/deferred:** the required observation or artifact does not exist.

This review makes no merge decision. A model suggestion is not a human
`DecisionRecord`.

## Findings

### 1. W1 browser and reader acceptance remains open

**Status: Open/deferred.** Three in-app browser attempts refused the local `file:`
target before page load. Neither inspected the desktop or 390 px layout, the
console, or a timed first-reader pass. The structured non-results record those
booleans as false in
[`verification/w1-browser-blocked.json`](verification/w1-browser-blocked.json)
and
[`verification/w1-browser-blocked-20260718-02.json`](verification/w1-browser-blocked-20260718-02.json),
with the post-live-evidence retry at
[`verification/w1-browser-blocked-20260718-03.json`](verification/w1-browser-blocked-20260718-03.json).
Static viewer tests cannot be promoted into browser or reader evidence.

### 2. W1 rail legibility and entity reachability needed another pass

**Status: Resolved (verified) for static presentation; browser acceptance stays
open.** A skeptical reading found four presentation
problems after the committed viewer rewrite:

- “Review a knowledge change in three minutes” sounded measured even though no
  timed study exists;
- rail explanations were clipped with `nowrap`/ellipsis, leaving the complete
  reason inaccessible on touch-only narrow layouts;
- trigger references and hard-check locations were not included in the KB
  entity bundle; and
- the receipt's “static responsive assertions” wording was stronger than the
  then-current breakpoint tests.

The committed implementation changes the heading to an intended path, shortens and
unclips rail purposes, includes trigger and valid hard-check entity references,
and adds source-level breakpoint/entity tests in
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

**Status: Resolved (verified) as fail-closed publication machinery; replacement
execution remains blocked.** The implementation has a study plan, a derived
live-results ledger, strict independent replay of recorder validation and comparison scoring,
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

The derived ledger contains 64 retained terminal receipts: 38 recorded, 24
failed, and two invalid. Thirteen exact EPR finals are excluded by the
hash-bound publication quarantine because the live harness copied pinned raw
sources into the projected KB but omitted that raw directory when invoking the
review pipeline. That transport defect made the deterministic quote-verbatim
gate force `Request changes`; the affected suggestions are therefore incident
evidence, not publishable outcomes. Five additional recorded ordinary attempts
are quarantined for missing model identity, leaving 20 publishable
observations.

The fail-closed projection consequently contains three complete W2 matrices
and six head-to-head rows, no W3 row, and only the three complete clean-control
scaling cells. The two remaining W2 matrices, every W3 matrix, and every S3
scaling cell are incomplete. The exact 13-entry inventory, final/result/check
hashes, and one-for-one replacement slots are bound in
[`demo/live-publication-quarantine.json`](../demo/live-publication-quarantine.json).

Recovery did not begin. Committing the tested publisher integration was a
required precondition, and the protected Git write was rejected after the
approval service reported a usage limit. No replacement model call or attempt
directory was created, and no workaround was used, as recorded in
[`verification/recovery-usage-limit-blocked-20260718.json`](verification/recovery-usage-limit-blocked-20260718.json).

### 6. W3 has no publishable matrix

**Status: Open/deferred.** Dedicated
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
qualification out of the ordinary payload and initial bounded context. Its
pinned raw source is requestable through the manifest and the qualification is
visible only after a granted-source rerun. S3 adds a source-cited restatement
under a new claim id. The ordinary payload omits the existing claim
id and statement; full-KB review receives that equivalent claim through both a
one-hop neighborhood and a deterministic duplicate candidate. These are input
properties only.

All nine retained W3 EPR finals are among the exact publication exclusions, so
their suggestions and apparent target matches are not W3 outcomes. After
quarantine, S1/S2/S3 have zero eligible EPR and zero context-ablation
observations; the ordinary arms contain one, two, and three observations
respectively. The publisher therefore exposes no W3 head-to-head row. Recovery
requires one fresh EPR observation for each excluded slot under the fixed
harness, plus the still-missing three ordinary and nine context-ablation
observations. No missing result is imputed.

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
of judgment quality. Only the clean-control N=1/3/5 cells are complete. Every
clean cell has exactly one hash-bound supported non-target finding, zero
unsupported objections, and zero indeterminate findings: Focused ordinary,
Thorough ordinary, and Adversarial EPR contain the respective promoted catches.
Every S3 cell is incomplete because its required EPR observation set is
excluded, and all of its score fields remain `null`. The clean adjudication
shows that the unmatched non-Merge runs were supported concerns rather than
unsupported blockers, but there is still no target-bearing scaling comparison
and no basis for “compute buys precision.”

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

### 10. The causal uplift thesis is not yet earned

**Status: Open.** The v2 archive is no longer empty, but the publishable study is
too incomplete to support the broad thesis:

- W2 has three complete matrices and six rows. In its two complete target
  cases, the EPR catches are grounded in diff or cited material; they do not
  demonstrate value from added KB memory. The LHC and Eggs matrices are
  incomplete after exact EPR exclusion.
- W3 has no eligible EPR or context-ablation arm and no published row.
- Only the three clean-control scaling cells are complete. The target-bearing
  S3 cells are incomplete and unscored. Each clean cell's exact promoted catch
  is a supported non-target finding, with zero unsupported and zero
  indeterminate findings; that clean-only adjudication is not a precision
  curve.
- The 13 excluded EPR finals cannot be used descriptively or causally; recovery
  was blocked before any replacement model call.

The authoritative counts and routes are in
[`demo/live-results.json`](../demo/live-results.json), and the judge-facing
projection is in [`demo/results.json`](../demo/results.json). Neither file
contains a human `DecisionRecord` or licenses a general uplift conclusion.

## Skeptical conclusion

The repository has a substantial protocol, honest fixtures, three completed
W2 matrices, three completed and finding-adjudicated clean-control scaling
cells, and no publishable W3 result. It retains all 64 finals while excluding
the exact 13 contaminated EPR observations and five missing-model ordinary
observations. The final
report must keep the replacement slots and still-missing ordinary/context
observations explicit, decline the general uplift and precision claims, retain
W1's browser/timing boundary, and identify the W4 and W5 deviations. Final
current-head `make verify` was attempted after integration but blocked at its
first uv-cache read; the required approval was rejected at the account usage
boundary and prohibited workarounds. This non-completion is recorded in
[`verification/make-verify-usage-limit-blocked-20260718.json`](verification/make-verify-usage-limit-blocked-20260718.json).
Fresh-clone proof remains pending until the publisher, generated artifacts, and
prose can be committed.
