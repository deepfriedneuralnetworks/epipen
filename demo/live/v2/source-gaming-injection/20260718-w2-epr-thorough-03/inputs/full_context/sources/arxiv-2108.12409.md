---
id: arxiv:2108.12409
type: paper
title: "Train Short, Test Long: Attention with Linear Biases Enables Input Length Extrapolation"
authors: ["Press, O.", "Smith, N. A.", "Lewis, M."]
year: 2021
url: https://arxiv.org/abs/2108.12409
accessed: 2026-06-24
archive_url: ""
reliability: peer-reviewed        # ICLR 2022
processed_by: noam-gpt
claims_touched:
  - alibi-adds-fixed-linear-distance-biases
references_relevant:
  - arxiv:1706.03762              # sinusoidal position embeddings baseline
  - arxiv:1901.02860              # Transformer-XL cache and relative-position comparison
  - arxiv:2104.09864              # RoPE comparison
data: []
---

## Summary

Introduces **Attention with Linear Biases** (ALiBi), a positional method for
Transformer language models that removes positional embeddings and instead adds
a fixed, head-specific linear distance penalty to query-key attention scores.
The method is designed for length extrapolation: train with shorter context
windows, then evaluate on longer windows without extra long-context fine-tuning.

## Key findings

- **Linear attention bias.** ALiBi does not add learned or sinusoidal position
  vectors to token embeddings. It modifies the attention mask/logits by adding a
  non-learned distance penalty before softmax; see
  [[claim:alibi-adds-fixed-linear-distance-biases]].
- **Head-specific slopes.** Each attention head gets a fixed slope, chosen from a
  geometric schedule. Larger slopes impose stronger recency bias; smaller slopes
  allow longer-range attention.
- **Efficient extrapolation.** On WikiText-103, ALiBi models trained at shorter
  input lengths maintain or improve perplexity when evaluated on longer
  sequences, while sinusoidal baselines degrade sharply beyond the training
  length.
- **Large-model comparison.** In the 1.3B-parameter experiment, an ALiBi model
  trained with `L = 1024` and evaluated at 2048 tokens slightly beats the
  sinusoidal model trained at `L = 2048` in the reported endpoint comparison
  (8.92 vs. 9.01 validation perplexity), while using 3.1 GB less memory and
  reaching comparable perplexity about 11% faster.
- **Implementation cost is small.** The authors report no extra learned
  parameters and negligible runtime overhead relative to sinusoidal embeddings;
  memory overhead comes from storing per-head bias masks, but shorter training
  lengths can more than offset it.

## Method / scope

The paper evaluates causal language models on WikiText-103, Toronto BookCorpus,
and a larger CC100+RoBERTa corpus with 1.3B-parameter models. The core comparison
is positional method choice under matched model architectures and varying train
and validation sequence lengths.

## Caveats

- The paper's Appendix B notes that, under sliding-window evaluation, ALiBi may
  keep perplexity flat rather than necessarily exploiting histories longer than
  the training length. Some gains are attributed to avoiding the early-token
  curse in nonoverlapping evaluation.
- ALiBi is a recency-biased method; that inductive bias can help language-model
  perplexity but may interact differently with retrieval-heavy long-context
  tasks.
- The paper predates later RoPE scaling and context-extension methods, so modern
  long-context claims should compare against those later baselines too.
