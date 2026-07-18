---
id: multi-head-attention-attends-multiple-subspaces
statement: "Splitting attention into multiple heads on lower-dimensional projections lets the model jointly attend to different representation subspaces, outperforming a single head of the same total dimension."
topic: foundations/multi-head-attention
status: established
tags: [multi-head-attention, foundations, representation]
evidence:
  - source: arxiv:1706.03762
    stance: supports
    quote: "Multi-head attention allows the model to jointly attend to information from different representation subspaces at different positions. With a single attention head, averaging inhibits this."
    note: "§3.2.2. The base model uses h=8 heads with d_k=d_v=d_model/h=64, so total compute is similar to a single full-dimension head."
  - source: arxiv:1706.03762
    stance: supports
    quote: "Table 3: reducing to a single head is 0.9 BLEU worse than the best setting."
    note: "Ablation (rows varying h) shows degradation with one head and also with too many tiny heads."
resolution:
  state: resolved
  summary: >
    Supported by both the architectural argument and the paper's own head-count
    ablation. A single head must average over all positions in one subspace; h
    parallel heads on d_model/h-dim projections can specialize, at roughly equal
    total cost. Note the ablation also shows returns diminish (and reverse) when
    heads become too small — so "more heads" is not monotonically better.
  open_questions:
    - "How much of each head's capacity is actually used at modern scale, and how does the optimal head count shift? (later interpretability + GQA/MQA work bears on this)"
  would_resolve: "Head-ablation + head-importance studies at large scale; cross-reference GQA/MQA findings."
related:
  - softmax-attention-scaled-by-sqrt-dk
---

## Discussion

The benefit is representational, not merely computational: with `h` heads the
model can simultaneously run several distinct attention patterns (e.g. one head
tracking syntactic dependencies, another positional/local structure) and combine
them, whereas a single head collapses everything into one weighted average. The
paper holds total compute roughly fixed by setting each head's dimension to
`d_model/h`. This is foundational context for later work that *shrinks* the
key/value side specifically — grouped-query and multi-query attention
([[topic:variants/mqa-gqa]]) and latent KV compression
([[topic:variants/multi-head-latent-attention]]) — which trade some of this head
diversity for a smaller KV cache.
