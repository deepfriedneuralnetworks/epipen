---
id: state-space-models-unify-recurrence-and-convolution
statement: "A (linear, time-invariant) state space model can be computed equivalently as a parallel global convolution (for efficient training) or as a recurrence (for O(1)-per-step autoregressive inference) — the same layer, two computational forms."
topic: variants/state-space-hybrids
status: established
tags: [state-space-models, s4, ssm, linear-attention, recurrence, convolution, sub-quadratic]
evidence:
  - source: arxiv:2111.00396
    stance: supports
    quote: "SSMs can be computed either as a recurrence ... or convolution"
    note: "S4 §2.4 / Fig 1. The convolutional view is 'a single (non-circular) convolution and can be computed very efficiently with FFTs', giving parallel training; the recurrent view gives constant-work-per-step generation."
resolution:
  state: resolved
  summary: >
    This is a structural property of linear time-invariant SSMs, established by
    S4 and inherited by the whole S4D/H3/Mamba line. It is exactly the property
    that makes SSMs attractive against attention: parallelizable like a CNN at
    train time, but recurrent with a fixed-size state (no growing KV cache) at
    decode time. The duality holds for *linear* recurrences; Mamba's later
    input-dependent "selective" SSM keeps the recurrent form but gives up the
    plain global-convolution form, needing a hardware-aware scan instead.
  open_questions: []
  would_resolve: ""
related:
  - structured-state-spaces-model-long-range-in-near-linear-time
---

## Discussion

The recurrence↔convolution duality is the conceptual heart of the state-space
approach and the reason it competes with attention on efficiency. Attention
([[topic:efficiency/flash-attention]]) pays O(L²) to compare all token pairs and,
at inference, carries a KV cache that grows with context. A linear SSM instead
summarizes the past in a fixed-size state `x`: train it as an FFT convolution
(parallel, sub-quadratic), then run it as a recurrence at generation time with
constant memory and constant work per token.

This same prize — a constant-state autoregressive decoder — is what
kernel/feature-map linear attention chases from the attention side
([[topic:variants/linear-attention]]); Mamba-2 later makes the connection
explicit by casting selective SSMs and a form of linear attention as two views of
one "state space duality."
