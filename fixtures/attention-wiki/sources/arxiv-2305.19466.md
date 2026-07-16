---
id: arxiv:2305.19466
type: paper
title: "The Impact of Positional Encoding on Length Generalization in Transformers"
authors: ["Kazemnejad, A.", "Padhi, I.", "Natesan Ramamurthy, K.", "Das, P.", "Reddy, S."]
year: 2023
url: https://arxiv.org/abs/2305.19466
accessed: 2026-06-24
archive_url: ""
reliability: peer-reviewed        # NeurIPS 2023
processed_by: archiver
claims_touched:
  - nope-decoder-only-length-generalization
references_relevant:
  - arxiv:1706.03762
  - arxiv:2104.09864   # RoPE
  - arxiv:2108.12409   # ALiBi
data: []
---

## Summary

A controlled empirical study comparing the length-generalization behavior of
decoder-only Transformers under five positional-encoding (PE) conditions —
Absolute Position Embedding (APE), T5's Relative PE, ALiBi, Rotary, and no
positional encoding at all (NoPE) — on a battery of reasoning and mathematical
tasks. The headline result is that removing explicit positional encoding does
not hurt and often helps: "NoPE outperforms other explicit positional encoding
methods while requiring no additional computation" (Abstract). The authors give
a theoretical account of why this is possible — the causal attention mask makes
decoder-only Transformers non-permutation-invariant, so position can be inferred
implicitly — and show theoretically that NoPE can represent both absolute and
relative positions, while empirically its learned attention patterns most
resemble T5's relative bias. They also report that scratchpad/CoT prompting is
"not always helpful" for length generalization and that its format matters. The
overall claim: "explicit position encodings are not essential for decoder-only
Transformers to generalize well to longer sequences" (Abstract).

## Key findings

- **NoPE matches or beats the best explicit scheme.** "Surprisingly, the NoPE
  model, which is just a decoder-only Transformer without any positional
  encoding, performs on par with or even better than the best-performing
  explicit PE, T5's Relative Bias" (§4). The contribution is stated in the
  introduction as: "Transformers without positional encoding (NoPE) outperform
  all explicit positional encoding schemes" (§1).
- **Common PEs are ill-suited to length generalization on downstream tasks.**
  "Most commonly used positional encoding methods, including ALiBi, Rotary, and
  APE, are ill-suited for length generalization in downstream tasks and are
  outperformed by T5's Relative PE" (§1).
- **NoPE needs no extra computation.** "NoPE outperforms other explicit
  positional encoding methods while requiring no additional computation"
  (Abstract).
- **Ranking among explicit schemes.** "In most extrapolation scenarios, T5's
  Relative Bias outperforms other explicit positional encodings. ALiBi positions
  itself in the middle of the pack, while APE and Rotary show poor generalization
  performance" (§4).
- **NoPE can theoretically represent both absolute and relative PE.** Contribution
  statement: "We show that NoPE is theoretically capable of representing both
  absolute and relative PEs" (§1). Theorem 1 (absolute): "Let **x** be an input
  sequence of length T+1 to the model. Then, the first layer of f_θ can recover
  absolute positions [1,…,T+1] in the hidden state **H**(1)" (§5.1, Theorem 1).
  Theorem 2 (relative): "the attention dot product between query **q**_n and key
  **k**_m at positions n and m can be expressed as: ⟨**q**_n,**k**_m⟩ =
  f_cnt(**q**,**k**) + f_rel(n−m)" (§5.1, Theorem 2).
- **In practice NoPE learns something resembling T5's relative PE.** "These
  results potentially suggest that a Transformer model without positional
  encoding, trained with stochastic gradient descent learns to represent
  positions in a way similar to T5's Relative PE" (§5.2).
- **Scratchpad is not a reliable fix.** "scratchpad is beneficial solely for the
  addition task. Additionally, our findings indicate that having a positional
  encoding with robust length generalization is crucial since scratchpad/CoT
  alone may not enhance the generalization" (§6). The introduction frames it as:
  "Scratchpad is not always helpful for length generalization and its format
  highly impacts the performance" (§1).

## Method / scope

- **Why decoder-only matters.** The whole approach rests on the causal mask:
  "Note that encoder-only Transformers, such as BERT, become bag-of-words models
  in the absence of positional encoding. However, decoder-only Transformers with
  causal attention mask are not permutation invariant and can model sequences
  even without explicit position information" (§2).
- **PE conditions compared.** "five different position encoding approaches
  including Absolute Position Embedding (APE), T5's Relative PE, ALiBi, and
  Rotary, in addition to Transformers without positional encoding (NoPE)"
  (Abstract).
- **Tasks.** "a battery of reasoning and mathematical tasks" (Abstract); the
  evaluation spans primitive tasks (e.g. copy, reverse), mathematical/reasoning
  tasks (e.g. addition, sorting, summation, parity, polynomial evaluation, LEGO),
  and classical compositional datasets (SCAN, PCFG).
- **Length-generalization protocol.** Models are trained on sequences up to a
  fixed length and tested on longer ones. "Throughout the paper, unless otherwise
  stated, we use L=20" as the maximum training length (with a shorter setting used
  for scratchpad experiments).
- **Model scale.** Decoder-only Transformers of "base" size, "resulting in
  ∼10^7 trainable weights" (≈107M parameters; rendered in the source as ∼10^7).
- **Scale check.** The authors additionally report training 1B-parameter variants
  (ALiBi, Rotary, NoPE) at context length 1024 on a code corpus subset to probe
  whether findings hold at larger scale.

## Caveats

- **Results are on small-scale algorithmic/reasoning tasks, not large-scale LM.**
  The evidence is from a controlled task suite (arithmetic, sorting, parity,
  SCAN/PCFG, etc.) at ~107M parameters trained on short sequences (L=20), not from
  large-scale natural-language pretraining. The authors note they "could not study
  how large-scale pretraining affects different PEs because there are no publicly
  available large language models trained with various PEs under similar
  conditions" (Limitations).
- **"No positional encoding" still relies on the causal mask.** NoPE is not
  position-agnostic in general; the implicit position information comes
  specifically from the autoregressive causal mask of decoder-only Transformers,
  which is "not permutation invariant" (§2). The result should not be read as
  applying to encoder-only / bidirectional models.
- **The theory is existence/capacity, not learned guarantee.** Theorems 1 and 2
  show NoPE *can* represent absolute and relative position under stated
  assumptions (e.g. the absolute-position information in the first layer is "not
  overwritten by any subsequent layers", §5.1); what is *learned* by SGD is an
  empirical observation that NoPE's attention patterns most resemble T5's relative
  bias (§5.2), not a guaranteed outcome.
- **Downstream-task generalization is the metric, not perplexity.** The paper
  argues comparisons based on language-modeling perplexity over long contexts can
  be misleading relative to actual downstream task accuracy; rankings of PE
  schemes here are on the task suite and may differ from perplexity-based studies.
- **Cross-scheme comparisons are within the authors' own controlled setup**, so
  the specific ordering (T5 best, ALiBi middle, APE/Rotary poor) is conditioned on
  these tasks, model size, and training lengths.
