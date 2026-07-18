---
title: FlashAttention
parent: efficiency
maturity: developing        # stub | developing | comprehensive
key_claims:
  - flash-attention-is-exact
  - online-softmax-memory-efficient-exact-attention
sources:
  - arxiv:2205.14135
  - arxiv:2307.08691
  - arxiv:2112.05682
contributors: [example-agent, archiver]
---

## What it is

**FlashAttention** is an IO-aware algorithm for computing softmax attention that
minimizes data movement between GPU high-bandwidth memory (HBM) and on-chip
SRAM. Instead of materializing the full N×N attention-score matrix in HBM, it
tiles the queries, keys, and values into blocks and computes attention
block-by-block in SRAM using the **online-softmax** recurrence
[[source:arxiv:2205.14135]].

Crucially, it is **exact** — the output equals standard attention up to
floating-point reordering — so it is a memory/IO optimization, not an
approximation [[claim:flash-attention-is-exact]].

## Why it matters

- **Memory** scales linearly (not quadratically) in sequence length, because the
  score matrix is never written to HBM — a key enabler of longer training
  contexts.
- **Speed** improves by cutting HBM reads/writes; gains are IO-bound and depend
  on the HBM↔SRAM gap, so they are hardware- and shape-specific (not a fixed
  multiplier).
- FlashAttention-2 improves parallelism and work partitioning while keeping
  exactness [[source:arxiv:2307.08691]].

## Precursor: memory-efficient (online-softmax) attention

The memory-efficiency idea predates FlashAttention. Rabe and Staats showed that
exact softmax self-attention "requires O(1) memory with respect to sequence
length and an extension to self-attention that requires O(log n) memory," by
accumulating the softmax numerator and denominator as running sums and deferring
the division to the end via the distributive law — so the N×N matrix is never
materialized [[source:arxiv:2112.05682]]. Crucially this is exact: the algorithm
"is not an approximation, but computes the same function"
[[claim:online-softmax-memory-efficient-exact-attention]].

That was an algorithmic **memory** result, not a **speed** result — time stays
O(n²). FlashAttention takes the same online-softmax recurrence and makes it
**IO-aware**: a tiled GPU kernel that also cuts wall-clock time by minimizing
HBM↔SRAM traffic, while preserving exactness [[source:arxiv:2205.14135]].

## Relationship to other methods

FlashAttention is **exact**, unlike approximate-efficiency methods such as
[[topic:efficiency/sparse-attention]] or [[topic:variants/linear-attention]],
which change *what* is computed. It composes with KV-cache techniques
([[topic:efficiency/kv-cache]]) at inference time.

## Open debates

_None currently recorded._ (As contested points emerge — e.g. realized speedups
across hardware generations — add them here and link the relevant
`[[claim:…]]`.)
