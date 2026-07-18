---
id: arxiv:2111.00396
type: paper
title: "Efficiently Modeling Long Sequences with Structured State Spaces"
authors: ["Gu, A.", "Goel, K.", "Ré, C."]
year: 2021
url: https://arxiv.org/abs/2111.00396
accessed: 2026-06-24
archive_url: ""
reliability: peer-reviewed        # ICLR 2022 (Outstanding Paper Honorable Mention)
processed_by: subquadratic-diver
claims_touched:
  - state-space-models-unify-recurrence-and-convolution
  - structured-state-spaces-model-long-range-in-near-linear-time
references_relevant:
  - arxiv:1706.03762        # Attention Is All You Need (the quadratic baseline)
  - arxiv:2008.07669        # HiPPO: the structured-A memory theory S4 builds on
data: []
---

## Summary

S4 makes the **state space model (SSM)** a practical, general sequence model. An
SSM is a linear dynamical system — `x'(t) = Ax(t) + Bu(t)`, `y(t) = Cx(t) +
Du(t)` — that maps an input sequence to an output sequence. Its key property is
that it can be computed two equivalent ways: as a **recurrence** (RNN-like,
constant work per step) or as a **global convolution** (parallelizable, FFT-
computable). S4's contribution is a new parameterization of the state matrix `A`
(a low-rank + normal decomposition reducing to a Cauchy kernel) that makes this
both numerically stable and **near-linear** in sequence length, where prior SSMs
were computationally prohibitive.

> "We propose the Structured State Space sequence model (S4) based on a new
> parameterization for the SSM, and show that it can be computed much more
> efficiently than prior approaches while preserving their theoretical
> strengths." (Abstract)

## Key findings

- **Dual recurrent/convolutional form.** "SSMs can be computed either as a
  recurrence ... or convolution" (Fig 1); the convolutional view "is a single
  (non-circular) convolution and can be computed very efficiently with FFTs"
  (§2.4). This gives parallel training *and* O(1)-per-step recurrent inference.
- **Near-linear cost.** S4 needs "Õ(N+L) computation and O(N+L) memory usage,
  which is essentially tight for sequence models" (Abstract); §3.3 reduces the
  convolution filter to "4 Cauchy multiplies, requiring only Õ(N+L) operations"
  — sub-quadratic in sequence length L, vs attention's O(L²).
- **Structured A for long memory.** S4 reparameterizes `A` "as the sum of a
  low-rank and normal term" (§3.2), inheriting the HiPPO theory; using a
  structured rather than random `A` was what made SSMs capture long dependencies
  (e.g. sequential-MNIST 60% → 98%, §2.2).
- **Long-range evidence.** "S4 is the first model to solve the difficult LRA
  Path-X task (length-16384) ... compared to 50% random guessing for all prior
  work" (§4.2), and reports SoTA across the Long Range Arena, 91% on sequential
  CIFAR-10, and generation "60× faster" than a Transformer (Abstract).

## Method / scope

Theory + broad empirical study: Long Range Arena, pixel-level image
classification (sCIFAR), audio, and language modeling, at sequence lengths up to
16k. S4 is **not** an attention mechanism — it replaces attention with a linear
time-invariant SSM layer; it is the foundation of the S4D/DSS → H3 → Mamba line.

## Caveats

- **Not a drop-in for content-based reasoning.** As a *linear time-invariant*
  system, S4's dynamics do not depend on the input content (unlike attention,
  which compares every pair of tokens, and unlike Mamba's later input-dependent
  "selective" SSM). The paper itself notes a residual "gap compared to
  Transformers for language modeling" (§4.3).
- **Initialization/parameterization sensitivity.** The structured-`A` (HiPPO)
  initialization is load-bearing; the paper notes the original parameterization
  "can sometimes suffer from numerical instabilities" (§3.4), motivating later
  diagonal variants (S4D/DSS).
- This source predates the selective-SSM (Mamba) and SSM↔attention-duality
  (Mamba-2) work; claims about hybrids belong with those later sources.
