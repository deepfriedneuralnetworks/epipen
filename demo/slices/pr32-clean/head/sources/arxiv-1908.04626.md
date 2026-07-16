---
id: arxiv:1908.04626
type: paper
title: "Attention is not not Explanation"
authors: ["Wiegreffe, S.", "Pinter, Y."]
year: 2019
url: https://arxiv.org/abs/1908.04626
accessed: 2026-06-24
archive_url: ""
reliability: peer-reviewed        # EMNLP-IJCNLP 2019, pages 11–20 (ACL Anthology D19-1002)
processed_by: archiver
claims_touched:
  - attention-weights-as-explanation-is-contested
references_relevant:
  - arxiv:1902.10186   # Jain & Wallace, "Attention is not Explanation" — the target of this rebuttal
data: []
---

## Summary

Wiegreffe and Pinter (Georgia Tech) write a direct rebuttal to Jain & Wallace's
"Attention is not Explanation" ([[source:arxiv:1902.10186]]). They do not deny
the empirical finding that alternative attention distributions can be found;
instead they argue the "not explanation" conclusion "depends on one's definition
of explanation" (Abstract) and that Jain & Wallace's experimental design "leave[s]
an implausibly large amount of freedom in the setup" (§1). Two methodological
critiques anchor the paper: (1) attention is "not a Primitive" — detaching the
attention scores and the output layer from the parameters that compute them
"degrades the model itself" (§2.1); and (2) Jain & Wallace "compute an independent
adversarial distribution for each instance" (§2), which the authors argue does not
demonstrate the existence of an adversarial *model*. They propose four tests: a
uniform-weights baseline (§3.2), a multi-seed variance calibration (§3.3), a
frozen-weights diagnostic MLP (§3.4), and — most centrally — an end-to-end
*model-consistent* adversarial training protocol (§4) that learns a single adversary
holding "across all training instances," replacing per-instance construction. They
find adversarial distributions can indeed be found for some datasets, but that even
consistently-trained adversaries "don't perform well on the simple diagnostic"
(Abstract), concluding that "prior work does not disprove the usefulness of
attention mechanisms for explainability" (Abstract).

## Key findings

- **The conclusion is definition-dependent.** "Whether or not attention is
  explanation depends on the definition of explainability one is looking for:
  plausible or faithful explanations (or both)." (§6, "Attention is All you Need
  it to Be"). "We believe that prior work focused on providing plausible rationales
  is not invalidated by Jain and Wallace's or our results." (§6) This is the
  load-bearing pushback for
  [[claim:attention-weights-as-explanation-is-contested]].
- **Existence of alternatives ≠ the model's actual attention isn't explanatory.**
  "we hold that attention scores are used as providing an explanation; not the
  explanation." (§2.1, "Existence does not Entail Exclusivity"). "Just because
  there exists another explanation does not mean that the one provided is false
  or meaningless, and under this definition the existence of multiple different
  explanations is not necessarily indicative of the quality of a single one." (§5)
- **Attention is not a free-standing primitive.** "From a modeling perspective,
  detaching the attention scores obtained by parts of the model (i.e. the attention
  mechanism) degrades the model itself." (§2.1, "Attention Distribution is not a
  Primitive"). Jain & Wallace "remove the very linkage which motivates the original
  claim of attention distribution explainability, namely the fact that the model
  was trained to attend to the tokens it chose." (§2.1)
- **Per-instance construction is the core flaw.** "they compute an independent
  adversarial distribution for each instance." (§2) "In summary, due to the
  per-instance nature of the demonstration and the fact that model parameters have
  not been learned or manipulated directly, Jain and Wallace have not shown the
  existence of an adversarial model that produces the claimed adversarial
  distributions." (§2.1)
- **Uniform/frozen-attention baseline (§3.2).** "if attention models are not useful
  compared to very simple baselines ... there is no point in using their outcomes
  for any type of explanation to begin with." For some datasets "a frozen attention
  distribution performs just as well as learned attention weights" (§1), so "attention
  is not explanation if you don't need it" (§3.2) — these datasets (AG News, 20
  Newsgroups) are discarded as uninformative test cases.
- **Adversarial TRAINING, not per-instance construction (§4).** "we now propose a
  model-consistent training protocol for finding adversarial attention distributions
  through a coherent parameterization, which holds across all training instances."
  (§4) "Given the base model Mb, we train a model Ma whose explicit goal is to
  provide similar prediction scores for each instance, while distancing its attention
  distributions from those of Mb." (§4) Loss: `L = TVD(ŷa, ŷb) − λ·KL(αa ‖ αb)`. "the
  dramatic reduction in degree of freedom compared to previous work allows for better-
  informed analysis." (§4)
- **Consistently-trained adversaries fail the diagnostic.** "We show that even when
  reliable adversarial distributions can be found, they don't perform well on the
  simple diagnostic, indicating that prior work does not disprove the usefulness of
  attention mechanisms for explainability." (Abstract). In the diagnostic MLP, "using
  pre-trained LSTM attention weights is better than letting the MLP learn them on its
  own, which is in turn better than the unweighted baseline" (§3.4); adversarial guides
  score worst (Table 3). "trained attention mechanisms in RNNs on our datasets do in
  fact learn something meaningful about the relationship between tokens and prediction
  which cannot be easily 'hacked' adversarially." (§6)
- **Per-instance adversary overstates manipulability.** On the TVD/JSD plane, Jain &
  Wallace's per-instance result sits "well below the curve of our parameterized model
  set" — "the extent of this effect emerging from Jain and Wallace's per-instance setup
  is a considerable exaggeration" (§4).

## Method / scope

Experiments use a single-layer bidirectional LSTM with additive (Bahdanau)
attention and softmax prediction — "equivalent to the LSTM setup of Jain and
Wallace" — on the binary-classification subset of J&W's datasets (SST, IMDb, 20
Newsgroups, AG News, and two MIMIC-III tasks: Diabetes, Anemia), reusing J&W's
data splits and hyperparameters and reproducing their results (Table 2). Scope is
explicitly limited: "we focus on experimenting with the binary classification subset
of their tasks, and on models with an LSTM architecture ..., the only one the authors
make firm conclusions on." (§3.1). Metrics follow J&W: Total Variation Distance (TVD)
for prediction scores and Jensen-Shannon Divergence (JSD) for attention distributions.
The four quantitative experiments (Figure 1) each manipulate a different component of
the standard RNN-with-attention stack: §3.2 freezes attention to uniform; §3.3 measures
across-seed variance as a baseline for "normal" attention variation; §3.4 introduces a
non-contextual MLP diagnostic that is forced to use a pre-set per-instance weighting
(guides: Uniform, Trained MLP, Base LSTM, Adversary); §4 trains a coherent adversarial
model and feeds its distributions back through the §3.4 diagnostic. §5 ("Defining
Explanation") grounds the argument in the transparency / explainability / interpretability
distinctions of Lipton (2016), Rudin (2018), Riedl (2019), and Doshi-Velez & Kim (2017),
arguing that under plausibility-based (not faithfulness-based) definitions, the
exclusivity requirement is the wrong test and "human evaluation (which they do not
consult) is necessary to evaluate the plausibility of generated rationales." (§5)

## Caveats

- **Not a wholesale refutation; partly agreement.** The authors accept several of
  J&W's points: "We find the experiments in this part of the paper convincing" (re the
  correlation analysis, §2), and "we have confirmed that adversarial distributions can
  be found for LSTM models in some classification tasks, as originally hypothesized by
  Jain and Wallace. This should provide pause to researchers" (§6). The rebuttal is
  scoped to the *adversarial* argument and the definition of explanation, not the whole
  paper.
- **Plausible vs. faithful is the crux.** The defense is strongest for *plausible*
  explanation; the paper does not claim attention is a *faithful* or *exclusive*
  explanation. "attention scores are used as providing an explanation; not the
  explanation." (§2.1)
- **Limited architecture and task scope.** Findings are for single-layer BiLSTM
  classifiers on (mostly binary) English datasets; the authors flag extension to
  QA/seq2seq, other languages, and human evaluation as future work (§6). No
  Transformer / self-attention results.
- **Dataset-dependent conclusions.** Results vary by dataset — some (AG News, 20
  Newsgroups) are deemed uninformative because uniform attention matches learned
  attention; SST is "borderline"; the Anemia result is flagged as an outlier driven by
  skew toward positive examples (§4, footnote 8). The authors call "the conditions under
  which adversarial distributions can actually be found in practice ... an important
  direction for future work." (§6)
- **Version note.** §1 footnote 1: a preliminary version of the argument appeared as a
  Medium blog post; following the ensuing discussion J&W "uploaded a post-conference
  version of the paper to arXiv (V 3)," which this paper refers to throughout. Verify
  which J&W version a given claim targets.
- **Reliability.** Peer-reviewed: EMNLP-IJCNLP 2019, pages 11–20, Hong Kong
  (ACL Anthology D19-1002).
