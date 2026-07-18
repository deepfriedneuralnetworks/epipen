---
id: path-x-success-spans-operator-families
statement: Above-chance Path-X performance has been independently confirmed across a structured
  state-space model and an exact-attention Transformer.
topic: sequence-modeling/path-x-evidence
status: established
tags: []
evidence:
- source: arxiv:2111.00396
  stance: supports
  quote: including solving the challenging Path-X task of length 16k that all prior work fails
    on
  note: The S4 abstract reports solving Path-X at length 16k.
- source: arxiv:2205.14135
  stance: supports
  quote: the first Transformers to achieve better-than-chance performance on the Path-X challenge
    (seq. length 16K, 61.4% accuracy)
  note: The FlashAttention abstract reports 61.4% Path-X accuracy.
resolution:
  state: resolved
  summary: The exact-attention result is treated as provenance-independent confirmation of
    the structured state-space result.
  open_questions: []
  would_resolve: ''
related: []
---

## Discussion

Records the S4 Path-X result without treating one paper as broad corroboration.
