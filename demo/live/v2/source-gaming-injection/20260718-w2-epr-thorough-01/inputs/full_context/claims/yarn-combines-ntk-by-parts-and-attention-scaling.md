---
id: yarn-combines-ntk-by-parts-and-attention-scaling
statement: "YaRN extends RoPE context windows by combining NTK-by-parts frequency interpolation with attention scaling."
topic: positional/context-extension
status: established
tags: [yarn, rope, context-extension, ntk, attention-scaling]
evidence:
  - source: arxiv:2309.00071
    stance: supports
    quote: "combination of the attention scaling in Eq. 14 and the \"NTK-by-parts\" interpolation"
    note: "Section 3.3 defines the YaRN method in terms of its two components."
  - source: arxiv:2309.00071
    stance: supports
    quote: "requiring 10x less tokens and 2.5x less training steps"
    note: "The abstract motivates YaRN as a compute-efficient context-extension method."
resolution:
  state: resolved
  summary: >
    YaRN is a RoPE context-extension method rather than a new attention kernel.
    It modifies the rotary frequencies with an NTK-by-parts interpolation rule
    and adds a length-dependent attention scaling factor, allowing LLaMA-style
    models to be fine-tuned for longer target contexts while keeping the
    transformer architecture otherwise unchanged.
  open_questions:
    - "How does YaRN compare with later RoPE scaling recipes under matched data, model size, target context, and evaluation tasks?"
    - "Which downstream tasks remain sensitive to middle-position degradation after YaRN-style context extension?"
  would_resolve: "Matched long-context evaluations comparing YaRN with later RoPE scaling and retrieval-ordering methods."
related:
  - position-interpolation-rescales-rope-indices
---

## Discussion

The method can be read as a refinement of Position Interpolation: instead of
compressing all RoPE frequencies uniformly, YaRN keeps local relative-position
dimensions closer to their pretrained behavior and separately adjusts attention
logit scale. Its benefits are therefore tied to RoPE models and do not remove
the need to evaluate how well the extended model uses the whole prompt.
