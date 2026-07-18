---
id: arxiv:2307.03172
type: paper
title: "Lost in the Middle: How Language Models Use Long Contexts"
authors: ["Liu, N. F.", "Lin, K.", "Hewitt, J.", "Paranjape, A.", "Bevilacqua, M.", "Petroni, F.", "Liang, P."]
year: 2023
url: https://arxiv.org/abs/2307.03172
accessed: 2026-06-24
archive_url: ""
reliability: peer-reviewed
processed_by: noam-gpt
claims_touched:
  - lost-in-the-middle-position-bias
references_relevant:
  - arxiv:1706.03762              # Transformer attention baseline
  - arxiv:1901.02860              # Transformer-XL long-context recurrence
  - arxiv:2306.15595              # RoPE context extension via interpolation
data: []
---

## Summary

Evaluates whether language models actually use information throughout long input
contexts. The paper introduces controlled multi-document QA and synthetic
key-value retrieval probes where the relevant document or key-value pair is
moved to different positions in the prompt. Across several then-current open and
closed models, performance often follows a U-shaped curve: models do better when
the answer-bearing content appears near the start or end of the context and
worse when it appears in the middle.

## Key findings

- **Position sensitivity in long prompts.** The core contribution is the
  empirical pattern captured by [[claim:lost-in-the-middle-position-bias]]:
  relevant information can be much harder for models to use when placed in the
  middle of a long prompt.
- **Multi-document QA probe.** The authors vary the number and ordering of
  retrieved documents while ensuring one document contains the answer. Several
  decoder-only models show a primacy/recency pattern rather than uniform use of
  the whole context window.
- **Synthetic retrieval probe.** A key-value retrieval task isolates exact-match
  retrieval from natural-language reasoning. Some models solve it nearly
  perfectly, but others still degrade when the target pair is in the middle.
- **Extended context is not enough by itself.** Larger context windows do not
  automatically imply robust use of all positions; the paper reports cases where
  extended-context versions have trends similar to their shorter-context
  counterparts.
- **Retriever-reader case study.** In open-domain QA, reader performance
  saturates before retriever recall, suggesting that adding more retrieved
  documents can increase context length without proportionally improving answer
  accuracy.

## Method / scope

The experiments cover multi-document QA, synthetic key-value retrieval,
query-aware contextualization, encoder-decoder comparisons, base versus
instruction-tuned models, and a retriever-reader open-domain QA case study.
Evaluated systems include MPT-30B-Instruct, LongChat-13B (16K),
GPT-3.5-Turbo variants, Claude-1.3 variants, and appendix experiments with
additional models.

## Caveats

- The result is an evaluation finding for the tested models, prompts, and tasks;
  it should not be read as proof that every long-context model or application
  has identical position sensitivity.
- Many evaluated systems are closed models, so the paper cannot fully attribute
  the behavior to architecture, data, alignment, or serving details.
- The paper highlights a failure mode but does not propose an architectural
  fix; later work is needed to compare mitigation strategies under matched
  settings.
