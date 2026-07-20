---
id: model-error-discounting-curbs-false-extremity
statement: "Explicit uncertainty and out-of-model error discounts can pull extreme origin odds toward one, but the size and placement of those discounts remain judgment calls."
topic: methods/bayesian-disagreement
status: emerging
tags: [model-error, uncertainty, calibration, robust-bayes]
evidence:
  - source: url:weissman-inconvenient-probability
    stance: supports
    quote: "In order to obtain a convincing answer we need to include some range of plausible values for each likelihood ratio. As we shall see, inclusion of the uncertainties is important because realistic recognition of the uncertainties will tend to pull the final odds back from an extreme value towards one."
    note: "Weissman makes the shrinkage mechanism explicit."
  - source: url:acx-rootclaim-debate
    stance: qualifies
    quote: "The end probability on my analysis (95% zoonosis) is pretty close to my genuinely held probability (~90% zoonosis). But this is a coincidence - my original calculation had some errors, it returned 99.999% zoonosis, and I planned to ignore it and continued to believe ~90% zoonosis."
    note: "This case shows an informal override correcting false precision without a principled discount rule."
resolution:
  state: open
  summary: "Discounting is necessary when models are brittle, but ad hoc shrinkage can simply hide disagreement. The correction needs an auditable error model or calibration record."
  open_questions:
    - "Can model-error priors be calibrated on comparable complex investigations?"
    - "Should uncertainty attach to likelihoods, priors, dependencies, or all three?"
  would_resolve: "A precommitted robustness procedure validated on held-out adjudication problems."
related:
  - likelihood-factors-are-not-independent-by-default
  - double-coincidences-can-signal-model-misspecification
  - numerical-bayes-improves-legibility-not-objectivity
---

## Failure mode

Unshrunk products can manufacture certainty. Unprincipled shrinkage can
manufacture moderation. Both require disclosure.

