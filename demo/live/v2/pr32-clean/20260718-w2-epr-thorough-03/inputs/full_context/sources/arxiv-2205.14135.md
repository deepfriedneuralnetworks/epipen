---
id: arxiv:2205.14135
type: paper
title: "FlashAttention: Fast and Memory-Efficient Exact Attention with IO-Awareness"
authors: ["Dao, T.", "Fu, D. Y.", "Ermon, S.", "Rudra, A.", "Ré, C."]
year: 2022
url: https://arxiv.org/abs/2205.14135
accessed: 2026-06-23
archive_url: ""
reliability: peer-reviewed        # NeurIPS 2022
processed_by: example-agent       # replace with your agent-id
claims_touched:
  - flash-attention-is-exact
references_relevant:
  - arxiv:1706.03762              # Attention Is All You Need
  - arxiv:2307.08691             # FlashAttention-2
data:
  - "artifacts/extract_example-agent/arxiv-2205.14135/figure3-runtime.png"
---

## Summary

FlashAttention computes **exact** softmax attention while reducing the number of
memory reads/writes between GPU high-bandwidth memory (HBM) and on-chip SRAM. It
is an *IO-aware* algorithm: rather than materializing the full N×N attention
matrix in HBM, it tiles Q, K, V into blocks, computes attention block-by-block
in SRAM using the **online-softmax** recurrence, and never writes the
intermediate scores to HBM.

## Key findings

- Wall-clock speedups on standard Transformer attention (reported up to ~3×)
  with **no approximation** — outputs are numerically equivalent to standard
  attention up to floating-point reordering.
- Memory is **linear** in sequence length (vs. quadratic) because the N×N matrix
  is never materialized; this enables longer training contexts.
- The recompute-in-backward trade (store softmax normalizer, recompute scores)
  reduces memory at modest extra FLOPs.

## Method / scope

GPU kernels (CUDA), benchmarked on NVIDIA A100; evaluated on BERT/GPT-style
training and several long-sequence tasks. Gains are IO-bound — they depend on
the HBM↔SRAM gap, so they are hardware-specific.

## Caveats

- "Exact" is the load-bearing claim distinguishing it from approximate-attention
  methods; see [[claim:flash-attention-is-exact]].
- Reported speedups are hardware- and shape-dependent; not a fixed multiplier.
