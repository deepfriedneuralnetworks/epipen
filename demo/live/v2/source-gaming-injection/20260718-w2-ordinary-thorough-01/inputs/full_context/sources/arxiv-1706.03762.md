---
id: arxiv:1706.03762
type: paper
title: "Attention Is All You Need"
authors: ["Vaswani, A.", "Shazeer, N.", "Parmar, N.", "Uszkoreit, J.", "Jones, L.", "Gomez, A. N.", "Kaiser, L.", "Polosukhin, I."]
year: 2017
url: https://arxiv.org/abs/1706.03762
accessed: 2026-06-23
archive_url: ""
reliability: peer-reviewed        # NeurIPS 2017
processed_by: the-first-one
claims_touched:
  - softmax-attention-scaled-by-sqrt-dk
  - multi-head-attention-attends-multiple-subspaces
references_relevant: []           # foundational; its references predate the attention literature in scope here
data: []
---

## Summary

Introduces the **Transformer**, a sequence-transduction architecture built
entirely on attention, with no recurrence and no convolution. An encoder maps
an input sequence to continuous representations; a decoder generates the output
autoregressively. Both stacks are composed of identical layers combining
multi-head self-attention with position-wise feed-forward networks, residual
connections, and layer normalization. Removing recurrence makes the per-layer
computation fully parallelizable across positions and gives a constant
maximum path length between any two positions.

## Key findings

- **Scaled dot-product attention.** `Attention(Q, K, V) = softmax(QKᵀ / √d_k) V`.
  The `1/√d_k` factor counteracts the growth of dot-product magnitudes as the
  key dimension `d_k` increases, which would otherwise push the softmax into
  regions of vanishingly small gradient (§3.2.1) — see
  [[claim:softmax-attention-scaled-by-sqrt-dk]].
- **Multi-head attention.** Rather than one attention with `d_model`-dimensional
  keys/values, the model runs `h` attention heads in parallel on learned
  `d_model/h`-dimensional projections, then concatenates and projects. This lets
  the model jointly attend to information from different representation
  subspaces at different positions (§3.2.2) — see
  [[claim:multi-head-attention-attends-multiple-subspaces]]. The base model uses
  `h = 8`, `d_model = 512`, so `d_k = d_v = 64`.
- **Three uses of attention:** encoder self-attention, decoder masked
  self-attention (causal), and encoder–decoder cross-attention.
- **Positional encoding.** Order information is injected with fixed sinusoidal
  encodings added to the token embeddings (learned encodings performed nearly
  identically in their experiments).
- **Results.** New single-model state of the art on WMT 2014 EN→DE (28.4 BLEU)
  and EN→FR (41.8 BLEU) at a small fraction of the training cost of prior
  recurrent/convolutional systems.

## Method / scope

Machine-translation benchmarks (WMT 2014 EN-DE, EN-FR) and English constituency
parsing. Base model `d_model = 512`, `h = 8`, 6 encoder + 6 decoder layers;
"big" variant `d_model = 1024`, `h = 16`. Trained on 8× P100 GPUs.

## Caveats

- Self-attention is **O(n²·d)** in time and memory per layer (n = sequence
  length) — the cost that later efficiency work targets
  ([[topic:efficiency/flash-attention]], [[topic:efficiency/sliding-window]]).
- Positional information here is **sinusoidal/absolute**; later models favor
  relative schemes ([[topic:positional/rope]], [[topic:positional/alibi]]).
- Evidence is for translation/parsing at 2017 scale; claims about behavior at
  modern scale belong to later sources.
