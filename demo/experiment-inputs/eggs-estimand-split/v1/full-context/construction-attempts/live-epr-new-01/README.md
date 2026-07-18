# Isolated live construction attempt 01

- Command: `epr new https://pubmed.ncbi.nlm.nih.gov/29111915/ -m "Assess what this retrieved egg-consumption evidence can support, preserving study design, population, endpoint, and uncertainty." --runner codex --effort focused --id eggs-live-construction-01`
- Isolation: a temporary root containing a fresh copy of the attention fixture and its own `work/kb` git repository.
- First launch: failed before model execution because sandbox DNS was unavailable; the complete traceback is retained in `terminal-sandbox-network-blocked.typescript`.
- Retried launch: network-enabled, genuine Codex runner, successful.
- Outcome: 6/6 deterministic checks passed, no promoted model concern, suggested disposition `merge`.
- Packet SHA-256: `e08d4fe9cdf1ea1e1253fd1f16f76488b27e05c7e761ed562cc65e049a592796`.
- Packet schema: emitted as `epr.v1` while the shared worktree's v2 schema migration was in progress; retained byte-for-byte rather than rewritten after the run.
- Human decision: none. `epr decide` was never run.

`packet.json` is the full attempt log: it retains the assembled inputs, raw
outputs, normalized outputs, run metadata, hashes, and semantic proposal. The
terminal transcripts and generated proposal files are retained beside it.

## Why construction fell back to batch authoring

The live attempt demonstrated that the PR path runs, but its Merge suggestion
is advice only. No human authorized a merge, and this task explicitly forbids
inventing decisions. A PR-per-source construction history therefore could not
be completed honestly. The final fixture was batch-authored after this attempt,
with that limitation disclosed in the fixture README and origin record.
