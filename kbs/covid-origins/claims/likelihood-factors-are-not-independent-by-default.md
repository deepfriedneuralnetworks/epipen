---
id: likelihood-factors-are-not-independent-by-default
statement: "Likelihood factors for location, research program, viral features, and experimental choices cannot be multiplied as independent by default because shared causes and nested conditioning can double-count evidence."
topic: methods/bayesian-disagreement
status: emerging
tags: [dependence, double-counting, likelihood-ratio, bayes]
evidence:
  - source: url:acx-rootclaim-debate
    stance: supports
    quote: "Even aside from the failure mode in the sunrise example above (where people are too reluctant to give strong probabilities), it fails because people don’t think enough about the correlations between stages."
    note: "The debate synthesis identifies correlation as the failure mode in multiplying a long chain."
  - source: url:weissman-inconvenient-probability
    stance: supports
    quote: "At several key points we’ll see that several aspects of the observations would not be close to independent under one or the other of the hypotheses, so we’ll be careful in those cases not to break up the likelihoods into separate factors."
    note: "The lab-origin-leaning analysis adopts the same dependence constraint."
resolution:
  state: resolved
  summary: "Factorization is a substantive causal claim. Analysts must either model joint likelihoods or explain why residual dependence is negligible."
  open_questions:
    - "Which COVID-origin factors share Wuhan location, researcher intent, or ascertainment as a common cause?"
  would_resolve: "Published graphical models and sensitivity analyses for alternative dependency structures."
related:
  - priors-encode-reference-class-and-hypothesis-scope
  - model-error-discounting-curbs-false-extremity
  - double-coincidences-can-signal-model-misspecification
---

## Example

Choosing a site and choosing an adjacent sequence feature may both follow one
experimental strategy. Counting them as independent coincidences can create
spurious orders of magnitude.
