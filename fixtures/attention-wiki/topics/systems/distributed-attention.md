---
title: Distributed Attention
parent: systems
maturity: developing
key_claims:
  - ring-attention-scales-context-with-devices
sources:
  - arxiv:2310.01889
contributors: [archiver]
---

## What it is

**Distributed attention** spreads a single long sequence's attention computation
across multiple devices so that the maximum context length grows with the
hardware, rather than being capped by one device's memory. The leading method,
**Ring Attention**, arranges devices in a logical ring: each device holds one
block of the query sequence and its local key-value (KV) block, and the remaining
KV blocks **rotate** around the ring — "each host efficiently coordinates by
concurrently sending key-value blocks being used for attention computation to the
next host while receiving key-value blocks from the preceding host, effectively
overlapping transferring of blocks with blockwise computation"
[[source:arxiv:2310.01889]].

## Why it matters

Because no device ever materializes the full N×N attention matrix, per-device
memory is independent of total sequence length, so "if a model can be trained with
context size s on n GPUs using the blockwise attention and feedforward, with our
Ring Attention approach, it becomes possible to train a model with a context size
of n⋅s" [[source:arxiv:2310.01889]]. The attention is computed **exactly** — this
scales context with hardware, "without resorting to approximations"
[[claim:ring-attention-scales-context-with-devices]].

## Relationship to other methods

Ring Attention composes with single-device memory-efficient/exact attention
([[topic:efficiency/flash-attention]], [[claim:flash-attention-is-exact]]): one
reduces HBM traffic *within* a device, the other distributes the sequence
*across* devices, and both keep attention exact. It is the long-context analogue
of tensor/model parallelism for very long sequences.

## Open debates

_None currently recorded._ The important nuance — recorded on the claim — is that
the advertised "no additional communication cost" is **conditional**: it holds
only when per-host compute exceeds KV-block transfer time, i.e. when the block
size is at least the FLOPs-over-bandwidth ratio. On low-bandwidth interconnects or
with small blocks, communication is not fully hidden and overhead reappears
[[claim:ring-attention-scales-context-with-devices]].
