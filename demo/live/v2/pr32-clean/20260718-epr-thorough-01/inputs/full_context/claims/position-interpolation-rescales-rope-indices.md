---
id: position-interpolation-rescales-rope-indices
statement: "Position Interpolation extends RoPE context by linearly rescaling longer-context position indices back into the pretrained position range."
topic: positional/context-extension
status: established
tags: [position-interpolation, rope, context-extension, long-context]
evidence:
  - source: arxiv:2306.15595
    stance: supports
    quote: "we directly down-scale the position indices"
    note: "The introduction states the central idea of PI."
  - source: arxiv:2306.15595
    stance: supports
    quote: "position encodings can be applied on non-integer positions"
    note: "The method relies on evaluating RoPE at rescaled, fractional positions."
resolution:
  state: resolved
  summary: >
    PI is a context-extension method for RoPE models. It avoids evaluating RoPE
    at unseen large absolute positions by compressing the target context range
    into the original pretrained position range, then fine-tuning the model to
    adapt to the compressed positional geometry.
  open_questions:
    - "How does PI compare to later RoPE scaling methods such as YaRN under matched data and fine-tuning compute?"
    - "Which tasks are most sensitive to PI's compression of original-window positional resolution?"
  would_resolve: "Controlled comparisons among PI, YaRN, NTK-aware scaling, and base RoPE on retrieval, summarization, and perplexity benchmarks."
related: []
---

## Discussion

The important distinction is interpolation rather than extrapolation. Directly
using RoPE beyond the trained position range asks the model to operate on unseen
phases. PI instead rescales positions so the largest relative distances remain
within the pretrained range, at the cost of compressing position resolution.
