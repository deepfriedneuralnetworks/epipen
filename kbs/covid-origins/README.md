# COVID origins: a map of the disagreement

This living knowledge base is not a chronology and does not try to replace the
sources. It turns the COVID-origins dispute into 30 inspectable claims across
seven topics: what the competing mechanisms actually are, which observations
bear on them, where causal interpretation enters, why explicit Bayesian models
diverge, what moved the debate judges, and what evidence could still change the
current assessment.

The dated synthesis is cautious but not symmetric: the WHO SAGO review of
available science through June 2025 considers zoonotic spillover the
best-supported hypothesis, while saying the exact entry event remains
inconclusive and that missing laboratory information prevents confirmation or
elimination of an accidental research-related event. The graph preserves both
parts.

## Start here

Read these three claims in order:

1. [`market-cluster-allows-spillover-or-amplification`](claims/market-cluster-allows-spillover-or-amplification.md)
   separates the strongest shared observation from the causal stories placed on
   it.
2. [`six-origin-estimates-span-twenty-three-orders`](claims/six-origin-estimates-span-twenty-three-orders.md)
   shows why an explicit calculation did not manufacture agreement and routes
   the reader to priors, dependence, Huanan likelihoods, and model error.
3. [`current-evidence-favors-zoonosis-without-closing-lab-route`](claims/current-evidence-favors-zoonosis-without-closing-lab-route.md)
   gives the time-indexed state of the evidence and names the update frontier.

These are also recorded as `start_here` in
[`../covid-origins.origin.json`](../covid-origins.origin.json).

## The structure that matters

The dispute contains three coupled inference problems that are often compressed
into one:

1. **Mechanism selection.** Wildlife spillover, field-acquired infection,
   handling or culture of a natural virus, laboratory adaptation, deliberate
   construction, cold-chain introduction, and deliberate release are different
   hypotheses. They do not share a prior or predict the same genome.
2. **Observation selection.** The early-case map and market samples are not a
   camera pointed at the first infection. Case definitions, referral paths,
   closure, disinfection, animal removal, sequence availability, and later
   screening determine what became observable.
3. **Model selection.** Priors, geographic denominators, factor boundaries,
   dependence assumptions, topology definitions, and out-of-model discounts
   turn shared observations into likelihood ratios. Six visible analyses span
   23 orders of magnitude because they do not make the same choices here.

That decomposition prevents two recurring errors: treating evidence for an
early Huanan focus as direct observation of market spillover, and treating
evidence against purposeful engineering as elimination of every
research-related route.

## Where to navigate

- [`origins/hypothesis-space`](topics/origins/hypothesis-space.md) defines
  mechanism-specific branches before odds are assigned.
- [`epidemiology/market-and-ascertainment`](topics/epidemiology/market-and-ascertainment.md)
  distinguishes early epicenter, first spillover, and amplification.
- [`phylogenetics/early-lineages-and-timing`](topics/phylogenetics/early-lineages-and-timing.md)
  separates observed A/B sequences from multiple-introduction inference.
- [`genomics/furin-site-and-engineering`](topics/genomics/furin-site-and-engineering.md)
  keeps two truths together: the site is unusual among close known relatives
  and is not a unique engineering signature.
- [`laboratory/defuse-and-wiv`](topics/laboratory/defuse-and-wiv.md) distinguishes
  a real proposal from unobserved implementation, precursor, and incident links.
- [`methods/bayesian-disagreement`](topics/methods/bayesian-disagreement.md)
  explains the posterior spread instead of averaging it.
- [`adjudication/judges-and-update-frontier`](topics/adjudication/judges-and-update-frontier.md)
  records what moved the judges and what would now be most valuable to learn.

## Load-bearing evidence

The graph treats the following as load-bearing because altering their
interpretation can reverse a posterior:

- the spatial concentration of the earliest known cases around Huanan,
  including cases without a reported direct link;
- the distinction between positive environmental samples near susceptible
  wildlife and the absence of a directly identified infected market animal;
- whether Huanan is much more expected under wildlife spillover than under
  amplification of an already circulating infection;
- the A/B lineage structure and the assumptions required to infer one versus
  multiple introductions;
- the unusual furin cleavage site, its natural comparators, and the mechanism-
  specific denominator used to assess it;
- the DEFUSE proposal, coupled with the missing evidence that relevant work was
  implemented on a sufficiently close precursor;
- the absence of a known proximal wildlife virus and of publicly verified
  records tying a specific Wuhan research incident to early cases.

By contrast, dramatic but weakly verifiable early-case anecdotes, rumors about
staff illness, and sheer counts of arguments do not carry dedicated positive
claims. They appear only where a source's ascertainment or model criticism makes
them structurally relevant.

## What the judges turned on

Both written decisions favored zoonosis. Their common load-bearing consideration
was epidemiological proximity: the earliest visible outbreak sat amid a
plausible animal interface, while no comparable early case or precursor link to
a laboratory was established. Their calculations were checks and disclosures,
not their claimed source of objectivity. Will described numerical Bayes as
maximizing legibility rather than objectivity; Eric warned that his calculation
created an undeserved appearance of certainty.

That matters because the debate spent large amounts of time on viral features
and disputed anecdotes. Attention was not the same as decision weight.

## Evidence and retrieval boundaries

The ledger contains 20 discovered sources: 16 ingested and four explicitly
skipped. Every cited quote is a byte-for-byte substring of a pinned raw payload,
and each payload has an adjacent SHA-256 provenance sidecar.

- All three YouTube sessions remain `skipped`. The watch pages exposed caption
  tracks, but repeated timed-text requests returned zero bytes. No video is
  quoted as though it had been transcribed.
- The official ODNI PDF returned HTTP 403, including a browser-user-agent retry.
  It was not replaced with a mirror or cited.
- Will's PDF has a defective extracted text layer that collapses many spaces.
  Its source record and exact quotations disclose this.
- The DEFUSE PDF extraction is similarly spacing-damaged. The primary bytes are
  retained; readable interpretation is paired with a secondary debate account.
- Weissman's essay is a living page. Its HTML title, visible heading, and
  revision note disagree about the version; the provenance records all three.
- ACX, Rootclaim, and the judge decisions share argumentative lineage. Repetition
  among them is not counted as independent scientific confirmation.
- SAGO itself lacked original raw data and documents information requests that
  remained unmet. Its institutional synthesis is the time anchor, not a claim
  of omniscience.

See [`discovery-ledger.json`](discovery-ledger.json) and the two immutable
ingestion reports under [`construction-attempts/`](construction-attempts/).

## What this KB deliberately does not cover

It is not a complete bibliography of every origin paper, intelligence claim,
FOIA release, biosafety controversy, or policy implication. It does not infer
motives from missing records. It does not turn a proposal into performed work,
an environmental swab into an infected animal, or a simulation into an observed
spillover. It also does not claim that these authored files passed the
Epistemic PR protocol; no human decision records were created.

## Updating it

Prefer evidence that discriminates mechanisms over evidence that merely makes
one story vivid. The highest-value additions are:

- independently auditable early case, referral, and sequence records;
- pre-closure animal or supply-chain samples containing a proximal virus;
- independently audited laboratory inventories, sequence databases, samples,
  notebooks, grant accounts, biosafety and incident logs, and 2019 staff health
  records;
- replicated model comparisons that expose priors, dependency structures,
  ascertainment, topology definitions, and code.

Authoring rules are in [`CONTRIBUTING.md`](CONTRIBUTING.md).

