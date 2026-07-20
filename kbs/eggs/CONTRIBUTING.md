# Contributing to the Egg Evidence KB

Keep the target question visible. Every egg-effect claim must name, when the
source permits, the population, design, egg dose or intake contrast, comparator
or displaced food, outcome, and duration. LDL-C, apoB, lipid ratios, incident
CVD, cause-specific mortality, and all-cause mortality are not interchangeable.

## Evidence rules

- Retrieve every source for real. Store text in `sources/raw/<stem>.txt` and an
  adjacent provenance JSON with non-empty `source_id`, full retrieval `ref`,
  `retrieved_at`, and the exact byte SHA-256.
- Add a DOI, PMID, or PMCID only when that literal identifier occurs in the
  pinned source text. Every readable source record needs a working `url`.
- Copy evidence quotes byte-verbatim. Do not normalize punctuation, spaces,
  line breaks, or symbols. Verify quotes against the bound raw file before
  finishing.
- Add every attempt to `discovery-ledger.json`. A paywall, bot challenge, 403,
  or unusable payload is a `skipped` row with the attempted URL and result; it
  is never replaced by an undisclosed snippet.

## Interpretation rules

- Treat the comparator as part of a randomized-trial estimand. “Egg effect” is
  not enough when eggs replaced carbohydrate, an egg substitute, meat, or an
  uncontrolled usual diet.
- Do not transport a healthy-participant synthesis into diabetes, or a
  structured weight-loss trial into habitual intake, without a separate claim
  naming the bridge.
- Distinguish a per-unit linear model, a categorical threshold, and a U-shaped
  association. Never redraw a dose curve the source did not estimate.
- For effect modification, prefer an interaction estimate over comparing
  whether separate strata cross a significance threshold. Preserve failed
  replication as opposing `supports` and `contradicts` evidence.
- Keep randomized biomarkers separate from observational events. General LDL
  causality makes LDL-C relevant but does not itself produce an egg-specific
  event estimate; a rise in HDL-C is not automatic offsetting clinical credit.
- Record conflicts in a `status: contested` claim and its `resolution` block.
  Do not average inverse, null, and positive cohort results into a bland
  universal verdict.

## Construction boundary

This living KB is directly authored. Do not create DecisionRecords, claim a
human merge, add a nested `.git` or `.epistemic` directory, or run the review
pipeline as part of knowledge construction. Keep
`through_epistemic_pr_protocol: false` in the origin receipt unless a future
human actually completes and records that protocol.

The expansion ingestion helper is one-shot by default and refuses to overwrite
pinned evidence. Its `--resume` option only accepts files from an interrupted
run after verifying source id, full retrieval URL, identifier, and checksum.

