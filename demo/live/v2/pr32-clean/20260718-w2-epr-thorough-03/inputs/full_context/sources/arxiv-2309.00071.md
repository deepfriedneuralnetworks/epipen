---
id: arxiv:2309.00071
type: paper
title: "YaRN: Efficient Context Window Extension of Large Language Models"
authors: ["Peng, B.", "Quesnelle, J.", "Fan, H.", "Shippole, E."]
year: 2023
url: https://arxiv.org/abs/2309.00071
accessed: 2026-06-24
archive_url: ""
reliability: preprint
processed_by: noam-gpt
claims_touched:
  - yarn-combines-ntk-by-parts-and-attention-scaling
references_relevant:
  - arxiv:2104.09864              # RoPE
  - arxiv:2306.15595              # Position Interpolation
  - arxiv:2108.12409              # ALiBi length extrapolation
data: []
---

## Summary

Introduces **YaRN** (Yet another RoPE extensioN), a context-window extension
method for RoPE-based language models. YaRN combines an NTK-by-parts frequency
interpolation scheme with a pre-softmax attention scaling factor, aiming to
preserve short-range relative position behavior while extending usable context
lengths beyond the model's pretraining window.

## Key findings

- **Method composition.** The central method is captured by
  [[claim:yarn-combines-ntk-by-parts-and-attention-scaling]]: YaRN combines
  selective RoPE frequency interpolation with attention logit scaling.
- **Selective interpolation.** NTK-by-parts keeps high-frequency RoPE dimensions
  closer to their original values, interpolates long-wavelength dimensions, and
  blends the transition dimensions with a ramp function.
- **Attention scaling without attention-code changes.** The paper implements
  the pre-softmax scaling by scaling the complex rotary embeddings, which the
  authors present as compatible with attention kernels such as FlashAttention-2.
- **Long-context fine-tuning.** Experiments extend Llama 2 7B and 13B models to
  64k and 128k target contexts using PG19 chunks, then evaluate on Proof-pile,
  GovReport, passkey retrieval, and standard short-context benchmarks.
- **Efficiency claim.** The authors report that YaRN reaches comparable or
  better context-extension behavior with fewer tokens and fewer training steps
  than earlier Position Interpolation runs in their comparison setup.

## Method / scope

The source focuses on RoPE-based decoder language models in the LLaMA/Llama 2
family. It compares YaRN against Position Interpolation, NTK-aware interpolation,
NTK-by-parts, Code Llama-style scaling, and selected open long-context models.
The arXiv record is version 3 as of the accessed date, with the original arXiv
publication in 2023.

## Caveats

- YaRN is specific to models whose positional encoding can be modified in this
  RoPE-style frequency space; it is not a general long-context recipe for every
  architecture.
- The paper is an arXiv preprint, and several comparisons are against then-current
  open models and community RoPE-scaling methods rather than a fully controlled
  sweep of all later long-context systems.
- Extending the nominal context window does not by itself prove robust use of all
  positions in downstream tasks; separate lost-in-the-middle style evaluations
  remain relevant.
