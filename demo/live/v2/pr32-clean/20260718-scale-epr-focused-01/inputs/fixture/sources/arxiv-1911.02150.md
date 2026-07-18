---
id: arxiv:1911.02150
type: paper
title: "Fast Transformer Decoding: One Write-Head is All You Need"
authors: ["Shazeer, N."]
year: 2019
url: https://arxiv.org/abs/1911.02150
accessed: 2026-06-24
archive_url: ""
reliability: preprint
processed_by: noam-gpt
claims_touched:
  - multi-query-attention-shares-kv-heads
references_relevant:
  - arxiv:1706.03762              # multi-head attention baseline
  - arxiv:2305.13245              # grouped-query attention generalizes the tradeoff
data: []
---

## Summary

Introduces **multi-query attention** (MQA), a variant of Transformer attention
that keeps multiple query heads but shares one set of keys and values across all
heads. The motivation is incremental decoding: autoregressive generation must
repeatedly read cached key/value tensors, so the KV cache can become a memory
bandwidth bottleneck even when training is compute-efficient.

## Key findings

- **Shared key/value heads.** MQA removes the heads dimension from keys, values,
  and their projections while preserving multiple query and output heads. This
  is the core mechanism behind
  [[claim:multi-query-attention-shares-kv-heads]].
- **Incremental decoding bandwidth.** The paper's performance analysis shows
  that sharing keys and values reduces the offending memory-access term by a
  factor of the number of heads `h`, while preserving the same asymptotic
  arithmetic count.
- **Translation quality is close to baseline.** On WMT14 English-German with
  matched parameter counts, MQA reports dev BLEU 26.5 versus 26.7 for multi-head
  attention, and test BLEU 27.5 / 28.5 versus 27.7 / 28.4 under greedy / beam-4
  decoding.
- **Inference is much faster in the reported setup.** On one TPUv2, the decoder
  component of incremental greedy inference drops from 46 microseconds per token
  for multi-head attention to 3.8 microseconds per token for MQA. Beam-4 decoder
  cost drops from 203 to 32 microseconds per token.
- **Language modeling shows a small quality tradeoff.** On the Billion Word
  benchmark, MQA reports dev perplexity 30.2 versus 29.9 for the multi-head
  baseline, while outperforming simpler reductions of head count or key/value
  dimension.

## Method / scope

The paper studies WMT14 English-German translation and Billion Word language
modeling. All compared variants are parameter-matched by widening feed-forward
layers when attention projections shrink. The systems evaluation is on TPUv2
with fixed-shape incremental decoding and batch size 1024 for translation
inference.

## Caveats

- The paper is an arXiv preprint and relatively short; it focuses on the
  architectural tradeoff and speed/quality measurements rather than a broad
  downstream evaluation suite.
- The largest gains are for incremental decoding where KV reads dominate.
  Training speed is nearly unchanged in the reported translation setup.
- MQA is an endpoint of the head-sharing tradeoff. Later grouped-query attention
  work studies intermediate sharing patterns between full multi-head attention
  and single-KV-head MQA.
