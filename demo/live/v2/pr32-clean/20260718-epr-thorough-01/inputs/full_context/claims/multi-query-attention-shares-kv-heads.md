---
id: multi-query-attention-shares-kv-heads
statement: "Multi-query attention reduces autoregressive decoding bandwidth by sharing one set of keys and values across query heads."
topic: variants/mqa-gqa
status: established
tags: [multi-query-attention, kv-cache, decoding, attention-variants]
evidence:
  - source: arxiv:1911.02150
    stance: supports
    quote: "the different heads share a single set of keys and values"
    note: "Section 3 defines multi-query attention by removing the heads dimension from K and V."
  - source: arxiv:1911.02150
    stance: supports
    quote: "We have reduced the offensive n/d by a factor of h."
    note: "Section 3.1 gives the incremental decoding memory-access analysis."
resolution:
  state: resolved
  summary: >
    MQA keeps multiple query heads but stores and reads a single key/value stream
    per layer. This directly targets the KV memory-bandwidth bottleneck in
    autoregressive decoding. The original paper reports large decoding speedups
    with small quality changes on its translation and language-modeling tasks.
  open_questions:
    - "How much quality is recovered by grouped-query attention at intermediate numbers of KV heads?"
    - "How do MQA/GQA tradeoffs change with modern decoder-only LLM scale and long-context KV caches?"
  would_resolve: "Grouped-query and modern LLM ablation studies that vary the number of KV heads under fixed model size and serving constraints."
related:
  - multi-head-attention-attends-multiple-subspaces
---

## Discussion

MQA separates query-head diversity from key/value-cache size. It preserves
multiple query heads, so each output token can still form several attention
patterns, but all heads read from the same cached key/value tensors. This makes
it a systems-motivated attention variant: the architectural change primarily
targets memory bandwidth during decoding, not the mathematical definition of
softmax attention.
