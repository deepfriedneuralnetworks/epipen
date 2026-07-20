# Contributing to the COVID-origins knowledge base

This KB exists to preserve the structure of a live disagreement. Contributions
should make a crux more inspectable, not make one side's story longer.

## Before adding a claim

1. Name the mechanism or counterfactual precisely. “Lab leak” and “market
   origin” are usually too coarse.
2. Ask whether the proposed claim is an observation, a causal interpretation,
   a model output, or an adjudication. Do not combine those layers.
3. Search existing claims for the same crux. Prefer narrowing or linking over a
   near-duplicate.
4. State what new evidence would change the claim in
   `resolution.would_resolve`.

## Evidence rules

- Retrieve the real source and pin exact text under `sources/raw/` with an
  adjacent provenance JSON containing non-empty `source_id`, full-URL `ref`,
  `retrieved_at`, and a matching `sha256`.
- Copy evidence quotes byte-for-byte. Preserve strange spacing, Unicode, and
  line breaks. If readable extraction is impossible, disclose that boundary
  and add a separately retrieved source; never repair a quote silently.
- Add a source record only for an ingested ledger row. Every source record must
  include the full canonical `url`.
- Put a DOI, PMID, or PMCID in frontmatter only when the exact identifier occurs
  in the pinned payload.
- Record failed retrievals as `skipped`, including endpoint and failure text.
  Do not replace a blocked primary source with an unlabeled snippet or mirror.
- A video may be cited only from a genuinely retrieved transcript. A watch page
  is not a transcript.

## Disagreement rules

- Use `status: contested` when the evidence-to-claim mapping is genuinely
  disputed, not merely because the topic is controversial.
- Keep opposing interpretations on one claim with `supports`, `contradicts`, or
  `qualifies` stances. Do not average them into a vague midpoint.
- Distinguish shared lineage from corroboration. ACX quoting a judge and
  Rootclaim quoting ACX do not create three independent sources.
- Keep “unusual” separate from “diagnostic,” “proposed” from “performed,”
  “early epicenter” from “first spillover,” and “not purposefully engineered”
  from “not research-related.”
- Do not multiply likelihood factors unless the independence claim is explicit.
  Record shared causes or nested conditioning in the discussion.

## Status discipline

Claims marked `established` must satisfy `coverage.yaml`: at least two distinct
supporting sources and at least one peer-reviewed source. Methodological or
adjudicative claims grounded only in essays should remain `emerging` even when
the reasoning appears compelling.

## Authorship boundary

This KB is batch-authored knowledge work. Do not add `.epistemic/`, packets,
decisions, or language implying human review or merge under the protocol. A
future reviewed change must preserve the distinction between this authored
baseline and any genuinely decided Epistemic PR.

## Verification

Run:

```bash
.venv/bin/python kbs/covid-origins/construction-attempts/verify_kb.py
uv run --extra dev pytest -q tests/test_covid_kb.py
```

Then run the frozen-input checks from the repository root. A contribution is
not acceptable if any file under `fixtures/`, `demo/live/`, or
`demo/experiment-inputs/` changed.

