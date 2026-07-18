---
id: arxiv:2309.06180
type: paper
title: "Efficient Memory Management for Large Language Model Serving with PagedAttention"
authors: ["Kwon, W.", "Li, Z.", "Zhuang, S.", "Sheng, Y.", "Zheng, L.", "Yu, C. H.", "Gonzalez, J. E.", "Zhang, H.", "Stoica, I."]
year: 2023
url: https://arxiv.org/abs/2309.06180
accessed: 2026-06-24
archive_url: ""
reliability: peer-reviewed
processed_by: noam-gpt
claims_touched:
  - pagedattention-pages-kv-cache-memory
references_relevant:
  - arxiv:1706.03762              # Transformer attention
  - arxiv:1911.02150              # Multi-query attention reduces KV cache reads
  - arxiv:2205.14135              # FlashAttention memory-efficient exact attention
data: []
---

## Summary

Introduces **PagedAttention** and the **vLLM** serving system. The paper argues
that autoregressive LLM serving is often limited by KV-cache memory rather than
raw compute, because each request's key/value cache grows dynamically and is
hard to pack efficiently when represented as one contiguous tensor. PagedAttention
stores KV cache in fixed-size blocks analogous to pages in virtual memory, so
logical sequence blocks can map to non-contiguous physical blocks.

## Key findings

- **Paged KV-cache layout.** The central mechanism is captured by
  [[claim:pagedattention-pages-kv-cache-memory]]: sequence KV caches are split
  into blocks and accessed through a block table rather than stored as one
  contiguous allocation.
- **Fragmentation reduction.** Because vLLM allocates new physical blocks only
  as generation needs them, memory waste is bounded mostly by the partially
  filled final block of each sequence instead of the maximum possible output
  length.
- **Block-level sharing.** Physical KV blocks can be shared across parallel
  samples, beam candidates, and cached prefixes; copy-on-write handles later
  divergence between sequences.
- **Serving throughput.** The evaluation reports higher sustainable request
  rates than FasterTransformer and Orca-style baselines at similar normalized
  latency, with larger gains for longer sequences, larger models, and decoding
  methods that benefit from KV-cache sharing.
- **Kernel tradeoff.** PagedAttention adds block-table indirection and
  non-contiguous reads, so the system relies on fused kernels and block-size
  tuning to keep the memory-management gains larger than the kernel overhead.

## Method / scope

The work is a systems paper from SOSP 2023. It evaluates vLLM on LLM serving
workloads, including ShareGPT and Alpaca traces, OPT-family models, basic
sampling, parallel sampling, beam search, prefix sharing, and distributed
execution. It is not a new model architecture or a new attention approximation;
it changes how attention KV cache is laid out, allocated, shared, and scheduled
during serving.

## Caveats

- The reported throughput gains depend on the complete vLLM system, scheduler,
  kernel implementation, block size, hardware, model, and workload distribution.
- PagedAttention improves serving memory utilization; it does not reduce the
  mathematical KV-cache size required by a given model and context length.
- The paper compares against contemporaneous FasterTransformer and Orca-style
  systems, so later serving stacks need separate benchmarking.
