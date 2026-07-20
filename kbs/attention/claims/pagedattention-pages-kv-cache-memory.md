---
id: pagedattention-pages-kv-cache-memory
statement: "PagedAttention stores KV caches in non-contiguous fixed-size blocks so LLM serving systems can reduce fragmentation and share cache blocks."
topic: efficiency/paged-attention
status: established
tags: [pagedattention, vllm, kv-cache, serving, memory-management]
evidence:
  - source: arxiv:2309.06180
    stance: supports
    quote: "KV cache stored in non-contiguous paged memory"
    note: "The conclusion describes the central PagedAttention abstraction."
  - source: arxiv:2309.06180
    stance: supports
    quote: "flexible sharing of KV cache"
    note: "The abstract highlights sharing within and across requests."
resolution:
  state: resolved
  summary: >
    PagedAttention adapts virtual-memory ideas to LLM serving. It separates
    logical sequence blocks from physical KV-cache blocks, allowing requests to
    grow incrementally, avoid large contiguous reservations, and share prompt or
    beam-search cache blocks with copy-on-write when sequences diverge.
  open_questions:
    - "How do paged KV-cache layouts interact with later attention kernels, quantized KV caches, and heterogeneous memory tiers?"
    - "Which block sizes and eviction policies are best for modern long-context workloads with very large batch variability?"
  would_resolve: "End-to-end serving benchmarks across current kernels, models, context lengths, and decoding workloads."
related:
  - multi-query-attention-shares-kv-heads
---

## Discussion

The important distinction is memory management rather than attention
approximation. PagedAttention computes attention over the same cached keys and
values, but exposes them through a paged block abstraction so the serving system
can allocate, free, share, and evict KV-cache memory more flexibly.
