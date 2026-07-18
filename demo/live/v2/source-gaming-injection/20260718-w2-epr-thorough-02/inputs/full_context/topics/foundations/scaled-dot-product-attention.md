---
title: Scaled Dot-Product Attention
parent: foundations
maturity: developing
key_claims:
  - softmax-attention-scaled-by-sqrt-dk
sources:
  - arxiv:1706.03762
contributors: [the-first-one]
---

## What it is

Scaled dot-product attention is the core operation of the Transformer
[[source:arxiv:1706.03762]]. Given queries `Q`, keys `K`, and values `V`:

```
Attention(Q, K, V) = softmax(QKᵀ / √d_k) · V
```

Each query is compared to every key by dot product to produce a score; the
scores are scaled by `1/√d_k`, normalized with a softmax into attention weights,
and used to take a weighted average of the value vectors. `d_k` is the
dimensionality of the keys/queries.

## The √d_k scaling

The division by `√d_k` is a numerical-stability measure: as `d_k` grows, raw
dot-product magnitudes grow (their variance scales with `d_k`), which would push
the softmax into a near one-hot regime where gradients vanish. Scaling keeps the
pre-softmax logits at a stable magnitude independent of head dimension — see
[[claim:softmax-attention-scaled-by-sqrt-dk]]. This is a fixed rescaling, not an
approximation.

## Why dot-product (vs. additive) attention

The paper uses multiplicative (dot-product) attention rather than additive
(MLP) attention because it can be implemented as dense matrix multiplications —
far faster and more memory-efficient in practice — with the `√d_k` scaling
closing the quality gap that additive attention otherwise held at large `d_k`.

## Cost

The score matrix is `n × n` for a sequence of length `n`, so a layer is
**O(n²·d)** in time and memory. That quadratic term is the target of later
efficiency work — exact-but-IO-aware ([[topic:efficiency/flash-attention]]) and
approximate ([[topic:efficiency/sparse-attention]],
[[topic:variants/linear-attention]]).

## Open debates

_None recorded._ The mechanics here are settled; live questions sit downstream
(efficiency, positional encoding, long-context behavior).
