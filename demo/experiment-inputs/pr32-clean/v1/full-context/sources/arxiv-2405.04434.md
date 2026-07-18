---
id: arxiv:2405.04434
type: paper
title: "DeepSeek-V2: A Strong, Economical, and Efficient Mixture-of-Experts Language Model"
authors: ["DeepSeek-AI"]
year: 2024
url: https://arxiv.org/abs/2405.04434
accessed: 2026-06-24
archive_url: ""
reliability: preprint           # arXiv preprint; technical report from DeepSeek-AI, no stated peer-review venue
processed_by: archiver
claims_touched:
  - mla-compresses-kv-into-latent
references_relevant:
  - arxiv:1706.03762            # Attention Is All You Need (MHA)
  - arxiv:1911.02150           # Fast Transformer Decoding (MQA)
  - arxiv:2305.13245           # GQA
data: []
---

## Summary

DeepSeek-V2 is a large Mixture-of-Experts (MoE) language model. Its attention
contribution is **Multi-head Latent Attention (MLA)**, "an attention mechanism
equipped with low-rank key-value joint compression" (§2.1). Instead of caching
full per-head keys and values (as in MHA) or sharing key/value heads across query
heads (as in MQA/GQA), MLA jointly compresses keys and values down into a single
low-rank **latent vector** that is the only KV state cached during inference; the
full keys and values are reconstructed by up-projection. This "significantly
reduces the KV cache" while the paper reports MLA "achieves superior performance
compared with MHA" (§2.1). Because naive RoPE is incompatible with this
compression, the paper adds a **decoupled RoPE** path: extra position-carrying
query dimensions and a single shared position-carrying key. The MLA work is one
component of a larger MoE system (DeepSeek-V2 also introduces DeepSeekMoE); the
MoE details are out of scope for this extraction.

## Key findings

- **MLA = low-rank joint compression of keys/values into a latent.** "The core of
  MLA is the low-rank joint compression for keys and values to reduce KV cache"
  (§2.1.2 / §2.1.1). The compression is a down-projection to a latent vector
  followed by up-projection back to per-head keys/values:
  `c_t^{KV} = W^{DKV} h_t` (down-projection to latent),
  `k_t^C = W^{UK} c_t^{KV}`, `v_t^C = W^{UV} c_t^{KV}` (up-projections). (§2.1.2)
- **Only the latent is cached at inference.** "During inference, MLA only needs to
  cache 𝐜_t^{KV}, so its KV cache has only d_c·l elements" (§2.1.2), where d_c is
  the KV compression dimension and `d_c (≪ d_h·n_h)` (§2.1.2). For DeepSeek-V2,
  "d_c is set to 4d_h and d_h^R is set to d_h/2." (§2.1.3 setting). This is the
  load-bearing distinction from MQA/GQA, which *share* KV heads rather than
  compress to a latent.
- **Queries are also low-rank compressed (training-memory motivation, not KV
  cache).** "Moreover, in order to reduce the activation memory during training, we
  also perform low-rank compression for the queries": `c_t^Q = W^{DQ} h_t`,
  `q_t^C = W^{UQ} c_t^Q` (§2.1.2). (This reduces activation memory in training, not
  the inference KV cache.)
- **Decoupled RoPE — why a separate position path is needed.** Naive RoPE breaks
  the compression because the up-projection can no longer be absorbed: "If we apply
  RoPE for the keys 𝐤_t^C, W^{UK} in Equation (10) will be coupled with a
  position-sensitive RoPE matrix." (§2.1.3) As a fix: "we propose the decoupled
  RoPE strategy that uses additional multi-head queries 𝐪_{t,i}^R ∈ ℝ^{d_h^R} and a
  shared key 𝐤_t^R ∈ ℝ^{d_h^R} to carry RoPE" (§2.1.3).
- **KV cache per token vs MHA / GQA / MQA (Table 1).** MHA = `2·n_h·d_h·l`; GQA =
  `2·n_g·d_h·l`; MQA = `2·d_h·l`; **MLA (Ours) = `(d_c + d_h^R)·l ≈ (9/2)·d_h·l`**,
  with capability rated "Strong" (MHA), "Moderate" (GQA), "Weak" (MQA),
  **"Stronger" (MLA)** (Table 1). Table 1 caption: "Comparison of the KV cache per
  token among different attention mechanisms. n_h denotes the number of attention
  heads, d_h denotes the dimension per attention head, l denotes the number of
  layers, n_g denotes the number of groups in GQA, and d_c and d_h^R denote the KV
  compression dimension and the per-head dimension of the decoupled queries and key
  in MLA, respectively."
- **Quality claim — matches/beats MHA at far smaller KV cache.** "MLA requires only
  a small amount of KV cache, equal to GQA with only 2.25 groups, but can achieve
  stronger performance than MHA." (§2.1.4); "MLA achieves superior performance
  compared with MHA, and meanwhile significantly reduces the KV cache during
  inference." (§2.1)
- **System-level numbers (abstract / intro).** "DeepSeek-V2 achieves significantly
  stronger performance, and meanwhile saves 42.5% of training costs, reduces the KV
  cache by 93.3%, and boosts the maximum generation throughput to 5.76 times." The
  93.3% KV-cache reduction and the 5.76× throughput are stated relative to
  DeepSeek 67B (a dense MHA baseline), not to GQA. "Conventional Transformer models
  usually adopts Multi-Head Attention (MHA) (Vaswani et al., 2017), but during
  generation, its heavy Key-Value (KV) cache will become the bottleneck that limit
  the inference efficiency." (§2.1)

## Method / scope

MLA replaces standard MHA in the DeepSeek-V2 Transformer blocks. At inference, the
only cached state per token is the compressed latent `c_t^{KV}` (plus the small
shared decoupled-RoPE key), rather than full per-head K and V. The up-projection
matrices `W^{UK}` / `W^{UV}` can be absorbed into the surrounding query / output
projections so the full keys/values need not be materialized — except that this
absorption is exactly what RoPE breaks, motivating the **decoupled RoPE** design:
a small set of extra query dimensions (`d_h^R` per head) and a single shared key
dimension carry the rotary position information, kept separate from the compressed
content path. For DeepSeek-V2 the dimensions are `d_c = 4·d_h` (KV compression)
and `d_h^R = d_h/2` (decoupled per-head RoPE dimension), giving the
`≈ (9/2)·d_h·l` cache figure in Table 1.

The contrast to KV-head sharing is structural: MQA/GQA keep full-rank keys/values
but reduce the *number* of KV heads (one head for MQA, n_g groups for GQA), whereas
MLA keeps the head structure conceptually but stores a single shared *low-rank
latent* per token and reconstructs heads on the fly. The paper situates MLA's cache
between GQA and MQA in size ("equal to GQA with only 2.25 groups", §2.1.4) while
claiming higher capability than MHA (Table 1, "Stronger").

## Caveats

- **One component of a large MoE system.** MLA is presented alongside DeepSeekMoE;
  the headline numbers (42.5% training-cost saving, 93.3% KV-cache reduction, 5.76×
  throughput) are properties of the full DeepSeek-V2 system versus DeepSeek 67B, not
  an isolated MLA-vs-GQA controlled study.
- **Quality comparisons are within DeepSeek's own setup.** The "stronger than MHA"
  / "superior performance compared with MHA" claims (§2.1, §2.1.4) come from the
  authors' own training/ablation pipeline; no external or independent benchmark of
  MLA-vs-MHA-vs-GQA at matched compute is provided in the cited text.
- **The 93.3% / 5.76× figures are relative to a dense MHA baseline.** They quantify
  the gain over DeepSeek 67B (MHA), so they overstate the marginal benefit of MLA
  *over GQA*, which is the more common modern baseline (and which Table 1 frames as
  MLA ≈ "GQA with only 2.25 groups").
- **Decoupled RoPE adds complexity.** RoPE incompatibility with the absorbed
  up-projection forces an extra position-carrying query/key path (§2.1.3), so MLA
  is not a drop-in single-matrix change; the per-head dimension `d_h^R` is an added
  hyperparameter.
- **Preprint / vendor technical report.** Reliability is treated as preprint: the
  arXiv text states no peer-review venue, and the work is a first-party report from
  the model's developers.
