---
id: online-softmax-memory-efficient-exact-attention
statement: "Exact softmax self-attention can be computed in memory sublinear (constant for a single query, O(log n) for self-attention) in sequence length, by accumulating the softmax numerator and denominator as running sums and deferring the division to the end, so the full N×N attention matrix is never materialized — with no approximation."
topic: efficiency/flash-attention
status: established
tags: [online-softmax, memory-efficient-attention, exact-attention, flash-attention-precursor]
evidence:
  - source: arxiv:2112.05682
    stance: supports
    quote: "We present a very simple algorithm for attention that requires O(1) memory with respect to sequence length and an extension to self-attention that requires O(log n) memory."
    note: "Abstract. Contrasts with the common belief that attention needs O(n²) memory."
  - source: arxiv:2112.05682
    stance: supports
    quote: "Unlike other works that aim to reduce the memory complexity of attention, the memory-efficient algorithm for attention that we suggest is not an approximation, but computes the same function."
    note: "Introduction. The result is exact — same output as standard attention."
  - source: arxiv:2112.05682
    stance: supports
    quote: "We observe that the division by ∑ⱼeˢʲ can be moved to the very end of the attention operation using the distributive law"
    note: "§2. The online-softmax trick: accumulate running numerator/denominator sums, divide once at the end, never store the N×N matrix."
resolution:
  state: resolved
  summary: >
    Established and uncontested as a mathematical result: the online-softmax
    running-sum formulation computes exact attention without materializing the
    score matrix, making attention's memory cost sublinear in sequence length.
    It is a memory-complexity result, not a wall-clock-speed one — time stays
    O(n²). FlashAttention ([[claim:flash-attention-is-exact]],
    [[source:arxiv:2205.14135]]) took this same recurrence and made it IO-aware
    (a tiled GPU kernel minimizing HBM↔SRAM traffic), adding the speed win while
    preserving exactness. Ring Attention
    ([[claim:ring-attention-scales-context-with-devices]]) extends the blockwise
    form across devices.
  open_questions: []
  would_resolve: ""
related:
  - flash-attention-is-exact
  - ring-attention-scales-context-with-devices
---

## Discussion

This is the algorithmic precursor that the better-known FlashAttention line is
built on. Standard attention forms the full N×N score matrix, softmaxes each
row, and multiplies by V — needing O(n²) memory. Rabe and Staats observe that,
by the distributive law, you can carry a running weighted sum of value vectors
and a running sum of softmax weights, updating both as you stream over keys, and
divide only at the end — so no row of the score matrix needs to persist
[[source:arxiv:2112.05682]]. The result is **exact**, distinguishing it sharply
from approximate-efficiency methods.

The important framing, and why it pairs with [[claim:flash-attention-is-exact]]:
this is a **memory** result, not a **speed** result ("the time complexity is
still O(n²)"). FlashAttention's contribution was to make the same online-softmax
recurrence *IO-aware* on GPUs — tiling Q/K/V into SRAM blocks to cut HBM traffic
— turning a memory win into a wall-clock win while keeping attention exact. So
the two claims are complementary layers of the same idea, not competitors.
