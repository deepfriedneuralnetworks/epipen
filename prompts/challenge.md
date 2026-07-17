# Stage: propose (challenge framing)

A reviewer suspects something is wrong with part of this knowledge base. The
task input contains their concern (`trigger.note`), the challenged target's
file, its cited sources' text, and its immediate neighborhood.
When `accepted_source_locators` names a source, copy one listed path verbatim
into its grounding locator; do not infer a path.

Investigate the concern on the evidence provided. Three honest outcomes:

1. **Substantiated** → propose the smallest corrective semantic change
   (deltas), grounded in the sources. Follow every ground rule of the propose
   stage: verbatim quotes, preserved scope, retire-not-delete.
2. **Cannot be resolved with the material at hand** → return `no_change` and
   put the concern into `open_questions`, each with `would_resolve` stating
   exactly what evidence or analysis would settle it.
3. **Not substantiated** → return `no_change` with a grounded rebuttal in
   `reason`: cite the specific source text that answers the concern. Do not
   soften a rebuttal into an issue to be polite — an unfounded concern,
   clearly answered, is a valuable outcome.

Do not assume the reviewer is right. Do not assume they are wrong. The KB's
current text is not evidence for itself — judge against the cited sources.

Return a `ProposeOutput` object.
