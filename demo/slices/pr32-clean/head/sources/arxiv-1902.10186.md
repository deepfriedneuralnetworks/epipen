---
id: arxiv:1902.10186
type: paper
title: "Attention is not Explanation"
authors: ["Jain, S.", "Wallace, B. C."]
year: 2019
url: https://arxiv.org/abs/1902.10186
accessed: 2026-06-24
archive_url: ""
reliability: peer-reviewed        # NAACL-HLT 2019 long paper (ACL Anthology N19-1357, pp. 3543–3556); also on arXiv
processed_by: archiver
claims_touched:
  - attention-weights-as-explanation-is-contested
references_relevant:
  - arxiv:1706.03762
data: []
---

## Summary

Jain & Wallace empirically test whether the attention weights produced by standard neural NLP models can be treated as faithful "explanations" of model predictions, i.e. as indicating which input units were responsible for an output. Across a range of text classification, question answering (QA), and natural language inference (NLI) tasks using primarily a BiLSTM (BiRNN) encoder with additive attention, they run two families of experiments: (1) correlating attention weights with gradient-based and leave-one-out feature-importance measures, and (2) constructing alternative ("counterfactual" / "adversarial") attention distributions and checking whether the model's prediction changes. They find attention correlates only weakly and inconsistently with feature importance, and that very different attention distributions frequently yield effectively equivalent predictions. They conclude that standard attention modules "do not provide meaningful explanations and should not be treated as though they do" (Abstract).

Published at NAACL-HLT 2019 (ACL Anthology N19-1357, pp. 3543–3556). Code at https://github.com/successar/AttentionExplanation .

## Key findings

The paper sets out two properties that should hold *if* attention provides an explanation, and reports that neither consistently holds:

> "Assuming attention provides an explanation for model predictions, we might expect the following properties to hold. (i) Attention weights should correlate with feature importance measures (e.g., gradient-based measures); (ii) Alternative (or counterfactual) attention weight configurations ought to yield corresponding changes in prediction (and if they do not then are equally plausible as explanations). We report that neither property is consistently observed by standard attention mechanisms in the context of text classification, question answering (QA), and Natural Language Inference (NLI) tasks when RNN encoders are used." (§1 Introduction and Motivation)

The two research questions and the answers:

> "1. To what extent do induced attention weights correlate with measures of feature importance – specifically, those resulting from gradients and leave-one-out methods? 2. Would alternative attention weights (and hence distinct heatmaps/"explanations") necessarily yield different predictions? Our findings with respect to these questions (assuming a BiRNN encoder) are summarized as follows: (1) Only weakly and inconsistently, and, (2) No; it is very often possible to construct adversarial attention distributions that yield effectively equivalent predictions as when using the originally induced attention weights, despite attending to entirely different input features. Further, randomly permuting attention weights often induces only minimal changes in output." (§1)

**Argument 1 — weak correlation with feature-importance measures.** The motivating example (Figure 1):

> "Further, the attention weights in this case correlate only weakly with gradient-based measures of feature importance (τg = 0.29). And arbitrarily permuting the entries in α yields a median output difference of 0.006 with the original prediction." (§1)

> "We empirically characterize the relationship between attention weights and corresponding feature importance scores. Specifically we measure correlations between attention and: (1) gradient based measures of feature importance (τg ), and, (2) differences in model output induced by leaving features out (τloo )." (§4.1 Correlation Between Attention and Feature Importance Measures)

(Table 2 reports mean Kendall τ correlations; e.g. for SST the gradient correlation under a BiLSTM is roughly 0.34–0.36, while under a non-recurrent "Average" encoder it rises to ~0.60–0.61, illustrating the dependence on the encoder.)

**Argument 2 — alternative / adversarial attention distributions yield equivalent predictions.** On counterfactual distributions in general:

> "Under the assumption that attention weights are explanatory, such counterfactual distributions may be viewed as alternative potential explanations; if these do not correspondingly change model output, then the original attention weights do not provide unique explanation for predictions, i.e., attending to other features could have resulted in the same output." (§4.2)

On the adversarial construction specifically:

> "The intuition is to explicitly seek out attention weights that differ as much as possible from the observed attention distribution and yet leave the prediction effectively unchanged. Such adversarial weights violate an intuitive property of explanations: shifting model attention to very different input features should yield corresponding changes in the output. Alternative attention distributions identified adversarially may then be viewed as equally plausible explanations for the same output." (§4.2.2 Adversarial Attention)

> "Mass toward the upper-bound of 0.69 indicates that we are frequently able to identify maximally different attention weights that hardly budge model output. We observe that one can identify adversarial attention weights associated with high JSD for a significant number of examples." (§4.2.2)

**Overall conclusion:**

> "We have provided evidence that correlation between intuitive feature importance measures (including gradient and feature erasure approaches) and learned attention weights is weak when using a BiRNN encoder (Section 4.1). We also established that counterfactual attention distributions — which would tell a different story about why a model made the prediction that it did — often have no effect on model output (Section 4.2). These results suggest that while attention modules consistently yield improved performance on NLP tasks, their ability to provide transparency for model predictions is (in the sense of pointing to inputs responsible for outputs) questionable." (§6 Discussion and Conclusions)

> "We note that the counterfactual attention experiments demonstrate the existence of alternative heatmaps that yield equivalent predictions; thus one cannot conclude that the model made a particular prediction because it attended over inputs in a specific way." (§6)

## Method / scope

- **Definition of "explanation" used.** Transparency is "Defined as per (Lipton, 2016); we are interested in whether attended-to features are responsible for outputs." (§1, footnote 2). The operative test is *faithfulness / exclusivity*: attention is explanatory only if attended-to inputs are responsible for the output (property i) and if the explanation is unique, i.e. alternative attention would change the prediction (property ii). The paper notes adversarial distributions "may then be viewed as equally plausible explanations for the same output" (§4.2.2), undermining uniqueness.

- **Model architecture.** Inputs are embedded, then "We predominantly consider a Bi-RNN as the encoder module, but for completeness we also analyze convolutional and (unordered) 'average embedding' variants." (§2). Attention is induced via a similarity function with two variants: "Additive φ(h, Q) = vT tanh(W1 h + W2 Q) (Bahdanau et al., 2014) and Scaled Dot-Product φ(h, Q) = hQ/√m (Vaswani et al., 2017)" (§2). A dense decoder consumes the attention-weighted instance representation hα = Σ α̂t · ht to produce ŷ (§2). Results in the paper are for additive attention; "The results for Scaled Dot Product in its place are comparable." (§4).

- **Tasks and datasets** (§2–§3): classification, QA, and NLI. Binary text classification: Stanford Sentiment Treebank (SST), IMDB Large Movie Reviews, Twitter Adverse Drug Reaction (ADR), 20 Newsgroups (Hockey vs Baseball), AG News (Business vs World), MIMIC ICD9 Diabetes, MIMIC ICD9 Anemia (Chronic vs Acute). QA: CNN News Articles (cloze) and bAbI (tasks 1/2/3). NLI: SNLI, with "an attention distribution over premise words conditioned on the hidden representation induced for the hypothesis." (§3).

- **Metrics / procedures.** Correlations measured with Kendall τ between attention and gradient (τg) / leave-one-out (τloo) importance (§4.1). Output change measured by Total Variation Distance (TVD); attention-distribution difference measured by Jensen-Shannon Divergence (JSD) (§4). Counterfactuals generated two ways: random permutation of attention weights (§4.2.1) and an explicit optimization for adversarial weights maximizing JSD from the observed attention subject to TVD between predictions ≤ ε, with ε = 0.01 for text classification and 0.05 for QA (§4.2.2).

## Caveats

- **Architecture/task scope.** The strong claims are stated for **BiRNN (BiLSTM) encoders**; on non-recurrent "Average" encoders, attention correlates with gradients much more strongly (Table 2), and the authors themselves flag: "Alternative attention specifications may yield different conclusions" (§6). They restrict to "comparatively simple instantiations of attention mechanisms" and explicitly do **not** consider BiAttentive / co-attention architectures (Parikh et al. 2016; Seo et al. 2016; Xiong et al. 2016) (§3). They also limit to "tasks with unstructured output spaces, i.e., we have not considered seq2seq tasks" (§6).

- **"Explanation" is narrowly defined** as faithfulness + uniqueness (attended features being responsible for, and uniquely explaining, the output) per Lipton (2016); the paper does not address plausibility-to-humans as the criterion.

- **Feature-importance baselines are not ground truth.** "We do not imply that such alternative measures are necessarily ideal or should be considered 'ground truth'. ... exactly how strong such correlations 'should' be to establish reliability as explanation is an admittedly subjective question." (§6) The authors also caution that adversarial weights "may themselves be unlikely under the attention module parameters" (§6) — a point later emphasized by the rebuttal literature (e.g. Wiegreffe & Pinter 2019, "Attention is not not Explanation").
