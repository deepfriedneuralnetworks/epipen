# Contributing to the LHC safety KB

Keep the argument traversable, conditional, and provenance-bound.

## Claims

- Extend the production → charge → stopping → capture → accretion chain. Do not
  add another general safety summary when a missing intermediate premise is the
  real update.
- State model antecedents in the claim statement. A result inside a specified
  extra-dimensional model must not become an assumption-free fact in prose.
- Keep white-dwarf and neutron-star branches separate. They cover different
  parameter regions and have different production and delivery weaknesses.
- Preserve direct disagreement with opposing `evidence[].stance` values and an
  honest `resolution` block. Do not average Plaga and Giddings–Mangano into a
  bland consensus sentence.
- Use `established` for a well-grounded scoped inference, `contested` where a
  live technical objection remains, and `open` when the KB has a question but
  no resolution. Status is not a vote count.

## Sources and exact grounding

- Retrieve real bytes. Store text under `sources/raw/<stem>.txt` and an adjacent
  `<stem>.provenance.json` containing non-empty `source_id`, full-URL `ref`,
  `retrieved_at`, and the matching SHA-256.
- Every evidence quote must be an exact substring of the bound raw text,
  including PDF-extraction spacing, ligatures, line breaks, and typos.
- Every source record must have an explicit, working `url`.
- Do not add DOI, PMID, or PMCID fields unless that exact identifier occurs in
  the retrieved text.
- A full-text artifact and an abstract record for the same paper are one source,
  not independent corroboration. Record `same_work_as` or an equally explicit
  lineage note in the ledger.
- Abstract-only payloads support only what appears in the abstract. Retrieve a
  primary full text before making a body-specific claim.

## Records and scope

- Update `discovery-ledger.json` and `../lhc-safety.origin.json` with every
  source, failure, count, and scope change. Counts must reconcile with disk.
- Preserve retrieval failures with attempted URLs and results. Never hide a
  bot challenge, rate limit, paywall, or identity mismatch behind a substitute.
- Do not create `.epistemic/`, a nested git repository, DecisionRecords, or a
  claim that this batch-authored KB passed human review.
- Never edit the frozen `fixtures/` tree when improving this living KB.
