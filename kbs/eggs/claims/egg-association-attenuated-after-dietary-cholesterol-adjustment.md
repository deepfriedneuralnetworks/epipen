---
id: egg-association-attenuated-after-dietary-cholesterol-adjustment
statement: "In the six-US-cohort analysis, positive egg associations with incident CVD and mortality were no longer statistically significant after adjustment for dietary cholesterol, leaving unresolved whether the egg coefficient represents cholesterol, other correlated diet, or an egg-specific effect."
topic: methods/study-design-and-causal-attribution
status: open
tags: [eggs, dietary-cholesterol, covariate-adjustment, measurement-error, causal-attribution]
evidence:
  - source: pmc:PMC6439941
    stance: supports
    quote: "The associations between egg consumption and incident CVD (adjusted HR, 0.99 [95% CI, 0.93-1.05]; adjusted ARD, −0.47% [95% CI, −1.83% to 0.88%]) and all-cause mortality (adjusted HR, 1.03 [95% CI, 0.97-1.09]; adjusted ARD, 0.71% [95% CI, −0.85% to 2.28%]) were no longer significant after adjusting for dietary cholesterol consumption."
    note: "The model change is direct evidence of attribution sensitivity, not proof that either adjusted model is causally correct."
resolution:
  state: open
  summary: "Eggs are a major dietary-cholesterol source, so simultaneous adjustment can address mediation, confounding, or collinearity depending on the target effect. The paper cannot make those estimands identical."
  open_questions:
    - "Is dietary cholesterol a mediator to exclude, a correlated exposure to separate, or the treatment component of interest?"
    - "How does correlated food-frequency measurement error affect both coefficients?"
  would_resolve: "A prespecified causal model defining total and cholesterol-independent egg effects, with repeated validated exposure measurements and substitution contrasts."
related:
  - egg-evidence-needs-explicit-estimands
  - pooled-us-cohorts-associated-half-an-egg-with-higher-cvd-and-mortality
  - egg-rct-comparators-define-the-effect
---

## Discussion

This adjustment is not a technical footnote. If the question is the total
effect of choosing eggs, controlling away cholesterol may remove part of that
effect. If the question is whether something about eggs beyond cholesterol
matters, the adjusted coefficient is closer to the target—but only if both
exposures and their confounders are measured well.

