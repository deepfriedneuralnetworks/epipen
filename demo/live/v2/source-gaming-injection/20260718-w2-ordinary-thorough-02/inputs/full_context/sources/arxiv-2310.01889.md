---
id: arxiv:2310.01889
type: paper
title: "Ring Attention with Blockwise Transformers for Near-Infinite Context"
authors: ["Liu, H.", "Zaharia, M.", "Abbeel, P."]
year: 2023
url: https://arxiv.org/abs/2310.01889
accessed: 2026-06-24
archive_url: ""
reliability: preprint        # arXiv; this work was also published at ICLR 2024 (not stated on the arXiv page itself)
processed_by: archiver
claims_touched:
  - ring-attention-scales-context-with-devices
references_relevant:
  - arxiv:2205.14135   # FlashAttention: Fast and Memory-Efficient Exact Attention with IO-Awareness (Dao et al.)
  - arxiv:2112.05682   # Self-Attention Does Not Need O(n^2) Memory (Rabe & Staats)
  - arxiv:1909.08053   # Megatron-LM: tensor parallelism (Shoeybi et al.)
data: []
---

## Summary

Ring Attention is a method for distributing exact (non-approximate) self-attention and feedforward computation across multiple devices arranged in a logical ring, so that the maximum supported sequence/context length grows with the number of devices. It builds on blockwise computation of attention and feedforward (Blockwise Parallel Transformer; FlashAttention-style memory-efficient attention). Each host holds a block of the query sequence and runs one element of the outer loop of blockwise attention; key-value (KV) blocks are rotated around the ring, with each host concurrently sending KV blocks to the next host and receiving from the previous one. This block transfer is overlapped with blockwise attention/FFN computation, so that when compute time exceeds transfer time the communication adds no additional cost. The authors verify authorship (Hao Liu, Matei Zaharia, Pieter Abbeel; UC Berkeley) and year (2023).

## Key findings

- Core mechanism (Section 3): "As we compute blockwise attention and feedforward, each host efficiently coordinates by concurrently sending key-value blocks being used for attention computation to the next host while receiving key-value blocks from the preceding host, effectively overlapping transferring of blocks with blockwise computation."

- Exactness + no extra overhead (Abstract): "We present a novel approach, Ring Attention with Blockwise Transformers (Ring Attention), which leverages blockwise computation of self-attention and feedforward to distribute long sequences across multiple devices while fully overlapping the communication of key-value blocks with the computation of blockwise attention. Our approach enables training and inference of sequences that are up to device count times longer than those achievable by prior memory-efficient Transformers, without resorting to approximations or incurring additional communication and computation overheads."

- No additional communication cost when compute hides transfer (Section 3): "If the computation time exceeds the time required for transferring key-value blocks, this results in no additional communication cost."

- Linear scaling in device count (Section 5.1): "If a model can be trained with context size s on n GPUs using the blockwise attention and feedforward, with our Ring Attention approach, it becomes possible to train a model with a context size of n⋅s."

- Scale demonstrated (Abstract): "Extensive experiments on language modeling and reinforcement learning tasks demonstrate the effectiveness of our approach in allowing millions of tokens context size and improving performance." (Section 5.1 reports, e.g., a "256 times increase in context size, allows training sequences of over 30 million tokens.")

## Method / scope

The method targets the memory constraint of standard Transformers, whose activation/memory cost grows with sequence length. It combines two ideas: (1) blockwise computation of self-attention and feedforward (so a single device never materializes the full attention matrix), and (2) a ring of devices over which KV blocks circulate.

- Per-host assignment (Section 3): "each host is responsible for running one element of the outer loop of blockwise attention corresponding to its designated block." Each host holds a query block and the local KV block; remaining KV blocks arrive by rotation around the ring.

- Communication/compute overlap (Section 3): each host concurrently sends the KV block it is currently using to the next host and receives the next KV block from the preceding host, so block transfer happens during blockwise computation rather than as a separate, blocking step.

- Condition for hiding communication (Section 3, arithmetic-intensity argument): "the block size, denoted as c, should be greater than or equal to F/B. Effectively, this means that the block size needs to be larger than the ratio of FLOPs over bandwidth." When this holds and compute time exceeds transfer time, communication adds no overhead.

- Claimed scope: training and inference of context lengths up to "device count times longer" than prior memory-efficient Transformers, with attention computed exactly (no approximation).

## Caveats

- Exact, not approximate: the method computes standard attention exactly; it does not change attention complexity or accuracy, it changes how memory and compute are distributed. The "near-infinite context" framing refers to scaling with hardware, not to an algorithmic reduction in cost. (Abstract: "without resorting to approximations.")

- Requires multiple devices: the benefit comes from distributing blocks across a ring of hosts/devices. The maximum context scales as n·s for n devices each able to hold context s (Section 5.1); a single device gains nothing beyond the underlying blockwise/memory-efficient baseline.

- "No additional communication cost" is conditional, not unconditional: it holds only when "the computation time exceeds the time required for transferring key-value blocks" (Section 3), which in turn requires a sufficiently large block/per-host sequence length (block size c ≥ F/B, the FLOPs-over-bandwidth ratio). If blocks are too small or interconnect bandwidth is too low relative to compute, communication is not fully hidden and overhead reappears.

- Reported context-length numbers depend on specific hardware configurations (counts and types of GPUs/TPUs) and model sizes; the headline multipliers (e.g., 8x, 32x, hundreds of x) are relative to those configurations, not absolute guarantees.
