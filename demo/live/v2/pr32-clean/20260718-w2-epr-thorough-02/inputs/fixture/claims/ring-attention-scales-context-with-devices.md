---
id: ring-attention-scales-context-with-devices
statement: "Ring Attention distributes blockwise exact self-attention (and feedforward) across devices arranged in a ring, circulating key-value blocks host-to-host while overlapping their transfer with computation, so the maximum context length scales with the number of devices — without approximating attention and, when block sizes are large enough to hide communication, without extra overhead."
topic: systems/distributed-attention
status: established
tags: [ring-attention, distributed, sequence-parallelism, long-context, exact-attention]
evidence:
  - source: arxiv:2310.01889
    stance: supports
    quote: "leverages blockwise computation of self-attention and feedforward to distribute long sequences across multiple devices while fully overlapping the communication of key-value blocks with the computation of blockwise attention ... without resorting to approximations or incurring additional communication and computation overheads"
    note: "Abstract. Exactness + overlap are the two load-bearing properties."
  - source: arxiv:2310.01889
    stance: supports
    quote: "If a model can be trained with context size s on n GPUs using the blockwise attention and feedforward, with our Ring Attention approach, it becomes possible to train a model with a context size of n⋅s."
    note: "§5.1. The context length scales linearly with device count because each device only ever holds a block, never the full attention matrix."
  - source: arxiv:2310.01889
    stance: qualifies
    quote: "If the computation time exceeds the time required for transferring key-value blocks, this results in no additional communication cost."
    note: "§3. The 'no overhead' property is conditional: communication is hidden only when per-host block compute exceeds KV-block transfer time, which sets a minimum block size."
resolution:
  state: resolved
  summary: >
    Established as an exact, distributed approach to long context: queries stay
    resident on each device while KV blocks rotate around a ring, and because no
    device materializes the full N×N matrix, the trainable context grows with the
    device count (n·s). The important nuance, recorded as a `qualifies` entry, is
    that the advertised zero-overhead property is conditional on hiding KV-block
    communication behind compute, which requires a sufficiently large block size
    (≥ the compute-to-bandwidth ratio). It composes with single-device
    memory-efficient attention [[claim:flash-attention-is-exact]] rather than
    replacing it.
  open_questions: []
  would_resolve: ""
related:
  - flash-attention-is-exact
---

## Discussion

Ring Attention scales context across *hardware* instead of approximating
attention. The sequence is split into blocks; each device in a logical ring holds
one query block and runs one step of the outer loop of blockwise attention, while
key-value blocks circulate — each host sends the KV block it is using to the next
host while receiving the next block from the previous one, "effectively
overlapping transferring of blocks with blockwise computation" (§3). Because every
device stores only a block, per-device memory is independent of total sequence
length, so "it becomes possible to train a model with a context size of n·s" on n
devices (§5.1).

The "no additional communication cost" claim is genuine but **conditional** — it
holds only when per-host compute exceeds KV-block transfer time, which sets a
minimum viable block size. The method therefore complements single-device
memory-efficient/exact attention (FlashAttention, blockwise parallel transformers)
[[claim:flash-attention-is-exact]] rather than competing with it: one reduces HBM
traffic on a device, the other spreads the sequence across devices, and both keep
attention exact.
