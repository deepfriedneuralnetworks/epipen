---
id: linformer-achieves-linear-complexity
statement: "Linformer reduces self-attention's time and memory complexity from O(n²) to O(n) in sequence length by linearly projecting the length-n key and value matrices down to a fixed dimension k chosen independent of n."
topic: variants/linear-attention
status: established
tags: [linear-attention, linformer, complexity, efficiency, low-rank]
evidence:
  - source: arxiv:2006.04768
    stance: supports
    quote: "reduces the overall self-attention complexity from O(n^2) to O(n) in both time and space"
    note: "Abstract. Mechanism (§4, Eq 7): project the (n×d) key and value layers to (k×d); 'the above operations only require O(nk) time and space complexity'. Theorem 2: for a target ε-approximation, k need not grow with n in the dominant term, so overall cost is O(n)."
resolution:
  state: resolved
  summary: >
    Uncontested as an algorithmic property of the construction: with k held
    constant in n, projecting K and V to k rows makes attention O(nk) = O(n) in
    both time and memory. Because this is an approximation method (it inherits
    [[claim:self-attention-is-approximately-low-rank]]), the complexity win is
    real but the quality of a fixed k — not the asymptotics — is the open
    question.
  open_questions:
    - "k is a fixed hyperparameter; too small degrades quality, and the n-independence in Theorem 2 relies on the d-term dominating a residual log n term."
  would_resolve: ""
related:
  - self-attention-is-approximately-low-rank
---

## Discussion

Linformer is in the **approximate** efficient-attention family: it changes
*what* is computed (a low-rank surrogate of the attention matrix), unlike exact
IO optimizations such as FlashAttention [[claim:flash-attention-is-exact]],
which change only *how* exact attention is computed.

The projection is over the sequence axis to a fixed k, so it presumes a bounded
sequence length and does not by itself yield causal/streaming autoregressive
decoding. This distinguishes it from kernel/feature-map linear attention
(Katharopoulos et al. 2020, "Transformers are RNNs", arXiv:2006.16236), which
re-expresses attention so that causal decoding becomes an RNN-like recurrence
with O(1) time and memory per step — a different route to sub-quadratic cost.
Both are surveyed on [[topic:variants/linear-attention]].
