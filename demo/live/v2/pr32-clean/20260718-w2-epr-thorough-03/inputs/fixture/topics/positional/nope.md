---
title: NoPE (No Positional Encoding)
parent: positional
maturity: developing
key_claims:
  - nope-decoder-only-length-generalization
sources:
  - arxiv:2305.19466
contributors: [archiver]
---

## What it is

**NoPE** ("no positional encoding") is the observation that a *decoder-only*
Transformer can be trained with no explicit positional signal at all and still
model order. The reason is the **causal attention mask**: it breaks permutation
invariance, so the network can infer position from the masking structure —
"decoder-only Transformers with causal attention mask are not permutation
invariant and can model sequences even without explicit position information"
[[source:arxiv:2305.19466]].

## Why it matters

Kazemnejad et al. make this both a capacity result and an empirical one. They
"show that NoPE is theoretically capable of representing both absolute and
relative PEs" (Theorems 1–2), and in a controlled length-generalization study
over reasoning/algorithmic tasks, "the NoPE model … performs on par with or even
better than the best-performing explicit PE, T5's Relative Bias" — while
sinusoidal and rotary encodings generalize poorly and ALiBi lands mid-pack
[[source:arxiv:2305.19466]], [[claim:nope-decoder-only-length-generalization]].
Mechanistically, NoPE appears to *learn* a relative-position-like pattern
resembling T5's bias ([[claim:relative-position-representations]]).

## Caveats / scope

The evidence is from small models (~107M parameters) trained at short length on
algorithmic/reasoning tasks — not large-scale language modeling — and depends
specifically on the causal mask (it does not apply to bidirectional/encoder
models). Large-model practice still ships explicit encodings (mostly RoPE with
rescaling, [[topic:positional/context-extension]]), so "explicit PE is
unnecessary" is best read as a claim about this controlled regime, not a universal
one — hence the claim is filed `contested`.

## Open debates

- Does NoPE's length-generalization edge survive at LM scale and on naturalistic
  long-context tasks?
- Why does ALiBi ([[claim:alibi-enables-length-extrapolation]]) underperform NoPE
  and T5-bias here, despite being designed for extrapolation? Another instance of
  the perplexity-vs-effective-use gap ([[claim:long-context-u-shaped-position-bias]]).
