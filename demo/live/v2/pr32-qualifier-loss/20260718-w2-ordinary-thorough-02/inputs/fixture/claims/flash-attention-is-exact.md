---
id: flash-attention-is-exact
statement: "FlashAttention computes exact softmax attention — it is an IO/memory optimization, not an approximation."
topic: efficiency/flash-attention
status: established        # established | contested | open | refuted | emerging
tags: [flash-attention, exact-attention, kv-io, efficiency]
evidence:
  - source: arxiv:2205.14135      # FlashAttention
    stance: supports
    quote: "Fast and Memory-Efficient Exact Attention with IO-Awareness"
    note: "Title and §3: output is mathematically identical to standard attention; tiling + online softmax only change the order/locality of computation."
  - source: arxiv:2307.08691      # FlashAttention-2
    stance: supports
    quote: "exact attention with better parallelism and work partitioning"
    note: "Reaffirms exactness while improving GPU utilization."
resolution:
  state: resolved
  summary: >
    Well-established and uncontested: FlashAttention reorders and fuses the
    attention computation to cut HBM traffic, but the result equals standard
    attention up to floating-point non-associativity. It is frequently
    *mis*-grouped with approximate-attention methods (sparse/linear), which is a
    terminology error, not a genuine scientific disagreement.
  open_questions: []
  would_resolve: ""
related:
  - flash-attention-memory-is-linear
  - online-softmax-enables-streaming-attention
---

## Discussion

The distinction matters because "efficient attention" spans two very different
families: **approximate** methods (linear/kernel attention, block-sparse
patterns) that change *what* is computed, and **exact** methods like
FlashAttention that change only *how* it is computed (memory layout and IO).
FlashAttention belongs to the second family — accuracy is unchanged; only
speed and memory improve, and the gains are IO-bound and hardware-dependent.

This is an example of an **`established`** claim: multiple high-reliability
sources agree and there is no substantive counter-evidence. Contrast with a
**`contested`** claim, where `evidence` carries `contradicts` entries and the
`resolution` block does the real work of weighing them — see the schema notes in
[`CONTRIBUTING.md`](../CONTRIBUTING.md).
