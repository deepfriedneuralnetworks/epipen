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
and recomputes SHA-256 from the exact file bytes. The final focused run found
22 payloads, including the preserved Eggs construction trigger. The LHC- and
Eggs-specific tests additionally bind ledger rows, source ids, retrieval refs,
exact quotes, and construction disclosures.

## Live-execution boundary

Relative to the pre-mission verified MVP commit
`c5bfe6ae7415f36e5d368a78701c361a3111f16a`, the `demo/live/` name-status
diff through `1594938f51a1580fbd593a90694a8a67f278cabc` contains 173 additions and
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
  payloads to reach the configured Codex service; W3 additionally requires an
  honest replacement for each conflicted S1, S2, and S3 design, followed by
  immutable scenario inputs and comparison contracts.

The exact authorization sentence needed for a live continuation is:

> I authorize sending committed experiment payloads—diffs, cited sources, and
> recorded KB context for EPR arms—to the configured Codex model service.

## Implementation-size boundary

The W4 worker-context implementation is functional, but its original
implementation commit missed the approximate 200-net-line target. Commit
`55c57275caaf0280463cf741b89cd0474e850368` added 933 and deleted 186 lines
under `src/epr`, or 747 net. The machine-recomputed receipt is
`docs/verification/w4-line-budget.json`; no budget-compliance claim is made.

## Viewer boundary

The viewer build and hardening tests pass, including JSON-island escaping,
`textContent` construction, hash checks, source/entity allow-lists, and static
responsive assertions. The in-app browser refused local `file:` navigation,
and policy forbade localhost, data-URL, alternate-browser, raw-command, and
indirect-navigation workarounds. The structured non-result is retained at
`docs/verification/w1-browser-blocked.json`. A real 390 px rendering,
zero-console browser pass, and timed first-reader study are therefore not
claimed by this receipt.

## Current implementation verification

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
cache; no test or regeneration failure occurred in this final run.

## Current implementation fresh-checkout proof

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
clean. This receipt follow-up changes only verification/report prose and the
append-only check; executable code, generated demo artifacts, and `demo/live/`
remain identical to the proved commit above.
