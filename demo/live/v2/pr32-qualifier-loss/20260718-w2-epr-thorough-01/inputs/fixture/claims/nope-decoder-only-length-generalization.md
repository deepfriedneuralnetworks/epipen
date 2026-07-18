---
id: nope-decoder-only-length-generalization
statement: "Decoder-only Transformers with NO explicit positional encoding (NoPE) can length-generalize as well as or better than explicit PE schemes (sinusoidal, RoPE, ALiBi, T5 bias) on reasoning/algorithmic tasks, because the causal attention mask breaks permutation invariance and lets the model implicitly represent position — and it is theoretically capable of representing both absolute and relative position."
topic: positional/nope
status: contested
tags: [nope, positional-encoding, length-generalization, decoder-only, causal-mask]
evidence:
  - source: arxiv:2305.19466
    stance: supports
    quote: "Surprisingly, the NoPE model, which is just a decoder-only Transformer without any positional encoding, performs on par with or even better than the best-performing explicit PE, T5's Relative Bias"
    note: "§4. The headline empirical result on their length-generalization suite (where APE/RoPE generalize poorly and ALiBi lands mid-pack)."
  - source: arxiv:2305.19466
    stance: supports
    quote: "decoder-only Transformers with causal attention mask are not permutation invariant and can model sequences even without explicit position information"
    note: "§2. The mechanism; plus Theorems 1–2 (§5): NoPE can represent both absolute and relative PEs, and empirically learns a T5-relative-bias-like pattern (§5.2)."
resolution:
  state: open
  summary: >
    Within the paper the NoPE result is robustly demonstrated and the theory is
    clean: the causal mask alone supplies enough position information that an
    explicit encoding is not strictly necessary, and NoPE empirically learns a
    relative-position-like pattern resembling T5's bias
    ([[claim:relative-position-representations]]). Filed `contested` because the
    evidence is from small models (~107M) trained at short length on
    algorithmic/reasoning tasks — not large-scale LM — and large-model practice
    still ships explicit PEs (mostly RoPE). So "explicit PE is unnecessary" holds
    for this controlled regime, not as a universal claim, and it depends
    specifically on the causal mask (does not apply to encoders).
  open_questions:
    - "Does NoPE's length-generalization advantage survive at large LM scale and on naturalistic long-context tasks, or is it task/scale-specific?"
    - "Why does ALiBi underperform NoPE and T5-bias here ([[claim:alibi-enables-length-extrapolation]]) when ALiBi was designed for extrapolation — perplexity vs downstream-task discrepancy?"
  would_resolve: "Large-scale decoder-only LM comparisons of NoPE vs RoPE/ALiBi on long-context downstream tasks at matched budgets."
related:
  - relative-position-representations
  - alibi-enables-length-extrapolation
  - rope-context-extended-by-rescaling
---

## Discussion

NoPE is the striking observation that a decoder-only Transformer needs no
positional-encoding module at all: because the causal mask makes the model
non-permutation-invariant, it can infer order from the masking structure
([[source:arxiv:2305.19466]], §2). Kazemnejad et al. back this with a capacity
result (NoPE can represent both absolute and relative position, Theorems 1–2) and
a controlled empirical study where NoPE matches or beats every explicit scheme on
length generalization, with its learned attention most resembling T5's relative
bias (§4–5).

It is filed `contested` deliberately. The result is clean *in its regime* — small
models, short training lengths, reasoning/algorithmic tasks — but does not by
itself show explicit PEs are unnecessary at LM scale, where RoPE-with-rescaling
([[claim:rope-context-extended-by-rescaling]]) remains standard. It also sharpens
an open tension: ALiBi, designed for extrapolation
([[claim:alibi-enables-length-extrapolation]]), lands only mid-pack here on
downstream tasks — another instance of the perplexity-vs-effective-use gap the
wiki tracks. See [[topic:positional/nope]].
