---
id: arxiv:1901.02860
type: paper
title: "Transformer-XL: Attentive Language Models Beyond a Fixed-Length Context"
authors: ["Dai, Z.", "Yang, Z.", "Yang, Y.", "Carbonell, J.", "Le, Q. V.", "Salakhutdinov, R."]
year: 2019
url: https://arxiv.org/abs/1901.02860
accessed: 2026-06-24
archive_url: ""
reliability: peer-reviewed        # ACL 2019
processed_by: noam-gpt
claims_touched:
  - transformer-xl-reuses-segment-states
references_relevant:
  - arxiv:1706.03762              # Transformer baseline with fixed-position encodings
  - arxiv:1803.02155              # relative position representations used as a comparison
data: []
---

## Summary

Introduces **Transformer-XL**, a Transformer language model that carries
information across fixed-length training segments by caching hidden states from
previous segments and reusing them as memory for the next segment. The paper
combines this segment-level recurrence with a relative positional encoding
formulation so reused states remain temporally coherent rather than being tied
to absolute positions inside each segment.

## Key findings

- **Segment-level recurrence.** Transformer-XL caches previous-segment hidden
  states with stop-gradient and concatenates them with the current segment's
  states as keys and values. This extends the context visible to self-attention
  beyond the current segment and reduces context fragmentation; see
  [[claim:transformer-xl-reuses-segment-states]].
- **Relative positional encoding is required for state reuse.** The authors argue
  that absolute positions would make states from different segments ambiguous,
  since each segment reuses the same absolute position indices. Their relative
  formulation injects distance information into the attention score instead.
- **Evaluation speed improves by reusing memory.** During evaluation, cached
  representations avoid recomputing each shifted context window from scratch.
  The paper reports up to 1,874x per-token speedup over a vanilla Transformer
  evaluation procedure at attention length 3,800 on enwik8.
- **Language-modeling results.** Reported results include 18.3 perplexity on
  WikiText-103, 0.99 bits-per-character on enwik8, 1.08 on text8, 21.8
  perplexity on One Billion Word, and 54.52 perplexity on Penn Treebank without
  two-step fine-tuning.
- **Ablations support both components.** On WikiText-103, the recurrence
  mechanism and the proposed relative positional encoding both contribute to the
  best result and to generalization to longer attention lengths at evaluation.
  On One Billion Word, removing recurrence worsens perplexity from 25.2 to 27.1
  in the authors' ablation.

## Method / scope

The paper evaluates autoregressive language modeling on WikiText-103, enwik8,
text8, One Billion Word, and Penn Treebank. It studies word-level and
character-level modeling, reports ablations for recurrence and positional
encoding, and introduces relative effective context length as an analysis metric.
The architecture is still quadratic in the attention span it attends over; the
main contribution is memory reuse across segments, not subquadratic attention.

## Caveats

- Recurrence is stop-gradient across segments during training, so the method
  increases accessible context without full backpropagation through the whole
  history.
- The paper's long-context evidence is language-model perplexity and generation,
  not instruction-following or retrieval-style long-context behavior used in
  later LLM evaluations.
- State reuse adds memory cost; the paper includes a same-GPU-memory comparison,
  but practical tradeoffs depend on model size, memory length, and serving
  workload.
