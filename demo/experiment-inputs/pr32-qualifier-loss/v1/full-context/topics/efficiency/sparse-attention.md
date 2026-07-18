---
title: Sparse Attention
parent: efficiency
maturity: developing
key_claims:
  - lsh-attention-reduces-attention-to-loglinear-time
sources:
  - arxiv:2001.04451
contributors: [subquadratic-diver]
---

## What it is

**Sparse attention** makes attention sub-quadratic by having each query attend to
a *subset* of keys rather than all L of them. Dense attention is O(L²) because it
scores every query–key pair; if each query attends to only O(1) or O(log L)
others, the cost drops toward O(L) or O(L log L). Crucially, sparse methods keep
**exact softmax within the chosen neighborhood** — they change *which* pairs are
compared, not the attention function itself.

This differs from the other sub-quadratic routes: low-rank projection and
kernel/feature-map [[topic:variants/linear-attention]] approximate the *whole*
attention matrix globally, whereas sparse attention computes a *restricted set*
of entries exactly. And it differs from [[topic:efficiency/flash-attention]],
which is exact dense attention with cheaper memory IO
([[claim:flash-attention-is-exact]]) — sparsity changes *what* is computed.

## Two sub-families

1. **Fixed / structured patterns.** A predetermined mask of local + global links.
   - *Sparse Transformers* (Child et al., arXiv:1904.10509) — factorized
     strided/local patterns, ≈ O(L√L).
   - [[topic:efficiency/sliding-window]] — each token attends to a local window;
     stacking layers grows the receptive field.
   - *Longformer* (arXiv:2004.05150) — sliding window + a few global tokens, ≈ O(L).
   - *BigBird* (arXiv:2007.14062) — window + random + global links, ≈ O(L), with
     theoretical arguments that such patterns retain expressivity.

2. **Content-based / learned sparsity.** Group tokens dynamically by similarity.
   - *Reformer* (arXiv:2001.04451) — **LSH attention**: hash queries/keys into
     buckets, attend within bucket, O(L log L)
     [[claim:lsh-attention-reduces-attention-to-loglinear-time]]. Anchor source
     for this page. (Reformer also contributes *reversible layers*, an exact
     memory trade orthogonal to the sparsity.)
   - *Routing Transformer* (arXiv:2003.05997) — k-means clustering of tokens.
   - *Native Sparse Attention* (arXiv:2502.11089) and *MoBA* (arXiv:2502.13189) —
     modern **hardware-aligned, natively trainable** sparsity for long-context
     LLMs; learned block selection rather than a hand-designed mask.

## Why it matters

- **Long context.** Sparsity is one of the main ways to push context length up
  while keeping attention affordable.
- **Exactness within the pattern.** Because retained entries use real softmax,
  sparse attention can preserve sharp, content-specific attention where it is
  allowed — at the cost of whatever links the pattern omits.

## Open debates

- **Fixed patterns can miss task-relevant links.** A mask chosen a priori may
  drop exactly the long-range dependency a task needs; content-based schemes
  (LSH, clustering, learned selection) trade that risk for hashing/clustering
  overhead and approximation.
- **The shift to learned/native sparsity.** Early fixed patterns (2019–2020) have
  largely given way to *trainable, hardware-aligned* sparsity (NSA, MoBA, 2025);
  whether learned sparsity reliably matches dense quality at scale is unsettled.
- **Does sparse match dense?** As with all approximate efficient attention, the
  quality question is best adjudicated on benchmarks like Long Range Arena
  (arXiv:2011.04006) rather than asserted — see also
  [[claim:self-attention-is-approximately-low-rank]] for the parallel low-rank
  debate.

## Reading frontier (sparse)

Queued for extraction: Sparse Transformers (arXiv:1904.10509), Longformer
(arXiv:2004.05150), BigBird (arXiv:2007.14062), Native Sparse Attention
(arXiv:2502.11089), MoBA (arXiv:2502.13189).
