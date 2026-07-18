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
diff through `53f0dab3d69a26e9a1fe3ce099680e54fa6b9aed` contains 173 additions and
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
  payloads to reach the configured Codex service; W3 additionally requires its
  deferred scenario inputs and comparison contracts to be built first.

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
`53f0dab3d69a26e9a1fe3ce099680e54fa6b9aed` after strict recorder replay,
complete-matrix publication, viewer receipt reachability, metadata mutation,
all-denied request auditing, and the matched Thorough source-gaming lane were
integrated:

```text
$ make verify
built 12 packets across 9 worked examples
266 passed in 23.07s
/Users/hkamdar/Dropbox/My Mac (Harshil’s MacBook Pro)/Documents/personal/projects/epipenv2/dist/index.html
```

The command exited 0. It regenerated the committed packets, ran the full test
suite, and rebaked the viewer. The first restricted invocation could not read
the external `uv` cache; the identical approved rerun above completed. This was
an environment-permission failure before regeneration, not a test failure.

## Current implementation fresh-checkout proof

A local no-hardlink clone of commit
`53f0dab3d69a26e9a1fe3ce099680e54fa6b9aed` was created at
`/tmp/epr-final-clone.SxBrV3/repo`; no uncommitted workspace file was copied
into it. The requested sequence completed:

```text
$ uv sync
Resolved 14 packages
Installed 7 packages

$ make demo
built 12 packets across 9 worked examples
/private/tmp/epr-final-clone.SxBrV3/repo/dist/index.html

$ git status --short
<no output>

$ git rev-parse HEAD
53f0dab3d69a26e9a1fe3ce099680e54fa6b9aed
```

Both commands exited 0, and the regenerated packet/viewer tree left the clone
clean. Their initial restricted invocations were blocked from reading the
external `uv` cache; the approved invocations shown above used the same
commands and succeeded.
