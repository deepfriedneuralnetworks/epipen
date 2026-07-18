# Verification receipt

This receipt records the checks actually run on 2026-07-18 UTC. It is not a
substitute for a missing experiment: failed or policy-blocked gates remain
failed or blocked below.

## Offline repository verification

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

## Fresh-checkout proof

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
`fixtures/*/sources/raw/*.txt`, requires an adjacent provenance sidecar, and
recomputes SHA-256 from the exact file bytes. The focused run found 21 raw
payloads and passed. The LHC- and Eggs-specific tests additionally bind ledger
rows, source ids, retrieval refs, exact quotes, and construction disclosures.

## Live-execution boundary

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
- completing W2 and the live portions of W3 requires explicit authorization
  for the recorded experiment payloads to reach the configured Codex service.

## Viewer boundary

The viewer build and hardening tests pass, including JSON-island escaping,
`textContent` construction, hash checks, source/entity allow-lists, and static
responsive assertions. The in-app browser refused local `file:` navigation,
and policy forbade a localhost/data-URL workaround. A real 390 px rendering and
zero-console browser pass are therefore not claimed by this receipt.

## Final verification entry

After adding the read-only live-results summary, all-fixture provenance test,
claims audit, non-attempt launch receipt, and designed/local viewer provenance
hardening, the complete target was run again:

```text
$ make verify
built 11 packets across 9 worked examples
215 passed in 19.26s
/Users/hkamdar/Dropbox/My Mac (Harshil’s MacBook Pro)/Documents/personal/projects/epipenv2/dist/index.html
```

The command exited 0. It regenerated the committed packets, ran the full test
suite, and rebaked the viewer.
