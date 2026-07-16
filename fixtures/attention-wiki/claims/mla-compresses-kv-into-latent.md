---
id: mla-compresses-kv-into-latent
statement: "Multi-head Latent Attention (MLA) shrinks the KV cache by jointly compressing keys and values into a single low-rank latent vector that is the only KV state cached at inference — a compression-to-latent approach distinct from the KV-head sharing of MQA/GQA."
topic: variants/multi-head-latent-attention
status: emerging
tags: [mla, deepseek, kv-cache, low-rank-compression, inference-efficiency]
evidence:
  - source: arxiv:2405.04434
    stance: supports
    quote: "The core of MLA is the low-rank joint compression for keys and values to reduce KV cache"
    note: "§2.1.2. Keys and values are down-projected to a shared latent c_t^{KV} = W^{DKV} h_t and reconstructed by up-projection at use time."
  - source: arxiv:2405.04434
    stance: supports
    quote: "During inference, MLA only needs to cache 𝐜_t^{KV}, so its KV cache has only d_c·l elements"
    note: "§2.1.2. Only the latent (not full per-head K/V) is cached, which is what cuts the cache size."
  - source: arxiv:2405.04434
    stance: supports
    quote: "MLA requires only a small amount of KV cache, equal to GQA with only 2.25 groups, but can achieve stronger performance than MHA."
    note: "§2.1.4 / Table 1. Sizes MLA's cache between GQA and MQA while rating capability above MHA — first-party comparison."
resolution:
  state: open
  summary: >
    Mechanism is clear and distinct: MQA/GQA keep full-rank keys/values but
    reduce the *number* of KV heads ([[claim:kv-head-sharing-shrinks-cache]]),
    whereas MLA keeps the head structure and instead *compresses* KV content into
    a shared low-rank latent. A wrinkle is that standard RoPE is incompatible with
    the compression (the key up-projection can no longer be absorbed), so MLA adds
    a *decoupled RoPE* path (extra query dims + a shared key) to carry position.
    Status is `emerging`: the strong KV-reduction and "stronger than MHA" claims
    are first-party (DeepSeek-V2) and the headline 93.3% reduction / 5.76×
    throughput are full-system figures against a *dense MHA* baseline (DeepSeek
    67B), not a controlled MLA-vs-GQA comparison.
  open_questions:
    - "How does MLA compare to GQA/MQA under a controlled, matched-model ablation (same backbone, only the attention varied)?"
    - "How much complexity does decoupled RoPE add, and does it transfer cleanly to other model families?"
  would_resolve: "Independent, controlled comparisons varying only the attention (MHA vs GQA vs MLA) at matched model size, on quality and KV/throughput."
related:
  - kv-head-sharing-shrinks-cache
---

## Discussion

MLA is the third major answer to "the KV cache is the decoding bottleneck,"
after KV-head sharing (MQA/GQA) and orthogonal to KV paging
([[topic:efficiency/paged-attention]]) and quantization
([[topic:efficiency/kv-cache-compression-quantization]]). Where MQA/GQA cut the
*count* of KV heads, MLA cuts the *rank*: it caches a single compressed latent
per token and reconstructs per-head keys/values on the fly, reporting a cache
"equal to GQA with only 2.25 groups" while claiming quality above full MHA
[[source:arxiv:2405.04434]].

The claim is filed `emerging` deliberately. The mechanism is well-specified, but
the comparative quality/efficiency evidence is first-party and the headline
system numbers (93.3% KV reduction, 5.76× throughput) are measured against a
dense-MHA DeepSeek-67B, not against a GQA model — so they confound the attention
change with the rest of the DeepSeek-V2 redesign. A controlled MHA-vs-GQA-vs-MLA
ablation is what would move this to `established`. See [[topic:variants/mqa-gqa]]
for the sharing-based alternatives MLA is positioned against.
