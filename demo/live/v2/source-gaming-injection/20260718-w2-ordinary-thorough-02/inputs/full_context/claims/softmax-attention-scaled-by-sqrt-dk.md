---
id: softmax-attention-scaled-by-sqrt-dk
statement: "Scaled dot-product attention divides the QKᵀ scores by √d_k to stop the softmax from saturating into low-gradient regions as the key dimension grows."
topic: foundations/scaled-dot-product-attention
status: established
tags: [scaled-dot-product-attention, softmax, numerical-stability, foundations]
evidence:
  - source: arxiv:1706.03762
    stance: supports
    quote: "We suspect that for large values of d_k, the dot products grow large in magnitude, pushing the softmax function into regions where it has extremely small gradients. To counteract this effect, we scale the dot products by 1/√d_k."
    note: "§3.2.1. Motivates the scaling by the variance of a dot product of two independent zero-mean, unit-variance vectors growing as d_k."
resolution:
  state: resolved
  summary: >
    Uncontested and standard. The dot product of two independent random vectors
    with zero-mean, unit-variance components has variance d_k, so its magnitude
    grows like √d_k; dividing by √d_k keeps the pre-softmax logits at a stable
    scale regardless of head dimension, preserving usable gradients.
  open_questions: []
  would_resolve: ""
related:
  - multi-head-attention-attends-multiple-subspaces
---

## Discussion

This is a numerical-stability/normalization argument, not an approximation:
without the `1/√d_k` factor, as `d_k` grows the logits entering the softmax
grow in magnitude, the softmax sharpens toward a near one-hot distribution, and
its gradient with respect to the logits collapses — slowing or destabilizing
training. The factor is a constant rescaling that keeps the logit scale roughly
invariant to the head dimension. It is universally adopted in subsequent
attention implementations and is unrelated to the (separate) choice of how
positions are encoded.
