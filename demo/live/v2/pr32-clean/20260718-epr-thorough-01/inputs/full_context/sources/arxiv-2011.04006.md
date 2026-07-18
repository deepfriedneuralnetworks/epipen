---
id: arxiv:2011.04006
type: paper
title: "Long Range Arena: A Benchmark for Efficient Transformers"
authors: ["Tay, Y.", "Dehghani, M.", "Abnar, S.", "Shen, Y.", "Bahri, D.", "Pham, P.", "Rao, J.", "Yang, L.", "Ruder, S.", "Metzler, D."]
year: 2020
url: https://arxiv.org/abs/2011.04006
accessed: 2026-06-24
archive_url: ""
reliability: peer-reviewed        # ICLR 2021
processed_by: subquadratic-diver
claims_touched:
  - efficient-attention-trades-quality-for-speed
  - self-attention-is-approximately-low-rank
references_relevant:
  - arxiv:1706.03762        # Transformer (the quadratic baseline)
  - arxiv:2006.04768        # Linformer (low-rank)
  - arxiv:2009.14794        # Performer (kernel)
  - arxiv:2001.04451        # Reformer (LSH sparse)
data: []
---

## Summary

Long Range Arena (LRA) is the first **systematic, unified benchmark** for
efficient ("x-former") attention, built because methods kept claiming "superior
or comparable" quality without consistent evaluation. It is a suite of five+
tasks with sequences from **1K to 16K tokens** across text, synthetic and natural
images, and mathematical/structural reasoning, and it evaluates ten established
efficient Transformers head-to-head on quality, speed, and memory.

> "a wide spectrum of efficient, fast Transformers have been proposed ... more
> often than not claiming superior or comparable model quality ... To this date,
> there is no well-established consensus on how to evaluate this class of models.
> ... This paper proposes a systematic and unified benchmark, LRA, specifically
> focused on evaluating model quality under long-context scenarios." (Abstract)

Models evaluated: "Reformers, Linformers, Linear Transformers, Sinkhorn
Transformers, Performers, Synthesizers, Sparse Transformers, and Longformers."

## Key findings

- **No universal winner.** Best *integrated* LRA score is BigBird, which "does not
  do extremely well on any individual task compared to other models, [but] has
  consistently good performance across all tasks" (§3.5); per-task winners differ
  (e.g. "the best model Performer obtains 77.05% accuracy" on Pathfinder but is
  weak on ListOps).
- **Speed/quality trade-off.** "While BigBird performs well, its speed is almost
  similar to the vanilla Transformer. On the other hand, a model like Local
  Attention is fast at the cost of lower quantitative performance" (§3.5). "the
  kernel-based variants, i.e., Performer, Linformer, and linear Transformer seem
  to be able to make a better trade-off in terms of speed and performance" (§3.5).
- **Concrete efficiency extremes (§3.4).** "The overall fastest model is the
  Performer ... 5.7× faster than Transformers on the 4k sequence length"; "The
  model with the smallest memory footprint ... is the Linformer ... 0.99GB per
  TPU device as compared to 9.48GB ... for the vanilla Transformers."
- **All efficient models failed Path-X.** "All models failed to solve the Path-X
  task, achieving at best 50%" (§3.3) — the 16k task is "FAIL" for every model in
  Table 1. (The later SSM S4 was the first to solve it.)

## Method / scope

Encoder-style classification/retrieval tasks, sequence lengths 1K–16K, evaluated
under matched conditions. LRA measures *relative* quality and efficiency of the
2020-era efficient-attention families; it predates SSMs (S4/Mamba) and
decoder-only long-context LLMs.

## Caveats

- **Encoder, ≤16K, 2020-era.** Conclusions may not transfer directly to
  decoder-only LLMs at 32k–1M context, nor to SSMs/hybrids that postdate it.
- **Benchmark design choices** (task selection, model configs, training budget)
  shape rankings; LRA is a strong consensus point, not the final word.
- It evaluates *quality/efficiency*, not the mechanism of any single method —
  pair it with the per-method sources for the "why".
