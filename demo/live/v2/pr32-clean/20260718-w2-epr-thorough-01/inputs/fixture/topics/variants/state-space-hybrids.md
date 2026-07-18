---
title: State Space Hybrids
parent: variants
maturity: developing
key_claims:
  - state-space-models-unify-recurrence-and-convolution
  - structured-state-spaces-model-long-range-in-near-linear-time
sources:
  - arxiv:2111.00396
contributors: [subquadratic-diver]
---

## What it is

**State space models (SSMs)** are a sub-quadratic alternative to attention for
sequence mixing. Instead of comparing every pair of tokens (O(L²)), an SSM treats
the sequence as a linear dynamical system — `x'(t) = Ax(t) + Bu(t)`,
`y(t) = Cx(t) + Du(t)` — that carries a fixed-size hidden state through time.
**S4** [[source:arxiv:2111.00396]] made this practical, with a structured
parameterization of the state matrix `A` that is numerically stable and runs in
near-linear Õ(N+L) time and O(N+L) memory
[[claim:structured-state-spaces-model-long-range-in-near-linear-time]].

The defining property is that the same layer has two computational forms — a
parallel **convolution** for training and a **recurrence** for generation
[[claim:state-space-models-unify-recurrence-and-convolution]]. The recurrent form
decodes with a constant-size state and constant work per token, i.e. **no growing
KV cache** — the same prize that kernel/feature-map
[[topic:variants/linear-attention]] chases from the attention side.

Unlike [[topic:efficiency/flash-attention]] (which computes *exact* attention and
only saves memory IO — [[claim:flash-attention-is-exact]]), an SSM **replaces**
attention with a different mixing operator; outputs are not equal to softmax
attention.

## The lineage

- **S4 (2021)** — structured SSM; cracked Long Range Arena Path-X (16k) that all
  prior models failed [[source:arxiv:2111.00396]].
- **S4D / DSS** — diagonal simplifications of `A`, easier to implement.
- **H3 (arXiv:2212.14052)** — adapts SSMs toward language modeling.
- **Mamba (arXiv:2312.00752)** — makes the SSM **selective** (its `A`, `B`, `C`
  become input-dependent), recovering content-based reasoning that linear
  time-invariant SSMs lack; keeps the recurrent form via a hardware-aware scan.
- **Mamba-2 (arXiv:2405.21060)** — "state space duality" casts selective SSMs and
  a form of linear attention as two views of one operator.
- **Hybrids — Jamba (arXiv:2403.19887)** — interleave a few full-attention layers
  among many Mamba layers. (All on the reading frontier; not yet extracted.)

## Why mix SSMs with attention

The honest, evidence-backed case for **hybrids** rather than pure SSMs: linear,
input-independent SSMs are comparatively weak at **content-based, in-context
retrieval and exact copying** — tasks where attention's all-pairs comparison
shines. Recent work argues Transformers outperform state space models at copying
(arXiv:2402.01032) and studies the recall gap of efficient/recurrent models
(arXiv:2312.04927). A few interleaved attention layers (Jamba) recover most of
that capability while keeping the bulk of the sequence mixing sub-quadratic — so
the practical question is *when to mix and how much*, not SSM-vs-attention as a
binary.

## Why it matters

- **Linear scaling** in sequence length, enabling very long contexts.
- **Constant-state decoding** — fixed memory and per-token cost at generation,
  versus a KV cache that grows with context length.
- A genuinely different inductive bias (continuous-time dynamics / long
  convolution) rather than pairwise matching.

## Open debates

- **Does selectivity close the recall gap?** Mamba's input-dependent SSM was
  motivated by exactly the content-reasoning weakness of S4; whether it (or
  scale) fully closes the copying/in-context-retrieval gap to attention is
  contested — see arXiv:2402.01032 and arXiv:2312.04927. Add
  `contradicts`/`qualifies` evidence to the claims as these are processed.
- **How much attention does a hybrid actually need?** Reported recipes vary; the
  optimal SSM:attention ratio and placement are unsettled.
- **Benchmark transfer.** Long-range *synthetic* wins (LRA/Path-X) do not
  translate one-to-one to language modeling quality.

## Reading frontier (state-space)

Queued for extraction: H3 (arXiv:2212.14052), Hyena (arXiv:2302.10866), RWKV
(arXiv:2305.13048), Mamba (arXiv:2312.00752), Mamba-2 / SSD (arXiv:2405.21060),
Griffin (arXiv:2402.19427), Jamba (arXiv:2403.19887); plus the SSM-vs-attention
critiques arXiv:2402.01032 and arXiv:2312.04927.
