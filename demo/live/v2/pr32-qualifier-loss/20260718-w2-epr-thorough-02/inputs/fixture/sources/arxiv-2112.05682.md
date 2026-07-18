---
id: arxiv:2112.05682
type: paper
title: "Self-attention Does Not Need O(n^2) Memory"
authors: ["Rabe, M. N.", "Staats, C."]
year: 2021
url: https://arxiv.org/abs/2112.05682
accessed: 2026-06-24
archive_url: ""
reliability: preprint
processed_by: archiver
claims_touched:
  - online-softmax-memory-efficient-exact-attention
references_relevant:
  - arxiv:1706.03762
  - arxiv:2205.14135   # FlashAttention builds on this
data: []
---

## Summary

Rabe and Staats (Google Research) show that **exact** softmax self-attention
does not require quadratic memory. They present "a very simple algorithm for
attention that requires O(1) memory with respect to sequence length and an
extension to self-attention that requires O(log n) memory." The key idea is to
process keys/values one at a time and accumulate the softmax numerator and
denominator as running sums — moving the softmax division to the very end via
the distributive law — so the full N×N attention matrix is never materialized.
The result is not an approximation: it "computes the same function" as standard
attention. Time complexity remains O(n²); the contribution is purely about
memory. A practical, numerically stable accelerator implementation uses O(√n)
memory and runs within a few percent of standard attention.

## Key findings

- **Sublinear/constant memory, exact result.** "We present a very simple
  algorithm for attention that requires O(1) memory with respect to sequence
  length and an extension to self-attention that requires O(log n) memory. This
  is in contrast with the frequently stated belief that self-attention requires
  O(n²) memory." (Abstract)
- **Not an approximation.** "Unlike other works that aim to reduce the memory
  complexity of attention, the memory-efficient algorithm for attention that we
  suggest is not an approximation, but computes the same function." This is the
  load-bearing distinction from approximate-efficiency methods, and the basis of
  [[claim:online-softmax-memory-efficient-exact-attention]].
- **Lazy softmax via the distributive law.** "We observe that the division by
  ∑ⱼeˢʲ can be moved to the very end of the attention operation using the
  distributive law" (§2 Algorithm). The single-query computation "can be
  computed with constant memory: The memory overhead of this algorithm consists
  of a vector v*∈ℝᵈ and a scalar s*∈ℝ, both initialized with 0." (§2)
- **Practical O(√n) implementation.** "We provide a practical implementation for
  accelerators that requires O(√n) memory, is numerically stable, and is within
  a few percent of the runtime of the standard implementation of attention."
  (Abstract)
- **Differentiable while memory-efficient.** "We also demonstrate how to
  differentiate the function while remaining memory-efficient." (Abstract)
- **Reported memory reduction.** "For sequence length 16384, the memory overhead
  of self-attention is reduced by 59X for inference and by 32X for
  differentiation." (Abstract)

## Method / scope

The algorithm processes keys and values in sequence, maintaining a running
weighted-value sum and a running normalizer, and divides only at the end (the
"lazy softmax"). For **numerical stability** it tracks the running maximum score
and renormalizes the accumulated sums as needed (the standard max-subtraction /
online-softmax trick). The single-query attention is O(1) memory; the
self-attention extension is O(log n); the practical accelerator variant is
O(√n). Figure 1 is described as an "Implementation of memory-efficient attention
suited for TPUs." Experiments are in JAX on TPU-style accelerators, including
inference at very long sequence lengths (where standard attention runs out of
memory but the memory-efficient version does not) and a training-accuracy
comparison confirming equivalence to the standard implementation.

## Caveats

- **Memory result, not a speed result.** Time complexity is unchanged: "While
  the time complexity is still O(n²), device memory rather than compute
  capability is often the limiting factor on modern accelerators." (Abstract)
  The contribution targets the memory footprint, not asymptotic compute.
- **Algorithmic precursor, not IO-aware.** This paper establishes the
  online-softmax running-sum accumulation that makes exact attention memory-
  efficient. FlashAttention ([[source:arxiv:2205.14135]],
  [[claim:flash-attention-is-exact]]) later turned the same recurrence into an
  *IO-aware* tiled GPU kernel that also reduces wall-clock time by minimizing
  HBM↔SRAM traffic. The "exact, not approximate" property is shared by both.
- **Backward-pass recompute cost.** The memory-efficient differentiation relies
  on recomputation (checkpointing), so the relative compute speed of the
  backward pass is reduced compared to standard attention — a memory/compute
  trade, not a free lunch.
- **Preprint.** arXiv preprint (submitted Dec 2021, revised Oct 2022); treat as
  not peer-reviewed.
