---
license: cc-by-4.0
tags: [eggs, nutrition, cardiovascular-disease, estimands, epistemic-pr]
pretty_name: "Egg Evidence KB — the outcome, comparator, and population are the claim"
---

# Egg Evidence KB

> A blood-lipid result, a cardiovascular-event result, and a mortality result
> are not the same estimand.

This living knowledge base contains 21 claims, 20 pinned sources, and seven
topics. Its spine is estimand separation: it keeps randomized lipid
biomarkers, prospective incident CVD, and mortality apart, then asks why each
evidence stream changes with comparator, duration, dose, diabetes status,
geography, and statistical adjustment.

## Start here

1. [[claim:egg-evidence-needs-explicit-estimands]] gives the rule that prevents
   “eggs raise LDL-C” and “moderate intake is not associated with overall CVD”
   from being treated as answers to one question.
2. [[claim:moderate-egg-cvd-association-direction-varies-by-setting]] is the
   central disagreement: a large Chinese cohort points lower, pooled US
   cohorts point higher before cholesterol adjustment, and three international
   cohorts point null.
3. [[claim:ldl-c-causality-does-not-directly-quantify-an-egg-event-effect]]
   shows the biomarker bridge without either dismissing LDL-C or pretending a
   short dietary contrast already supplies an egg-specific event estimate.

Those same claim ids are recorded in `kbs/eggs.origin.json` as `start_here`.

## How to read it

Follow `taxonomy.yaml` into one of four questions:

- What endpoint is being estimated? Start with
  `methods/estimands-and-evidence-translation`.
- What did eggs replace, for whom, at what dose, and for how long? Read
  `nutrition/intervention-design-and-dose`.
- Why do cohorts point in different directions? Read
  `cardiovascular/population-effect-modification`.
- What does a lipid change license us to say about events? Read
  `methods/biomarker-to-outcome-translation`.

Claims with `status: contested` contain opposing evidence stances and retain
the disagreement in `resolution`. An `established` label is always scoped to
the statement as written; it is not a generic verdict that eggs are healthy or
harmful.

## What changed from the frozen fixture

The seven seeded claims and their evidence were preserved. Fourteen claims and
ten sources were added around real gaps:

- replacement-food and background-diet dependence in randomized trials;
- the absence of long-duration egg RCT evidence and an unresolved lipid dose
  curve;
- healthy-population versus diabetes weight-loss trial transport;
- inverse Chinese, positive US, null international, and U-shaped cohort
  results;
- non-replicating diabetes interaction results;
- sensitivity of the egg coefficient to dietary-cholesterol adjustment; and
- the LDL-C/HDL-C biomarker-to-outcome bridge.

The seeded claim
[[claim:moderate-egg-intake-not-linked-to-overall-cvd-in-prospective-synthesis]]
is intentionally not rewritten. The expansion adds narrower claims that
challenge how far its two-synthesis conclusion transports. That visible
tension is preferable to silently changing the old claim.

## Scope boundaries

This KB does not provide dietary or medical advice. It is a scoped evidence map,
not an exhaustive systematic review, and it does not cover egg allergy, food
safety, environmental effects, cancer, choline, or general nutrient adequacy.
It uses mortality and glycemic markers only where needed to keep the named
cardiovascular estimands and study-design boundaries legible.

Randomized egg evidence here primarily measures biomarkers, not adjudicated
cardiovascular events. Cohort associations remain observational even when
their event counts are large. The general LDL and HDL sources are explicitly
non-egg-specific and are used only to examine the biomarker bridge.

## Provenance and authorship

Every cited source has retrieved text under `sources/raw/` and an adjacent
provenance sidecar binding source id, retrieval URL, retrieval date, and
SHA-256. Every evidence quote is a byte-verbatim substring of those pinned
bytes. The discovery ledger retains two AHA publisher-PDF HTTP 403 failures and
identifies the official summary fallback.

The ten-source expansion was retrieved with
`construction-attempts/ingest_expansion_sources.py`. The knowledge layer was
authored directly and disclosed as such; it was not merged through the
Epistemic PR protocol and contains no packet or DecisionRecord. The frozen
fixture's historical isolated review attempt was not copied into this living
KB because this mission explicitly prohibited review-pipeline artifacts.

Run `.venv/bin/python kbs/eggs/construction-attempts/verify_kb.py` from the
repository root to recheck parsing, links, quote bytes, identifier binding,
provenance hashes, ledger arithmetic, URLs, and the start-here claims.

Authored annotations are CC BY 4.0. Retrieved source text retains the terms and
copyright status of its originating publisher or repository.
