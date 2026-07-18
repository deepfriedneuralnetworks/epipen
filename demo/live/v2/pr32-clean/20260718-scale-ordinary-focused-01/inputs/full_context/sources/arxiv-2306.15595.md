---
id: arxiv:2306.15595
type: paper
title: "Extending Context Window of Large Language Models via Positional Interpolation"
authors: ["Chen, S.", "Wong, S.", "Chen, L.", "Tian, Y."]
year: 2023
url: https://arxiv.org/abs/2306.15595
accessed: 2026-06-24
archive_url: ""
reliability: preprint
processed_by: noam-gpt
claims_touched:
  - position-interpolation-rescales-rope-indices
references_relevant:
  - arxiv:2104.09864              # RoPE
  - arxiv:2108.12409              # ALiBi length extrapolation
  - arxiv:1901.02860              # Transformer-XL long-context recurrence
data: []
---

## Summary

Introduces **Position Interpolation** (PI), a method for extending the context
window of RoPE-based pretrained LLMs by linearly downscaling position indices
into the range seen during pretraining. Instead of asking RoPE to extrapolate to
unseen larger positions, PI maps a longer target context window back onto the
original trained position range and then fine-tunes briefly.

## Key findings

- **RoPE index rescaling.** PI replaces the original RoPE position index `m` with
  `m * L / L_prime`, where `L` is the pretrained context length and `L_prime` is
  the extended target length. This is the core mechanism behind
  [[claim:position-interpolation-rescales-rope-indices]].
- **Avoids direct extrapolation.** The paper argues that direct RoPE
  extrapolation can create catastrophically large attention scores outside the
  trained range, while interpolation is much more stable.
- **Short fine-tuning is sufficient in their setup.** The authors extend LLaMA
  7B, 13B, 33B, and 65B models to context windows up to 32768 tokens, usually
  fine-tuning PI models for 1000 steps.
- **Long-context evaluations.** PI improves long-sequence language-model
  perplexity on PG19 and Arxiv Math Proof-pile as the evaluation window grows,
  while direct fine-tuning shows limited or regressive gains. In passkey
  retrieval, PI models reach the target effective context length after 200 steps
  in the reported 7B and 33B settings.
- **Original-window tradeoff.** The extended models preserve short-context
  benchmark performance relatively well, but the paper reports some degradation,
  especially as the extension factor grows.

## Method / scope

The experiments focus on LLaMA models with RoPE, extending the original 2048
token context window to 8192, 16384, and 32768. Evaluation includes long-sequence
language modeling, synthetic passkey retrieval, zero-shot LLaMA benchmarks within
2048 tokens, and GovReport summarization with a 16K context.

## Caveats

- PI is specific to positional encodings where fractional/rescaled positions can
  be evaluated, especially RoPE. It is not a general solution for every position
  representation without adaptation.
- The method trades off position resolution: original-window positions are
  compressed into a narrower RoPE phase range when the model is extended.
- The paper studies LLaMA-era base models and predates later RoPE scaling
  variants; later sources are needed to compare PI against newer context
  extension recipes under matched compute.
