# Isolated live construction attempt 01

- Command: `epr new https://pubmed.ncbi.nlm.nih.gov/29111915/ -m "Assess what this retrieved egg-consumption evidence can support, preserving study design, population, endpoint, and uncertainty." --runner codex --effort focused --id eggs-live-construction-01`
- Isolation: a temporary root containing a fresh copy of the attention fixture and its own `work/kb` git repository.
- First launch: failed before model execution because sandbox DNS was unavailable; the complete traceback is retained in `terminal-sandbox-network-blocked.typescript`.
- Retried launch: network-enabled, genuine Codex runner, successful.
- Outcome: 6/6 deterministic checks passed, no promoted model concern, suggested disposition `merge`.
- Packet SHA-256: `e08d4fe9cdf1ea1e1253fd1f16f76488b27e05c7e761ed562cc65e049a592796`.
- Artifact shape: declares `epr.v1` but carries v2-era fields from an in-progress migration. It is retained byte-for-byte as an unvalidated run receipt; both the current `Packet` reader and frozen `LegacyPacketV1` reader reject it.
- Input identity boundary: the isolated attempt began from `attention-wiki` and retrieved URL-page bytes under `url:pubmed-ncbi-nlm-nih-gov-29111915` (SHA-256 `284380e017b9115022056614c3193d23c84b2a3c94f52fb21bd0f9a443900233`). The final Eggs fixture independently uses canonical NCBI EFetch bytes under `pubmed:29111915` (SHA-256 `d68c80835c61a9b2201dc6da217e378dd833442ea38749f018379d1abbe9f96f`); no equivalence is claimed.
- Human decision: none. `epr decide` was never run.

`packet.json` is the preserved attempt log: it retains the assembled inputs,
raw outputs, normalized outputs, run metadata, hashes, and semantic proposal,
but is not accepted by a supported packet schema. The terminal transcripts and
generated proposal files are retained beside it.

## Why construction fell back to batch authoring

The live attempt demonstrated that the PR path runs, but its Merge suggestion
is advice only. No human authorized a merge, and this task explicitly forbids
inventing decisions. A PR-per-source construction history therefore could not
be completed honestly. The final fixture was batch-authored after this attempt,
with that limitation disclosed in the fixture README and origin record.
