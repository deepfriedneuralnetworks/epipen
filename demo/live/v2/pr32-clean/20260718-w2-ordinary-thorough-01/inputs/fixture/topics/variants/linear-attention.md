---
title: Linear Attention
parent: variants
maturity: developing
key_claims:
  - self-attention-is-approximately-low-rank
  - linformer-achieves-linear-complexity
sources:
  - arxiv:2006.04768
contributors: [subquadratic-diver]
---

## What it is

**Linear (sub-quadratic) attention** replaces the O(n²) softmax attention of the
standard Transformer [[source:arxiv:1706.03762]] with a mechanism whose time and
memory grow (sub-)linearly in sequence length n. Standard attention is quadratic
because it forms the full n×n score matrix; linear-attention methods avoid ever
materializing or fully computing that matrix.

Unlike [[topic:efficiency/flash-attention]], which computes attention **exactly**
and only reduces memory IO [[claim:flash-attention-is-exact]], linear-attention
methods are **approximate**: they change *what* is computed, trading exactness
for asymptotic speed.

## Two main families

1. **Low-rank projection.** Approximate the attention matrix by a low-rank
   surrogate. *Linformer* [[source:arxiv:2006.04768]] projects the length-n key
   and value matrices down to a fixed dimension k, then attends over k "summary"
   rows in O(nk) = O(n) time and memory
   [[claim:linformer-achieves-linear-complexity]]. The justification is that
   attention is approximately low-rank
   [[claim:self-attention-is-approximately-low-rank]].

2. **Kernel / feature-map attention.** Rewrite the softmax similarity as a dot
   product of feature maps φ(q)·φ(k), then use the associativity of matrix
   products to compute Σ φ(k)vᵀ once and reuse it — giving O(n) cost and, for the
   causal case, an RNN-like recurrence with O(1) time/memory per step.
   Representative work: Katharopoulos et al., *"Transformers are RNNs"*
   (arXiv:2006.16236), and *Performer* / FAVOR+ random features
   (arXiv:2009.14794). Both are on the reading frontier, not yet extracted.

Sparse/pattern attention (Longformer, BigBird) is a related sub-quadratic route
covered under [[topic:efficiency/sparse-attention]]; sequence-model hybrids
(Mamba, RWKV, RetNet) under [[topic:variants/state-space-hybrids]].

## Why it matters

- **Cost.** Quadratic attention dominates compute and memory at long context;
  sub-quadratic variants are what make very long sequences tractable to train and
  serve.
- **Decoding.** Kernel/recurrent forms expose a *constant-state* autoregressive
  decoder (no growing KV cache) — the same property SSM-style models chase.

## Key claims

- Self-attention is approximately low-rank
  [[claim:self-attention-is-approximately-low-rank]] — *established*, with open
  questions about sufficiency at long context / for decoder-only LMs.
- Linformer attains O(n) time and memory via fixed-k projection
  [[claim:linformer-achieves-linear-complexity]] — *established*.

## Open debates

- **Quality parity is contested.** Authors report "comparable"/"on par" results
  on encoder NLP benchmarks, but parity is task-dependent and not established for
  long-context retrieval or decoder-only LMs. Methods that discard spectral
  detail can bottleneck tasks that need (near) full-rank attention — exact
  copying, retrieval, induction. Add `contradicts`/`qualifies` evidence to the
  claims as it surfaces.
- **What "linear" assumes.** Low-rank projection presumes a bounded sequence
  length (projection is over the sequence axis); kernel methods need a feature
  map that approximates softmax well (the exact softmax kernel is
  infinite-dimensional). The asymptotic win is robust; the *approximation
  quality* is the live question.

## Reading frontier (sub-quadratic)

Queued for extraction: Performer (arXiv:2009.14794), "Transformers are RNNs"
(arXiv:2006.16236), Reformer (arXiv:2001.04451), Longformer (arXiv:2004.05150),
BigBird (arXiv:2007.14062), RetNet (arXiv:2307.08621), RWKV (arXiv:2305.13048),
Mamba (arXiv:2312.00752).
