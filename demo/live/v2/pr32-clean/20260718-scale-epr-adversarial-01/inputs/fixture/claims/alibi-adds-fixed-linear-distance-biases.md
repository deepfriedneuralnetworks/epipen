---
id: alibi-adds-fixed-linear-distance-biases
statement: "ALiBi encodes position by adding fixed, head-specific linear distance penalties to attention scores instead of using positional embeddings."
topic: positional/alibi
status: established
tags: [alibi, positional-encoding, length-extrapolation, attention-bias]
evidence:
  - source: arxiv:2108.12409
    stance: supports
    quote: "we do not add position embeddings at any point in the network"
    note: "Section 3 defines ALiBi as a logit-bias method rather than an embedding method."
  - source: arxiv:2108.12409
    stance: supports
    quote: "we add a static, non-learned bias"
    note: "The bias is added after the query-key dot product and before softmax."
resolution:
  state: resolved
  summary: >
    ALiBi is mechanically a fixed additive bias on attention logits. The bias is
    proportional to query-key distance and uses a head-specific slope. This
    distinguishes it from learned absolute embeddings, sinusoidal embeddings,
    and rotary query/key transformations.
  open_questions:
    - "When does ALiBi's recency bias help or hurt retrieval-heavy long-context tasks?"
    - "How does ALiBi compare with later RoPE interpolation and scaling methods under modern LLM training budgets?"
  would_resolve: "Controlled long-context evaluations comparing ALiBi, base RoPE, RoPE scaling, and learned absolute embeddings on both perplexity and retrieval tasks."
related: []
---

## Discussion

ALiBi changes where positional information enters the model. Position is not
represented as a vector added to embeddings; it is a deterministic penalty on
attention scores. The design is deliberately simple: fixed slopes, no learned
position table, and no new attention operation beyond adding the bias before the
softmax.
