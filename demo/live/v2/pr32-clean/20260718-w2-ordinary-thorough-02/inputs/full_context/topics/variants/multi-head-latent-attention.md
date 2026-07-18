---
title: Multi-Head Latent Attention
parent: variants
maturity: developing
key_claims:
  - mla-compresses-kv-into-latent
sources:
  - arxiv:2405.04434
contributors: [archiver]
---

## What it is

**Multi-head Latent Attention (MLA)**, introduced with DeepSeek-V2, is "an
attention mechanism equipped with low-rank key-value joint compression"
[[source:arxiv:2405.04434]]. Rather than caching full per-head keys and values,
MLA down-projects them into a single shared low-rank **latent** vector
(`c_t^{KV} = W^{DKV} h_t`) and reconstructs per-head keys and values by
up-projection at use time. At inference "MLA only needs to cache 𝐜_t^{KV}, so its
KV cache has only d_c·l elements" [[source:arxiv:2405.04434]] — the compression is
what shrinks the cache [[claim:mla-compresses-kv-into-latent]].

## How it differs from MQA/GQA

This is structurally distinct from [[topic:variants/mqa-gqa]]. MQA and GQA keep
full-rank keys and values but reduce the *number* of KV heads (query heads share
KV projections, [[claim:kv-head-sharing-shrinks-cache]]); MLA keeps the
conceptual head structure and instead *compresses* the KV content into a latent.
The paper sizes MLA's cache between GQA and MQA — "equal to GQA with only 2.25
groups" — while rating its capability above MHA: "but can achieve stronger
performance than MHA" [[source:arxiv:2405.04434]].

## Decoupled RoPE

A complication is positional encoding: standard RoPE
([[topic:positional/rope]]) is incompatible with the compression, because the key
up-projection "will be coupled with a position-sensitive RoPE matrix" and can no
longer be absorbed into the projections [[source:arxiv:2405.04434]]. MLA therefore
adopts a **decoupled RoPE** strategy, adding extra multi-head query dimensions and
"a shared key 𝐤_t^R … to carry RoPE" alongside the compressed content path
[[source:arxiv:2405.04434]].

## Why it matters

MLA is one of three main answers to the KV-cache decoding bottleneck — alongside
KV-head sharing ([[topic:variants/mqa-gqa]]) and KV
quantization/eviction ([[topic:efficiency/kv-cache-compression-quantization]]) —
and is orthogonal to paged KV memory management
([[topic:efficiency/paged-attention]]).

## Open debates

- **Controlled comparison vs GQA.** DeepSeek-V2's headline figures (the model
  "reduces the KV cache by 93.3%, and boosts the maximum generation throughput to
  5.76 times") are full-system numbers against a *dense MHA* baseline (DeepSeek
  67B), not a matched MLA-vs-GQA ablation [[source:arxiv:2405.04434]]. Whether MLA
  beats GQA at equal model size, varying only the attention, is open
  [[claim:mla-compresses-kv-into-latent]].
- **Cost of decoupled RoPE** and how cleanly it transfers to other model
  families.
