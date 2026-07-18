---
id: arxiv:2001.04451
type: paper
title: "Reformer: The Efficient Transformer"
authors: ["Kitaev, N.", "Kaiser, Ł.", "Levskaya, A."]
year: 2020
url: https://arxiv.org/abs/2001.04451
accessed: 2026-06-24
archive_url: ""
reliability: peer-reviewed        # ICLR 2020
processed_by: subquadratic-diver
claims_touched:
  - lsh-attention-reduces-attention-to-loglinear-time
references_relevant:
  - arxiv:1706.03762        # Attention Is All You Need (quadratic baseline)
  - arxiv:1904.10509        # Sparse Transformers (fixed-pattern sparse attention)
data: []
---

## Summary

Reformer makes Transformers tractable on long sequences with two largely
independent techniques. **LSH attention** replaces full dot-product attention
with one based on **locality-sensitive hashing**: queries/keys are hashed into
buckets, and each query attends only within its bucket, cutting attention cost
from O(L²) to O(L log L). **Reversible residual layers** let training store
activations once rather than once per layer, making activation memory
independent of depth. A chunked feed-forward further caps memory.

> "we replace dot-product attention by one that uses locality-sensitive hashing,
> changing its complexity from O(L²) to O(L log L) ... Furthermore, we use
> reversible residual layers instead of the standard residuals, which allows
> storing activations only once ... instead of N times, where N is the number of
> layers. The resulting model, the Reformer, performs on par with Transformer
> models while being much more memory-efficient and much faster on long
> sequences." (Abstract)

## Key findings

- **LSH attention (content-adaptive sparsity).** "To get b hashes, we first fix a
  random matrix R ... h(x) = argmax([xR; -xR])" (§2); queries are sorted "by
  bucket number and, within each bucket, by sequence position", so attention is
  restricted to same-bucket items — an *approximate*, data-dependent sparsity
  pattern rather than a fixed one.
- **Shared queries and keys.** LSH attention requires tying Q and K: "For models
  with LSH attention, we want queries and keys (Q and K) to be identical." (§2)
- **Reversible layers (exact memory trade).** "The reversible Transformer does not
  need to store activations in each layer and so gets rid of the n_l term" (§3),
  via `y₁=x₁+F(x₂); y₂=x₂+G(y₁)` recomputed in the backward pass — exact, not
  approximate.
- **Chunked feed-forward.** "computations in feed-forward layers are completely
  independent across positions ... can be split into c chunks" (§3).
- **Parity claim.** Reformer "performs on par with Transformer models" while being
  more memory-efficient and faster *on long sequences*.

## Method / scope

Evaluated on long-sequence tasks (enwik8, imagenet64 generation, synthetic
copy/duplication) with sequence lengths up to 64k on a single accelerator. The
two contributions are orthogonal: LSH attacks the attention term; reversible
layers + chunking attack the per-layer activation memory.

## Caveats

- **LSH is approximate.** "there is always a small probability that similar items
  nevertheless fall in different buckets. This probability can be reduced by
  doing multiple rounds of hashing" (§2) — so quality and the effective speedup
  trade off against the number of hash rounds (n_rounds).
- **Gains are long-sequence-specific.** Reformer itself skips LSH where sequences
  are short: "We did not apply LSH attention in this setting because examples are
  single sentences, and sentences tend to be relatively short." (§5)
- **Shared-QK** is a modeling constraint not present in standard attention.
- Reversible layers reduce memory at the cost of recomputation (extra FLOPs) — a
  memory/compute trade, separate from the attention approximation.
