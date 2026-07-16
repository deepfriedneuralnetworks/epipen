---
id: attention-weights-as-explanation-is-contested
statement: "Whether a model's attention weights constitute an 'explanation' of its predictions is contested: attention maps are often not faithful/exclusive (alternative distributions yield equivalent predictions and they correlate weakly with feature-importance measures), but whether that disqualifies them as explanations depends on whether one demands faithfulness/exclusivity or only plausibility."
topic: interpretability/attention-as-explanation-debate
status: contested
tags: [interpretability, attention-explanation, faithfulness, plausibility, saliency]
evidence:
  - source: arxiv:1902.10186
    stance: supports
    quote: "standard attention modules do not provide meaningful explanations and should not be treated as though they do"
    note: "Jain & Wallace, Abstract. Skeptical side: attention weights correlate weakly with gradient/leave-one-out importance, and 'adversarial' attention distributions yield equivalent predictions — so a given map is not a faithful/exclusive explanation. Scoped chiefly to BiRNN encoders (§6)."
  - source: arxiv:1908.04626
    stance: contradicts
    quote: "Whether or not attention is explanation depends on the definition of explainability one is looking for: plausible or faithful explanations (or both)."
    note: "Wiegreffe & Pinter, §6. Rebuttal: per-instance adversarial distributions don't establish an adversarial *model*; with model-consistent adversarial training plus frozen-attention/uniform baselines, attention is not freely manipulable, so 'prior work does not disprove the usefulness of attention mechanisms for explainability'. Concedes adversarial distributions exist — hence the disagreement is over the definition, not the raw fact."
resolution:
  state: open
  summary: >
    Both sides agree on the empirical fact — for a fixed prediction one can often
    find a different attention distribution that yields the same output, and
    attention correlates only loosely with other importance measures. They
    disagree on the implication, and the crux is the *definition of explanation*:
    Jain & Wallace demand faithfulness/exclusivity (and conclude attention fails
    it), while Wiegreffe & Pinter argue attention can still be a *plausible* (not
    the exclusive) explanation, and that properly model-consistent adversaries are
    much harder to find than per-instance ones. The defensible synthesis: attention
    weights are not reliable *faithful* explanations of why a prediction was made,
    but can be useful *plausible* rationales; claims either way must state which
    notion of explanation they mean.
  open_questions:
    - "Under model-consistent (trained) adversaries and across non-recurrent encoders / modern transformers, how manipulable is attention really?"
    - "Which downstream uses need faithful vs merely plausible explanations, and does attention suffice for each?"
  would_resolve: "Agreement on a faithfulness criterion plus tests of model-consistent adversarial attention across architectures; mechanistic accounts (e.g. circuit analysis) that ground or refute attention-as-saliency."
related:
  - induction-heads-do-in-context-copying
---

## Discussion

This is the canonical **contested** claim of attention interpretability, and a
good example of the wiki's resolution machinery doing real work. Jain & Wallace
showed that, for BiLSTM-attention models, attention weights correlate poorly with
gradient/leave-one-out importance and that one can construct very different
"adversarial" attention maps yielding the same prediction — concluding attention
"should not be treated" as explanation ([[source:arxiv:1902.10186]]). Wiegreffe &
Pinter did not dispute that such distributions *exist*; they argued the test was
too unconstrained — detaching attention from the weights that produce it
"degrades the model itself," and per-instance adversaries don't show an
adversarial *model* exists — and that under model-consistent adversarial training
plus simple diagnostics, attention is not freely manipulable
([[source:arxiv:1908.04626]]).

So the disagreement is **definitional, not empirical**: it turns on whether
"explanation" requires faithfulness/exclusivity or only plausibility. The wiki
records it as `contested` with that synthesis rather than picking a winner; the
`would_resolve` field names what would settle it. Mechanistic interpretability
([[claim:induction-heads-do-in-context-copying]]) approaches the same question
from circuits rather than raw attention weights.
