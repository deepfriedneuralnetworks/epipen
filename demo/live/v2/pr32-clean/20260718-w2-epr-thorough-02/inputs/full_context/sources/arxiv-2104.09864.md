---
id: arxiv:2104.09864
type: paper
title: "RoFormer: Enhanced Transformer with Rotary Position Embedding"
authors: ["Su, J.", "Lu, Y.", "Pan, S.", "Murtadha, A.", "Wen, B.", "Liu, Y."]
year: 2021
url: https://arxiv.org/abs/2104.09864
accessed: 2026-06-24
archive_url: ""
reliability: preprint
processed_by: noam-gpt
claims_touched:
  - rope-encodes-relative-position-via-rotation
references_relevant:
  - arxiv:1706.03762              # Transformer absolute sinusoidal positions
  - arxiv:1803.02155              # self-attention with relative position representations
  - arxiv:1901.02860              # Transformer-XL relative positional formulation
  - arxiv:1910.10683              # T5 relative position bias
  - arxiv:2006.03654              # DeBERTa disentangled attention
  - arxiv:2006.15595              # TUPE positional encoding
  - arxiv:2006.16236              # Linear Transformers
  - arxiv:2009.14794              # Performer
data: []
---

## Summary

Introduces **Rotary Position Embedding** (RoPE), the positional-encoding method
used by RoFormer. RoPE applies a position-dependent rotation to query and key
vectors, pairing channels into two-dimensional subspaces. Although the rotation
angle is tied to each token's absolute index, the query-key inner product
contains the relative offset between positions, so relative position enters the
self-attention logit without adding a learned relative-position bias or adding a
position vector to token embeddings.

## Key findings

- **Rotated queries and keys.** In the 2D derivation, RoPE multiplies transformed
  queries and keys by complex phases determined by their positions. In the
  general even-dimensional case, it applies block-diagonal 2D rotation matrices
  to pairs of query/key channels. This is the source of
  [[claim:rope-encodes-relative-position-via-rotation]].
- **Relative-position logits.** The paper shows that the RoPE attention score can
  be written with a rotation depending on `n - m`, making the logit a function of
  content and relative distance even though each vector was rotated by its
  absolute position.
- **Multiplicative, norm-preserving encoding.** Unlike additive absolute or
  relative position embeddings reviewed in the paper, RoPE is multiplicative.
  Its rotation matrices are orthogonal, so the positional operation preserves
  vector norms before the attention dot product.
- **Frequency schedule and decay.** Following the sinusoidal Transformer
  schedule, the paper sets rotation frequencies as powers of 10000 and proves an
  upper-bound-style long-term decay property for the rotary inner product as
  relative distance grows.
- **Linear-attention compatibility.** The authors argue RoPE can be combined with
  linear attention by rotating the transformed query/key features in the
  numerator while keeping the denominator unchanged to avoid division by zero.
  They note this loses a strict probabilistic interpretation of the weights.
- **Empirical results are mixed but positive in the paper's target settings.**
  RoFormer slightly improves WMT 2014 English-German BLEU over their
  Transformer-base reproduction (27.5 vs. 27.3), converges faster than their BERT
  baseline during masked-language-model pretraining, improves three of six GLUE
  validation metrics while trailing BERT on the other three, improves Performer
  pretraining loss on Enwik8, and improves a Chinese long-document legal matching
  task when evaluated at length 1024.

## Method / scope

The paper is theoretical plus empirical. The method sections derive RoPE from a
constraint that query-key inner products depend on relative position, then
generalize from a 2D complex-number form to even-dimensional paired rotations.
The experiments cover WMT 2014 English-German translation, BERT-style
pretraining and GLUE fine-tuning, Performer pretraining on Enwik8, and Chinese
long-text matching. Reported training used V100 GPUs and mostly model sizes and
sequence lengths around BERT/RoFormer-base scale.

## Caveats

- The source is an arXiv preprint, and the extracted PDF is version 5 dated
  November 2023 even though the arXiv identifier is from 2021.
- The empirical results do **not** show uniform downstream superiority: in Table
  2, RoFormer is higher than BERT on MRPC, STS-B, and QQP, but lower on SST-2,
  QNLI, and MNLI.
- The authors themselves list limitations: they do not fully explain why RoPE
  converges faster than other positional schemes, nor why the long-term decay
  property translates into better long-text performance.
- The long-context evidence in this source is mostly at 1024-1536 tokens or
  characters, not modern 32k+ or million-token context regimes. Claims about
  extrapolation at modern LLM scale should be supported by later sources.
