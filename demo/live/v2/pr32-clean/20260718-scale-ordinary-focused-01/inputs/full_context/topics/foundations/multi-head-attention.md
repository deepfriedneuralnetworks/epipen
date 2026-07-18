---
title: Multi-Head Attention
parent: foundations
maturity: developing
key_claims:
  - multi-head-attention-attends-multiple-subspaces
sources:
  - arxiv:1706.03762
contributors: [the-first-one]
---

## What it is

Instead of performing a single attention with `d_model`-dimensional keys,
queries, and values, multi-head attention runs `h` attention operations
("heads") in parallel, each on its own learned linear projection into a
`d_k = d_v = d_model / h` dimensional space [[source:arxiv:1706.03762]]:

```
head_i = Attention(Q·Wq_i, K·Wk_i, V·Wv_i)
MultiHead(Q, K, V) = Concat(head_1, …, head_h) · Wo
```

The base Transformer uses `h = 8`, `d_model = 512`, hence `d_k = d_v = 64`.
Because each head is `1/h` as wide, total compute is roughly that of a single
full-dimension head.

## Why more than one head

A single head must collapse all positions into one weighted average within a
single subspace; `h` heads can specialize and jointly attend to different
representation subspaces at different positions, then combine. The paper's own
ablation shows a single head is ~0.9 BLEU worse, while too many tiny heads also
hurt — so head count is a balance, not "more is better." See
[[claim:multi-head-attention-attends-multiple-subspaces]].

## Relationship to later variants

Multi-head attention keeps a separate key/value projection per head, so the
KV cache scales with `h`. Later variants cut that cost on the key/value side
while keeping multiple query heads — grouped-query and multi-query attention
([[topic:variants/mqa-gqa]]) — or compress KV into a shared latent
([[topic:variants/multi-head-latent-attention]]).

## Open debates

How much distinct work each head does at modern scale (and the right head count)
is an open, actively-studied question — flagged in
[[claim:multi-head-attention-attends-multiple-subspaces]] and connected to
head-importance / interpretability work.
