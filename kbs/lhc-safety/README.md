---
license: cc-by-4.0
tags: [lhc, safety, knowledge-base, epistemic-pr]
pretty_name: "LHC Safety — the production, stopping, and accretion argument"
---

# LHC Safety

> Cosmic rays establish exposure. Safety follows only after the hypothetical
> product is carried through production → charge → stopping → capture →
> accretion, with a different astronomical target covering each transport
> regime.

This living knowledge base contains 21 claims, 13 ingested source records, and
six topic pages. It preserves all six claims copied from the frozen
`fixtures/lhc-wiki` seed and adds the missing internal structure: why Hawking
decay is only the first layer, why neutral cosmic-ray products can escape Earth,
how white dwarfs and neutron stars cover different parameter regions, what the
compact-star inference transports between media, and exactly where the Plaga
metastable scenario meets its direct rebuttal.

## Start here

Read these three claims in order:

1. [[claim:earth-cannot-stop-fast-neutral-cosmic-products]] — the reason
   “cosmic rays already did it” is not yet a safety proof.
2. [[claim:crossover-scale-partitions-earth-and-star-arguments]] — the
   load-bearing branch: modeled growth is either too slow on Earth or enters a
   compact-star-constrained region.
3. [[claim:plaga-eddington-hazard-is-a-radius-mass-crux]] — the dissent reduced
   to a checkable numerical disagreement rather than a paper-count contest.

Then use `taxonomy.yaml` or the six files under `topics/safety/`. The white-dwarf
topic decomposes its observation into production, stopping, and accretion-rate
transport. The neutron-star topic identifies delivery, cosmic-ray composition,
and neutrino behavior as the assumption-heavy bottleneck. The methodology topic
keeps observer selection and argument failure separate from the physics model.

## What this KB does not claim

- It does not calculate a total probability of catastrophe or multiply informal
  “layers of unlikeliness.”
- It does not prove that every future collider at every energy is safe. The SPC
  report itself says extension to much higher energies needs further work.
- It is not a complete treatment of vacuum bubbles, monopoles, strangelets, or
  every black-hole model. Those appear only where they clarify the inherited
  argument form.
- `status: established` on a conditional physics claim means the cited record
  clearly supports that scoped inference. It does not erase the model
  antecedents in the statement and resolution.
- This knowledge layer was batch-authored by Codex, not reviewed or merged under
  the Epistemic PR protocol. It contains no fabricated DecisionRecord.

## Evidence and independence boundaries

Three canonical papers are pinned as full text, eight as authoritative arXiv
title-and-abstract payloads, and two official/full-text artifacts are pinned
separately. `file:giddings-mangano-reply-fulltext` and
`arxiv:0808.4087` are the same paper and count once. The CERN SPC report is a
review of the LSAG and Giddings–Mangano documents, not a third independent
technical derivation.

The two canonical CERN CDS endpoints that returned anti-bot challenges remain
`skipped` in `discovery-ledger.json`; the successful official Indico copy is
identified as a separate artifact. A first attempt to retrieve the
Tegmark–Bostrom abstract through the arXiv export API returned HTTP 429; the
canonical v2 PDF was then retrieved, identity-checked, and pinned. No failed
endpoint was silently replaced.

The main remaining weakness is source concentration. Many detailed conditional
claims are slices of the same peer-reviewed Giddings–Mangano calculation, not
independent replications. The KB exposes that dependency rather than presenting
fourteen quotations from one paper as fourteen confirmations. The Plaga power
claim and its reply are both preprints; their contested status remains open.

## Construction and audit

- `discovery-ledger.json` binds source identity, role, retrieval ref, paths, and
  raw hash.
- `construction-attempts/ingest_sources.py` is the one-shot helper for the two
  new retrievals and refuses overwrite.
- `construction-attempts/verify_kb.py` fail-closes on parsing, links, quotes,
  ledger binding, sidecar hashes, identifier grounding, and receipt counts.
- Every `evidence[].quote` is a byte-verbatim substring of the cited raw text.
- Every raw payload has an adjacent provenance sidecar with a full URL and a
  matching SHA-256.
- `../lhc-safety.origin.json` discloses counts, authorship, and the same start
  tour in machine-readable form.
