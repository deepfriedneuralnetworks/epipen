# Adversarial self-review

This is the skeptical-judge pass required by Verification item 7. It reviews
the current offline implementation artifacts. The final integrated commit,
`make verify` count, and fresh-clone regeneration must be recorded in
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

**Status: Open/deferred.** Two in-app browser attempts refused the local `file:`
target before page load. Neither inspected the desktop or 390 px layout, the
console, or a timed first-reader pass. The structured non-results record those
booleans as false in
[`verification/w1-browser-blocked.json`](verification/w1-browser-blocked.json)
and
[`verification/w1-browser-blocked-20260718-02.json`](verification/w1-browser-blocked-20260718-02.json).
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

**Status: Resolved (verified).** The earlier receipt counted 22 fixture text
payloads after including the preserved Eggs construction trigger at
[`triggering-source.txt`](../fixtures/eggs-wiki/construction-attempts/live-epr-new-01/triggering-source.txt),
which has its own
[`provenance sidecar`](../fixtures/eggs-wiki/construction-attempts/live-epr-new-01/triggering-source.provenance.json).
The two W3 micro-fixtures add three provenance-bound raw payloads, making 25
fixture `.txt`/provenance pairs in the current tree.

[`tests/test_fixture_provenance.py`](../tests/test_fixture_provenance.py) binds
the count at 25 and rechecks every adjacent SHA-256 sidecar; the W3 source bytes
and their provenance are also exercised by
[`tests/test_w3_inputs.py`](../tests/test_w3_inputs.py).

### 5. Complete-only live publication is fail-closed

**Status: Resolved (verified) as publication machinery; experiments remain
open.** The implementation adds a study plan, a derived live-results ledger,
strict independent replay of recorder validation and comparison scoring,
complete-matrix gating, exact row coverage, all-final reachability, and tests
against forged or selectively omitted receipts:

- [`demo/live-study-plan.json`](../demo/live-study-plan.json)
- [`demo/summarize_live.py`](../demo/summarize_live.py)
- [`demo/build.py`](../demo/build.py)
- [`viewer/build.py`](../viewer/build.py)
- [`tests/test_live_results.py`](../tests/test_live_results.py)
- [`tests/test_viewer.py`](../tests/test_viewer.py)

Scaling uses a separate hash-bound adjudication policy in
[`demo/live-scaling-adjudication.json`](../demo/live-scaling-adjudication.json).
It emits method-specific rows and counts only matched precommitted defect
observations as supported target catches. A non-Merge run with no match remains
an unmatched non-Merge run, not an unsupported objection; that count stays
`null` pending finding-level adjudication. The viewer uses the separately
derived completed-row subset for result rendering.

The derived ledger contains one failed attempt, zero eligible rows, zero
complete matrices, zero head-to-head rows, and twelve incomplete/unscored
scaling planning rows with nullable counts. The verified machinery proves that
incomplete evidence stays unpublished; it does not supply the missing
experiments or a scaling curve.

### 6. W3 S1/S2/S3 inputs exist; live outcome matrices remain open

**Status: Input design resolved; complete live evidence remains open.** Dedicated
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
visible only after a granted-source rerun. S3 adds a supported stylistic
restatement under a new claim id. The ordinary payload omits the existing claim
id and statement; full-KB review receives that equivalent claim through both a
one-hop neighborhood and a deterministic duplicate candidate. These are input
properties, not live catches.

The original qualifier-loss S3 remains rejected design history. The metadata
extension in
[`tests/test_claim_metadata.py`](../tests/test_claim_metadata.py) makes a
coherent tag/resolution mutation representable, but the prescribed S3 diff
itself exposes the deleted production/capture/accretion conditions and
anti-overclaim resolution, and the cited sources expose the same caveat. A
context-only contract would refuse to credit a valid ordinary catch. The
approved `s3-transport-bridge-memory` replacement is instead hash-bound in the
study plan without that confound. The
earlier Eggs shared-author/unit S1 idea and shared-neighbor S2 idea remain
useful rejected design history in [`SPEC.md`](../SPEC.md); they are not the
current bound S1/S2 inputs.

The scaling plan has a separate structural floor. Focused enables one check
role, while the unchanged promotion threshold requires two distinct roles.
Therefore an N=1 model-only concern cannot become a promoted catch regardless
of judgment quality; a future curve must not describe that forced zero as a
replication observation.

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

### 10. The uplift thesis is not earned

**Status: Open/deferred.** The only v2 command-wrapped attempt is
[`20260718-epr-thorough-01/final.json`](../demo/live/v2/pr32-clean/20260718-epr-thorough-01/final.json).
It failed before a model response and is explicitly ineligible. The rejected
fresh-ID launch is a non-attempt receipt, not a second observation:
[`20260718-epr-thorough-02.blocked.json`](../demo/live/v2/pr32-clean/20260718-epr-thorough-02.blocked.json).

Consequently there are:

- zero eligible v2 observations;
- zero complete W2 or W3 matrices;
- zero current live head-to-head rows; and
- twelve incomplete/unscored scaling planning rows, but zero completed/scored
  scaling result rows.

Historical clean-control and ordinary-review artifacts remain useful
reliability records, but they are not matched v2 EPR/baseline experiments and
cannot support “KB memory causes uplift” or “compute buys precision.”

## Skeptical conclusion

The repository has a substantial protocol, honest fixtures, designed examples,
and verified fail-closed machinery for preserving future evidence. It has not
completed the mission's empirical core. The final report must therefore say
**no uplift has been measured**, keep W1 browser/timing and W2/W3/scaling open,
and identify the W4 and W5 deviations.
