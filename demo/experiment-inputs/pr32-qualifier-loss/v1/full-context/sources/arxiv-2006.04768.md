---
id: arxiv:2006.04768
type: paper
title: "Linformer: Self-Attention with Linear Complexity"
authors: ["Wang, S.", "Li, B. Z.", "Khabsa, M.", "Fang, H.", "Ma, H."]
year: 2020
url: https://arxiv.org/abs/2006.04768
accessed: 2026-06-24
archive_url: ""
reliability: preprint        # arXiv 2020 (Facebook AI); widely cited, no formal peer-reviewed venue
processed_by: subquadratic-diver
claims_touched:
  - self-attention-is-approximately-low-rank
  - linformer-achieves-linear-complexity
references_relevant:
  - arxiv:1706.03762        # Attention Is All You Need
  - arxiv:2001.04451        # Reformer (efficient-attention contemporary)
data: []
---

## Summary

Linformer argues that the softmax self-attention matrix is **approximately
low-rank**, and exploits this to cut self-attention's O(n²) time and memory to
**O(n)** in sequence length. The mechanism adds two learned linear projections
that map the length-n key and value matrices down to a fixed dimension k (k ≪ n,
chosen independent of n); attention is then computed against these k "summary"
rows instead of all n keys/values.

> "the standard self-attention mechanism of the Transformer uses O(n²) time and
> space with respect to sequence length. In this paper, we demonstrate that the
> self-attention mechanism can be approximated by a low-rank matrix. We further
> exploit this finding to propose a new self-attention mechanism, which reduces
> the overall self-attention complexity from O(n²) to O(n) in both time and
> space." (Abstract)

## Key findings

- **Empirical low-rank structure.** A spectral analysis of trained attention
  matrices shows "a clear long-tail spectrum distribution across each layer,
  head and task" (§3, Fig 1) — "most of the information of matrix P can be
  recovered from the first few largest singular values."
- **Theoretical support.** Theorem 1 establishes that the attention matrix can
  be approximated by a low-rank matrix (an approximant of rank ≈ Θ(log n)
  exists). Theorem 2 shows that projecting K, V to k rows yields an ε-accurate
  approximation with high probability, where k does not grow with n in the
  dominant term.
- **Mechanism (§4).** "we project the original (n×d)-dimensional key and value
  layers into (k×d)-dimensional projected key and value layers"; then "the above
  operations only require O(nk) time and space complexity" — i.e. linear in n.
  Projection matrices E, F can optionally be shared across heads and layers to
  save parameters.
- **Reported quality.** A pretrained Linformer "has comparable downstream
  performance to the RoBERTa model" (§5.2) while being substantially more memory-
  and time-efficient at long sequence lengths.

## Method / scope

Encoder-style (BERT/RoBERTa, bidirectional) pretraining, evaluated on GLUE and
IMDB-style downstream tasks at sequence lengths up to a few thousand tokens. The
core projection is defined over the sequence dimension (length n → fixed k), so
it targets full (non-causal) self-attention.

## Caveats

- **Approximate, not exact.** Unlike FlashAttention (which is exact —
  [[claim:flash-attention-is-exact]]), Linformer changes *what* is computed. The
  low-rank approximation is the load-bearing assumption — see
  [[claim:self-attention-is-approximately-low-rank]].
- **"O(n)" treats k as constant.** Theorem 2's k has a term depending on the head
  dimension d (and a separate log n term), so n-independence holds in the
  dominant regime, not unconditionally.
- **Bounded length assumption.** Projecting the sequence axis to a fixed k
  presumes a known/bounded sequence length; it is not a drop-in for causal,
  streaming autoregressive decoding the way kernel/recurrent linear attention is.
- **Parity is the authors' claim on encoder NLP benchmarks.** "comparable"
  performance is task-dependent and not established for long-context retrieval or
  decoder-only language models.
