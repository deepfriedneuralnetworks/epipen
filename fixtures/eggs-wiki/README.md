---
license: cc-by-4.0
tags: [eggs, nutrition, cardiovascular-disease, estimands, epistemic-pr]
pretty_name: "Egg Evidence Wiki — outcomes and estimands kept separate"
---

# Egg Evidence Wiki

> A blood-lipid result, a cardiovascular-event result, and a mortality result
> are not the same estimand.

This compact fixture contains ten retrieved authoritative records, seven
claims, and three topics. It separates randomized blood-lipid evidence from
prospective cardiovascular-event and mortality evidence, while preserving
population, dose, duration, and geographic qualifications.

The fixture's authored annotations are CC BY 4.0. Retrieved source text retains
the terms and copyright status of its originating publisher or repository.

Every raw text and adjacent provenance sidecar was produced by
`epr.ingest`/`save_raw`. PubMed and PMC identifiers were accepted only after
the exact identifier appeared in the retrieved bytes. The AHA publisher PDF
endpoints returned HTTP 403; both failures are retained, and the tenth pinned
record is the official AHA Professional Heart Daily summary containing the
advisory DOI.

## Construction disclosure

One genuine focused `epr new` Codex attempt ran first in an isolated temporary
KB. It produced a hash-bound packet and suggested Merge, but no `epr decide`
was run. Because a model suggestion is not human merge authorization, this
fixture cannot honestly claim a PR-per-source merge history. The final claims,
topics, and readable source records therefore use a disclosed batch-authoring
fallback. The full attempt packet, terminal transcripts, triggering bytes, and
proposal files are retained under `construction-attempts/live-epr-new-01/`.

That preserved artifact is a migration-era, unvalidated run receipt rather
than a schema-valid packet: it declares `epr.v1` while carrying v2-era fields,
so both the current `Packet` reader and frozen `LegacyPacketV1` reader reject
it. The attempt also began from `attention-wiki` and retrieved the public page
as `url:pubmed-ncbi-nlm-nih-gov-29111915` (SHA-256 `284380e0…`); the final Eggs
fixture independently used canonical NCBI EFetch bytes as `pubmed:29111915`
(SHA-256 `d68c8083…`). No byte or identity equivalence is claimed.

Traversal is `taxonomy.yaml` → `topics/` → `claims/` → `sources/` → pinned raw
bytes and provenance.
