# Verification receipt

This receipt records the checks actually run on 2026-07-18 UTC. It is not a
substitute for a missing experiment: failed or policy-blocked gates remain
failed or blocked below.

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
25 such payloads, including the preserved Eggs construction trigger and the
three raw payloads added by the two W3 micro-fixtures. The LHC-, Eggs-, and
W3-specific tests additionally bind ledger rows, source ids, retrieval refs,
exact quotes, visibility boundaries, and construction disclosures.

## Live-execution boundary

Relative to the pre-mission verified MVP commit
`c5bfe6ae7415f36e5d368a78701c361a3111f16a`, the `demo/live/` name-status
diff through `2acedafd06def19b7446c4d970fd673d3194ca8b` contains 173 additions and
zero modifications, renames, or deletions. The machine-readable check is
`docs/verification/live-append-only.json`.

The first v2 clean-control EPR command was launched inside the restricted
sandbox. It exited before a model response because Codex could not write its
state database. The append-only recorder preserved its inputs, stdout, stderr,
and failed classification at
`demo/live/v2/pr32-clean/20260718-epr-thorough-01/`.

The required fresh-ID retry requested execution outside that read-only sandbox.
The host rejected it before process launch because the command would send
private repository and fixture contents to a model service that the host did
not classify as an established trusted destination. The task-level rejection
is transcribed as a structured, explicitly non-attempt receipt at
`demo/live/v2/pr32-clean/20260718-epr-thorough-02.blocked.json`. Therefore:

- no `20260718-epr-thorough-02` directory or result exists;
- no successful v2 arm or head-to-head is claimed;
- no alternate provider, hidden tool route, or FakeRunner substitution was
  used;
- completing W2 requires explicit authorization for the recorded experiment
  payloads to reach the configured Codex service; W3 S1, S2, and the approved
  S3 transport-bridge-memory replacement now have immutable scenario inputs
  and comparison contracts. The prescribed diff-visible qualifier-loss design
  remains rejected history.

The exact authorization sentence needed for a live continuation is:

> I authorize sending committed experiment payloads—diffs, cited sources, and
> recorded KB context for EPR arms—to the configured Codex model service.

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
lanes. These are visibility and reproducibility results, not live model outcomes.
The original qualifier-loss S3 remains rejected design history because its diff
and cited sources expose the qualification.

The earlier rejected Eggs S1 and S2 candidates remain design history in
[`SPEC.md`](../SPEC.md); they are not the current bound W3 inputs.

## Scaling-publication boundary

[`demo/summarize_live.py`](../demo/summarize_live.py) independently replays the
strict recorder validation and comparison scoring before accepting an eligible
final. The hash-bound policy in
[`demo/live-scaling-adjudication.json`](../demo/live-scaling-adjudication.json)
scores each method separately. Only a matched precommitted defect observation
counts as a supported target catch. A non-Merge run with no target match is an
unmatched non-Merge run, not evidence that its objections were unsupported;
`unsupported_objection_count` remains `null` pending finding-level
adjudication.

[`demo/live-results.json`](../demo/live-results.json) retains twelve
method-specific scaling planning rows. Every row is incomplete and unscored,
with nullable score fields, and the viewer renders only completed rows. There
is no completed/scored scaling result or curve.

## Implementation-size boundary

The W4 worker-context implementation is functional, but its original
implementation commit missed the approximate 200-net-line target. Commit
`55c57275caaf0280463cf741b89cd0474e850368` added 933 and deleted 186 lines
under `src/epr`, or 747 net. The machine-recomputed receipt is
`docs/verification/w4-line-budget.json`; no budget-compliance claim is made.

## Viewer boundary

The viewer build and hardening tests pass, including JSON-island escaping,
`textContent` construction, hash checks, source/entity allow-lists, and static
responsive assertions. Two in-app browser attempts refused local `file:`
navigation before page load. The first policy boundary forbade localhost,
data-URL, alternate-browser, raw-command, and indirect-navigation workarounds;
the current browser-control retry again explicitly forbade circumvention. The
structured non-results are retained at
`docs/verification/w1-browser-blocked.json` and
`docs/verification/w1-browser-blocked-20260718-02.json`. A real desktop or
390 px rendering, zero-console browser pass, and timed first-reader study are
therefore not claimed by this receipt.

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

## Current integrated implementation verification

After the grounded W3 inputs, strict scaling publisher, current input
regeneration, and honesty audit were integrated, the exact repository target
completed:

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

## Current committed-head fresh-checkout proof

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
clean. The subsequent receipt commit changes documentation and the
machine-readable checked-head field only; it does not change packets, inputs,
viewer code, tests, or live evidence.
