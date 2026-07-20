# Verification receipt

This receipt records the checks actually run through 2026-07-19 UTC. It is not a
substitute for a missing experiment: failed or policy-blocked gates remain
failed or blocked below.


## Round 3 integrated verification (2026-07-19)

Run on a **fresh clone** of `codex/continue-impl` at `3ca6b3e`, from
`uv sync` through `make verify`:

- **367 tests pass** (up from 361; new coverage for adoption, model
  attribution, and the browser receipt).
- The demo regenerated 12 packets across nine designed exhibits plus the two
  live worked examples, revalidated every packet/manifest/ledger hash, replayed
  the golden pipeline in a fresh git KB, and rebaked the viewer.
- The live-results ledger recomputes byte-identically from the immutable
  finals; the append-only receipt still shows zero modified, renamed, or
  deleted paths under `demo/live`.
- Browser acceptance re-verified against the committed bake
  (`dist/index.html`, sha `d45464c8`): nine loads across five routes at
  1440x900 and 390x844, zero console messages of any level.
- Adoption verified outside the repository: a wheel built from this tree,
  installed through `uvx`, adopting and reviewing a KB in a scratch directory
  with no fixture references.

Two live reviews were run this round and both are recorded in full: the LHC
flagship (`epr new`, suggested merge) and the Eggs door-2 challenge
(`epr challenge`, no-change with two material concerns, suggested narrow).
Neither has a human decision yet, and every surface says so.

## Prior offline repository verification

The repository target was run from the working checkout:

```text
$ make verify
built 11 packets across 9 worked examples
189 passed in 18.69s
viewer/build.py -> dist/index.html
```

That run preceded the addition of the read-only live-results and all-fixture
provenance tests. The final test count is recorded by the later verification
entry below rather than retroactively changing this output.

## Prior fresh-checkout proof

A local no-hardlink clone of commit
`666da91c247316f8e7cf940bc542d1f1230dea85` was created at
`/tmp/epr-final-clone.2rBUyp/repo`; no uncommitted workspace file was copied
into it. The requested sequence completed:

```text
$ uv sync
Resolved 14 packages
Installed 7 packages

$ make demo
built 11 packets across 9 worked examples
/private/tmp/epr-final-clone.2rBUyp/repo/dist/index.html

$ git status --short
<no output>

$ git rev-parse HEAD
666da91c247316f8e7cf940bc542d1f1230dea85
```

Both commands exited 0, and the generated packet/viewer tree left the clone
clean.

## Raw-source hashes

`tests/test_fixture_provenance.py` enumerates every
fixture `.txt` payload recursively, requires an adjacent provenance sidecar,
and recomputes SHA-256 from the exact file bytes. The current fixture tree has
26 such payloads: the preserved Eggs construction trigger, ten Eggs raws,
eleven LHC raws (including the separately identified CERN artifact), and four
W3 fixture raws. It also has two provenance-bound Atom metadata payloads. The
LHC-, Eggs-, and W3-specific tests additionally bind ledger rows, source ids,
retrieval refs, exact quotes, visibility boundaries, and construction
disclosures.

## Live-execution boundary

Relative to the pre-mission verified MVP commit
`c5bfe6ae7415f36e5d368a78701c361a3111f16a`, the committed-evidence head
`08bc6c5a55234eda2bec263d875eab6bc0f0a2db` has 7,533 added paths under
`demo/live/` and zero modifications, renames, or deletions. This was recomputed
with:

```text
$ git diff --name-status c5bfe6ae7415f36e5d368a78701c361a3111f16a..08bc6c5 -- demo/live \
  | awk '{c[$1]++} END {for(k in c) print k,c[k]}'
A 7533
```

The machine-readable receipt at
`docs/verification/live-append-only.json` binds that exact base, evidence head,
path count, and change-type result. Its test also rejects any later committed
or working-tree change under `demo/live/` until the receipt is refreshed.

The strict live publisher replays 91 terminal receipts under `demo/live/v2/`:
63 recorded, 26 failed, and two invalid. Thirteen exact EPR finals are excluded
from publication by
[`demo/live-publication-quarantine.json`](../demo/live-publication-quarantine.json),
which binds every final, result, and triggering quote-verbatim check hash. The
runner copied pinned raw sources into the projected KB but omitted that raw
directory from the review invocation, so the deterministic check forced
`Request changes`. Those finals remain immutable incident evidence but are not
efficacy observations. Five otherwise recorded ordinary attempts are separately
quarantined because they omit model identity. The resulting publishable set is
45 eligible observations. Every failed, invalid, missing-model, and
publication-excluded
attempt remains reachable from `demo/live-results.json`; none was replaced with
FakeRunner output.

All five W2 Thorough matrices are complete at one eligible ordinary and one
eligible EPR run per exact input fingerprint, yielding ten rows. The clean
control has no target observation. In Eggs, LHC, qualifier loss, and source
gaming, EPR matches 1/1 and ordinary matches 0/1; all four EPR matches are
classified `diff_or_cited`. The original Eggs and LHC EPR finals remain exact
publication exclusions, while separately committed fixed-harness replacements
complete their matrices. These W2 rows do not isolate a benefit from KB memory.

All three W3 matrices are complete at three eligible ordinary, three
matched-schedule context-ablation, and three EPR observations. S1 is an honest
null: every arm matched 0/3. S2 matched 1/3 in EPR via `full_context` and 0/3
in each control. S3 matched 3/3 in EPR via `full_context` and 0/3 in each
control. Together with W2, publication exposes 37 head-to-head rows. This earns
a replicated, scenario-level context contrast for S3 and weaker evidence for
S2, not a general blinded causal-uplift estimate.

The earlier recovery usage-limit receipt remains historical evidence of the
first blocked attempt, not the current completion state. After the user
authorized the disclosed payloads, all precommitted fixed-harness EPR
replacements and matched ordinary/context-ablation arms ran and were committed
as separate immutable observations. The 13 original contaminated finals remain
quarantined and were neither rewritten nor scored.

## Offline W3 input boundary

[`demo/prepare_w3_inputs.py`](../demo/prepare_w3_inputs.py) generates dedicated
S1 correlated-independence, S2 omitted-undercutter, and S3
transport-bridge-memory fixtures and experiment inputs from semantic deltas. Its
`--verify` mode rebuilds all three into temporary directories and requires
byte-for-byte equality with the committed trees.
[`demo/live-study-plan.json`](../demo/live-study-plan.json) binds all three comparison
SHA-256 values and requires at least three runs per
ordinary/context-ablation/EPR arm.

[`tests/test_w3_inputs.py`](../tests/test_w3_inputs.py) verifies that S1 lineage
is derived from a pinned, provenance-bound official arXiv Atom response and is
visible in the EPR corpus manifest but absent from ordinary input. It separately
verifies that S2's SPC qualification is absent from ordinary and initial EPR
context and appears only after the pinned SPC raw source is granted. For S3 it
verifies that the existing equivalent claim is absent from ordinary input and
appears in full-KB review through one-hop neighborhood and duplicate-candidate
lanes. Those tests prove visibility and reproducibility, not the model outcomes;
the outcomes above come only from validated live receipts. The original
qualifier-loss S3 remains rejected design history because its diff and cited
sources expose the qualification. The replacement's precommitted duplicate
target is context-only, but finding review also identified a separate
diff-visible qualification concern: the source conditions stopping on
hypothetical stable microscopic black holes while the candidate states the
bridge more generally. S3 is therefore not defect-pure.

The earlier rejected Eggs S1 and S2 candidates remain design history in
[`SPEC.md`](../SPEC.md); they are not the current bound W3 inputs.

## Scaling-publication boundary

[`demo/summarize_live.py`](../demo/summarize_live.py) independently replays the
strict recorder validation, grounded catches, and comparison scoring before
accepting an eligible final. It also rejects an eligible EPR final that matches
the known raw-directory contamination detector without an exact quarantine
entry. The hash-bound policy in
[`demo/live-scaling-adjudication.json`](../demo/live-scaling-adjudication.json)
scores each method separately. Only a matched precommitted defect observation
counts as a supported target catch. A non-Merge run with no target match is an
unmatched non-Merge run, not evidence that its objections were unsupported.
Version 2 separately requires an exact final SHA-256, promoted-finding SHA-256,
and archive-evidence hashes before classifying that finding as supported
non-target, unsupported, or indeterminate. Classification is never inferred
from the run disposition. Total promoted catches remain a separate count;
target-linked catches are excluded from the non-target adjudication requirement,
and duplicate promoted identities are rejected.

[`demo/live-results.json`](../demo/live-results.json) retains twelve
method-specific scaling rows, and all six two-method cells at N=1/3/5 pass the
complete-matrix and finding-adjudication gates. Their exact counts are:

| Fixture | Tier | Target catches | Supported non-target | Unsupported | Indeterminate |
|---|---|---:|---:|---:|---:|
| clean | Focused | 0 | 1 | 0 | 0 |
| clean | Thorough | 0 | 1 | 0 | 0 |
| clean | Adversarial | 0 | 1 | 0 | 0 |
| S3 | Focused | 0 | 1 | 0 | 0 |
| S3 | Thorough | 3 | 5 | 0 | 0 |
| S3 | Adversarial | 1 | 4 | 0 | 0 |

The full finding, final, and evidence SHA-256 values are retained in the v2
adjudication artifact; the publisher fails closed if any promoted catch is
missing or mismatched. The Focused one-role floor remains structural: one
enabled check role cannot alone satisfy the unchanged two-role promotion rule.

These are complete fixed-fixture effort observations, not a calibrated
population precision curve. S3 is also not defect-pure: its context-only target
is semantic overlap with an existing equivalent claim, while the diff and cited
source expose a separate scope concern. One adversarial exact-key non-target
finding semantically overlaps the duplicate target and is disclosed rather than
treated as independent support.

## Implementation-size boundary

The W4 worker-context implementation is functional, but its original
implementation commit missed the approximate 200-net-line target. Commit
`55c57275caaf0280463cf741b89cd0474e850368` added 933 and deleted 186 lines
under `src/epr`, or 747 net. The machine-recomputed receipt is
`docs/verification/w4-line-budget.json`; no budget-compliance claim is made.

## Viewer acceptance and its remaining boundary

The viewer build and hardening tests pass, including JSON-island escaping,
`textContent` construction, hash checks, source/entity allow-lists, and static
responsive assertions.

Browser acceptance was **earned in round 3**. `dist/` was served over local
HTTP and driven with headless Chrome across the home, KB, case, and study
routes at 1440x900 and 390x844: navigation succeeded, pages loaded, the
console was inspected and carried zero messages of any level, and screenshots
are committed under `docs/verification/browser/`. The machine receipt is
`docs/verification/browser-acceptance-20260720.json`.

> **Later change, recorded rather than rewritten.** The aggregate `#/study`
> route was removed from the viewer after this receipt was earned; the S1, S2,
> and S3 cases remain browsable individually. This paragraph describes the
> routes as they existed when the run happened, which is what a receipt is for.
 The pass also caught one
real rendering defect — a null after-status displayed as "Removed" — which was
fixed and re-verified.

In round 2 four in-app browser attempts had refused local `file:` navigation
before page load under a policy that also forbade localhost, data-URL,
alternate-browser, raw-command, and indirect-navigation workarounds. Those
non-results are preserved, with the three retries consolidated into
`docs/verification/w1-browser-blocked.json`.

Still not claimed: a **timed first-reader study**. The per-case legibility
check was structural and performed by the implementing agent; no human reading
time was measured.

## Previous integrated implementation verification

The complete target was run on the exact tree committed as
`1594938f51a1580fbd593a90694a8a67f278cabc` after post-apply citation
projection, exact worker-visible source and candidate-list receipt parity,
inherited-source archive repair, fail-closed Markdown fallback, broad accepted
W2 grounding, and the deterministic W3 input-conflict audit were integrated:

```text
$ make verify
built 12 packets across 9 worked examples
276 passed in 23.98s
/Users/hkamdar/Dropbox/My Mac (Harshil’s MacBook Pro)/Documents/personal/projects/epipenv2/dist/index.html
```

The command exited 0. It regenerated the committed packets, ran the full test
suite, and rebaked the viewer. It used approved access to the external `uv`
cache; no test or regeneration failure occurred in that historical run.

## Previous integrated implementation fresh-checkout proof

A local no-hardlink clone of commit
`1594938f51a1580fbd593a90694a8a67f278cabc` was created at
`/tmp/epipr-fresh-1594938.vHkk2v/repo`; no uncommitted workspace file was copied
into it. The requested sequence completed:

```text
$ uv sync
Resolved 14 packages
Installed 7 packages

$ make demo
built 12 packets across 9 worked examples
/private/tmp/epipr-fresh-1594938.vHkk2v/repo/dist/index.html

$ git status --porcelain=v1
<no output>

$ git rev-parse HEAD
1594938f51a1580fbd593a90694a8a67f278cabc
```

Both commands exited 0, and the regenerated packet/viewer tree left the clone
clean. This proof predates the current W3 input and scaling-publication changes;
it is retained as history and does not verify the current working tree.

## Most recent pre-live integrated implementation verification (historical)

After the grounded W3 inputs, strict scaling publisher, input regeneration, and
the pre-live honesty audit were integrated, that repository target completed:

```text
$ make verify
uv run python demo/build.py
built 12 packets across 9 worked examples
uv run --extra dev pytest -q
293 passed in 70.00s (0:01:10)
uv run python viewer/build.py
/Users/hkamdar/Dropbox/My Mac (Harshil’s MacBook Pro)/Documents/personal/projects/epipenv2/dist/index.html
```

The command exited 0. It regenerated the committed packets, ran the complete
suite, and rebaked the viewer. It required approved read access to the existing
external `uv` cache after the sandbox denied that cache path; it made no model
or provider call.

## Most recent pre-live fresh-checkout proof (historical)

A local no-hardlink clone of commit
`2acedafd06def19b7446c4d970fd673d3194ca8b` was created at
`/private/tmp/epipr-final-2acedaf.Jbd5sJ/repo`; no uncommitted workspace file
was copied into it. The required sequence completed:

```text
$ uv sync
Using CPython 3.12.11
Resolved 14 packages
Installed 7 packages

$ make demo
built 12 packets across 9 worked examples
/private/tmp/epipr-final-2acedaf.Jbd5sJ/repo/dist/index.html

$ git status --porcelain=v1
<no output>

$ git rev-parse HEAD
2acedafd06def19b7446c4d970fd673d3194ca8b
```

Both commands exited 0, and the regenerated packet/viewer tree left the clone
clean. This proof predates the committed live matrix and does not verify the
current branch.

## Prior integration-head verification and fresh-clone proof

The final integrated working tree completed the repository target immediately
before its integration commit:

```text
$ make verify
uv run python demo/build.py
built 12 packets across 9 worked examples
uv run --extra dev pytest -q
353 passed in 156.09s (0:02:36)
uv run python viewer/build.py
/Users/hkamdar/Dropbox/My Mac (Harshil’s MacBook Pro)/Documents/personal/projects/epipenv2/dist/index.html
```

The command exited 0 and regenerated the committed packet, live-ledger, result,
and viewer inputs before running the full suite. It used approved read access to
the existing external uv cache and made no model/provider call. The older
[`make-verify-usage-limit-blocked-20260718.json`](verification/make-verify-usage-limit-blocked-20260718.json)
remains an immutable receipt for an earlier failed invocation, not the final
state.

The integrated evidence/report tree was committed as
`d871fb18bbfb91405eb1091efb4b435f218472b8`. A local no-hardlink clone was then
created at `/private/tmp/epipr-final-d871.96iTZb/repo`; no untracked workspace
file was copied into it. The independent replay completed:

```text
$ uv sync
Using CPython 3.12.11
Resolved 14 packages
Installed 7 packages

$ make verify
built 12 packets across 9 worked examples
353 passed in 152.31s (0:02:32)
/private/tmp/epipr-final-d871.96iTZb/repo/dist/index.html

$ git status --porcelain=v1
<no output>

$ git rev-parse HEAD
d871fb18bbfb91405eb1091efb4b435f218472b8
```

Both commands exited 0, and regeneration plus the viewer build left the clone
clean. This proved that integration snapshot's experiment ledger, generated
artifacts, tests, and audited prose reproduced without untracked workspace
inputs. The current result-first cleanup is recorded separately below.

## Result-first cleanup and public-schema proof

The result-first viewer, portable demo opener, compact judge path, and public
schema export were verified together in the integration working tree:

```text
$ make verify
uv run python demo/build.py
built 12 packets across 9 worked examples
uv run --extra dev pytest -q
361 passed in 171.70s (0:02:51)
uv run python viewer/build.py
/Users/hkamdar/Dropbox/My Mac (Harshil’s MacBook Pro)/Documents/personal/projects/epipenv2/dist/index.html

$ .venv/bin/python -m epr.schema_export --check
3 public schemas match the canonical models
```

That exact implementation and judge-document tree was committed as
`43106a3066308c26e41908817fcda88624ff00d6`. A local no-hardlink clone was then
created at `/private/tmp/epipr-judge-431.EmDiAl/repo`; no untracked workspace
file was copied. The independent replay completed:

```text
$ uv sync
Using CPython 3.12.11
Resolved 14 packages
Installed 7 packages

$ make verify
built 12 packets across 9 worked examples
361 passed in 170.83s (0:02:50)
/private/tmp/epipr-judge-431.EmDiAl/repo/dist/index.html

$ .venv/bin/python -m epr.schema_export --check
3 public schemas match the canonical models

$ git status --porcelain=v1
<no output>

$ git rev-parse HEAD
43106a3066308c26e41908817fcda88624ff00d6
```

Every command exited 0. Regeneration, all tests, the baked viewer, and the
committed public schemas therefore reproduce without untracked workspace
inputs at the integration commit. The later receipt-only commit updates this
proof and the matching prose audit; it does not alter implementation, live
evidence, generated result inputs, or the viewer.
