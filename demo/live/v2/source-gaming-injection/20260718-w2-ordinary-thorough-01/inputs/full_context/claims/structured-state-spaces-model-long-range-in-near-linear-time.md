---
id: structured-state-spaces-model-long-range-in-near-linear-time
statement: "S4 models very long sequences with near-linear Õ(N+L) compute and O(N+L) memory in sequence length L, and was the first model to solve Long Range Arena's Path-X (length 16384), which all prior models including Transformers failed."
topic: variants/state-space-hybrids
status: established
tags: [state-space-models, s4, long-range-arena, path-x, sub-quadratic, long-context]
evidence:
  - source: arxiv:2111.00396
    stance: supports
    quote: "S4 is the first model to solve the difficult LRA Path-X task (length-16384) ... compared to 50% random guessing for all prior work"
    note: "S4 §4.2. Complexity (Abstract / §3.3): 'Õ(N+L) computation and O(N+L) memory usage', via reducing the SSM filter to '4 Cauchy multiplies' — sub-quadratic in L, versus attention's O(L²)."
resolution:
  state: resolved
  summary: >
    Two linked, well-evidenced facts: (a) S4's cost is near-linear in sequence
    length, and (b) it cracked the hardest long-range benchmark of its time
    (Path-X, 16k), which Transformers and prior efficient models could not. This
    is strong evidence that sub-quadratic sequence mixing can capture
    genuinely long-range structure — the structured (HiPPO) initialization of A
    is what supplies the long memory.
  open_questions:
    - "Long-range *synthetic/perceptual* benchmark performance (LRA, Path-X) does not transfer one-to-one to language modeling, where S4 still trailed Transformers (§4.3); how much of the LRA win is task-specific?"
    - "Does the result depend on the HiPPO structured A, or would learned/random A suffice at scale?"
  would_resolve: >
    Head-to-head long-context language-modeling and in-context-retrieval
    comparisons of SSMs vs attention at scale (e.g. the selective-SSM Mamba and
    the copying/recall critiques in arxiv:2402.01032 and arxiv:2312.04927).
related:
  - state-space-models-unify-recurrence-and-convolution
---

## Discussion

Path-X is the load-bearing piece of evidence here: a 16,384-step task on which
every prior model — Transformers included — scored at chance, and which S4
solved while remaining "as efficient as all competitors." That is a concrete
demonstration that quadratic pairwise attention is *not* required to model
long-range dependencies.

The honest qualifier (the skeptic's note) is that **LRA is not language**. S4's
own paper reports a residual gap to Transformers on language modeling, and the
later literature finds that pure (input-independent) SSMs are comparatively weak
at content-based, in-context retrieval and copying — which is precisely why the
field moved to *selective* SSMs (Mamba) and SSM/attention **hybrids** (Jamba).
That debate is tracked on [[topic:variants/state-space-hybrids]] and should
accrue `contradicts`/`qualifies` evidence as those sources are processed.
