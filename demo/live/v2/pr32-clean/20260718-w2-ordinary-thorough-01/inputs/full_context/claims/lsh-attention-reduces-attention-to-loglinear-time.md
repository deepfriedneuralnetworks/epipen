---
id: lsh-attention-reduces-attention-to-loglinear-time
statement: "Reformer's LSH attention reduces self-attention complexity from O(L²) to O(L log L) by hashing queries/keys into buckets and attending only within each bucket — an approximate, content-adaptive form of sparse attention."
topic: efficiency/sparse-attention
status: established
tags: [sparse-attention, reformer, lsh, locality-sensitive-hashing, sub-quadratic, approximation]
evidence:
  - source: arxiv:2001.04451
    stance: supports
    quote: "we replace dot-product attention by one that uses locality-sensitive hashing, changing its complexity from O(L^2) to O(L log L)"
    note: "Abstract. Mechanism (§2): hash with h(x)=argmax([xR;-xR]), sort by bucket, attend within bucket; requires shared Q=K. The sparsity pattern is data-dependent (similar items bucket together), not a fixed mask."
resolution:
  state: resolved
  summary: >
    Algorithmically uncontested: bucketing into O(L/bucket) groups and attending
    within buckets gives O(L log L) (the log from the sort), versus dense O(L²).
    Unlike fixed-pattern sparse attention (Longformer/BigBird), the pattern is
    content-adaptive. It is an approximation, so the real questions are about the
    quality/efficiency trade, not the asymptotics.
  open_questions:
    - "Quality and effective speedup depend on the number of hashing rounds (n_rounds) — collisions can separate similar items; how many rounds are needed in practice?"
    - "The shared-QK constraint and bucketing overhead change behavior vs standard attention; where does this hurt?"
    - "Gains are long-sequence-specific (Reformer skips LSH on short inputs); at what length does it pay off?"
  would_resolve: >
    Head-to-head long-context quality vs dense attention at matched compute, and
    against fixed-pattern sparse methods, e.g. on Long Range Arena (arxiv:2011.04006).
related:
  - self-attention-is-approximately-low-rank
---

## Discussion

Reformer sits in the **sparse / approximate** family: it changes *what* is
computed (each query sees only its bucket), unlike exact IO methods such as
FlashAttention [[claim:flash-attention-is-exact]] that change only *how* dense
attention is computed. Among sparse methods it is **content-adaptive** — buckets
are formed by hashing the actual query/key vectors — in contrast to the
*fixed-pattern* sparsity of windowed/global schemes (Longformer, BigBird).

It is a different route to sub-quadratic cost than low-rank projection
([[claim:self-attention-is-approximately-low-rank]]) or kernel/feature-map
linear attention ([[topic:variants/linear-attention]]): sparsity keeps exact
softmax *within* a restricted neighborhood rather than approximating the whole
matrix globally. The honest caveat is the hashing approximation — collisions are
controlled only by spending more hash rounds, trading away part of the speedup.
