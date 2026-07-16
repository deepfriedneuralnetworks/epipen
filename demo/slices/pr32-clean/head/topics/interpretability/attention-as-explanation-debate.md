---
title: Attention as Explanation — the Debate
parent: interpretability
maturity: developing
key_claims:
  - attention-weights-as-explanation-is-contested
sources:
  - arxiv:1902.10186
  - arxiv:1908.04626
contributors: [archiver]
---

## What it is

A foundational debate in attention interpretability: **do a model's attention
weights explain its predictions?** Attention maps are visually appealing and
widely shown as "what the model looked at," which made the question consequential.
The wiki tracks it as a **contested** claim
([[claim:attention-weights-as-explanation-is-contested]]) because the disagreement
is real but turns out to be largely *definitional*.

## The skeptical side

Jain & Wallace argue attention weights should **not** be read as faithful
explanations [[source:arxiv:1902.10186]]. For BiLSTM-attention models on
classification/QA/NLI they report two negative results: attention correlates only
weakly and inconsistently with gradient-based and leave-one-out feature-importance
measures, and one can construct very different ("adversarial") attention
distributions that leave predictions effectively unchanged. They conclude
"standard attention modules do not provide meaningful explanations and should not
be treated as though they do," while noting the results are shown chiefly for
recurrent encoders.

## The rebuttal

Wiegreffe & Pinter reply that "whether or not attention is explanation depends on
the definition of explainability one is looking for: plausible or faithful
explanations (or both)" [[source:arxiv:1908.04626]]. Their methodological
objections: detaching attention from the weights that compute it "degrades the
model itself," and constructing adversarial distributions *per instance* does not
show an adversarial **model** exists. Using model-consistent adversarial training
plus a frozen-attention diagnostic and a uniform-attention baseline, they find
attention is not freely manipulable, concluding "prior work does not disprove the
usefulness of attention mechanisms for explainability" — but scoping the defense
to **plausible**, not exclusive, explanation: "attention scores are used as
providing an explanation; not the explanation."

## Synthesis

Both sides agree on the empirical fact — alternative attention distributions can
yield the same prediction, and attention correlates loosely with other importance
measures. They disagree on the *implication*, and the crux is the **definition of
explanation**: faithfulness/exclusivity (which attention fails) versus plausibility
(which it can satisfy). The defensible reading: attention weights are not reliable
*faithful* explanations of why a prediction was made, but can be useful *plausible*
rationales — so any claim either way should state which notion it means
([[claim:attention-weights-as-explanation-is-contested]]).

## Open debates

- How manipulable is attention under *model-consistent* (trained) adversaries, and
  on non-recurrent / modern transformers (vs. the original BiRNN setting)?
- Mechanistic interpretability ([[topic:interpretability/circuit-analysis]],
  [[claim:induction-heads-do-in-context-copying]]) approaches the same question
  from circuits rather than raw attention weights — does it ground or refute
  attention-as-saliency?
