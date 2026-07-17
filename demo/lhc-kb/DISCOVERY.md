# LHC fixture discovery

## Crux

Cosmic rays establish exposure, but the safety conclusion also requires the
transport → capture → accretion bridge.

The slice was intentionally stopped at 11 primary or institutional records:
the peer-reviewed 2008 safety review and technical backbone, a direct dissent
and reply, an independent exclusion paper, two risk-methodology critiques, two
RHIC precedents, and two CERN institutional records. Press pages, FAQs,
encyclopedias, and a proposed 20-source expansion were rejected because they
would add surface area without clarifying this crux.

## Ingestion boundary

- ArXiv records are pinned to explicit versions and contain title-and-abstract
  text only. `epr.ingest` stored each retrieved payload and adjacent SHA-256
  provenance; no PDF or paper body was processed.
- Reliability labels describe publication status, not whether a conclusion is
  correct. Plaga and the direct Giddings–Mangano reply remain labeled preprints.
- The two CERN record pages returned an anti-bot challenge during retrieval.
  They remain visible as `skipped` in `source_ledger.json`; no third-party text
  was silently substituted.
- Every claim quote is a verbatim substring of the corresponding committed raw
  payload; tests also verify ledger accounting, hashes, links, and parsing.

The machine-readable ledger is [`source_ledger.json`](source_ledger.json).
