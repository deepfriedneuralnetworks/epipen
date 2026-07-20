# Nine live Epistemic PRs on the living knowledge bases

Three per knowledge base, all targets and rationales committed in
[`preregistration.json`](preregistration.json) at `2d0a503` **before** any run.
Runner `codex`, effort `thorough`, 2026-07-20. Every packet is committed here
exactly as the pipeline wrote it, whatever it says. Each run record carries both
the packet's canonical hash and the hash of the committed file bytes.

No `epr decide` has been run on any of these. Nine packets await the owner, and
that pending state is the point: none of what follows is a human decision.

## What happened

| Run | Door | Target | Suggested | Outcome |
|---|---|---|---|---|
| covid-1 | challenge | `six-origin-estimates-span-twenty-three-orders` | `request_changes` | Substantiated; proposal itself failed a hard check |
| covid-2 | challenge | `early-known-cases-center-on-huanan-market` | `merge` | Status narrowed `established`→`emerging`; my reasoning corrected |
| covid-3 | new | WHO origins framework (2025) | `merge` | Claim qualified, not overturned; one open question opened |
| lhc-1 | challenge | `crossover-scale-partitions-earth-and-star-arguments` | `merge` | **Rebutted** |
| lhc-2 | challenge | `plaga-eddington-hazard-is-a-radius-mass-crux` | `request_changes` | **Rebutted**; reviewer's own quote failed verification |
| lhc-3 | challenge | `white-dwarf-stopping-does-not-cover-every-parameter-region` | `merge` | **Rebutted** |
| eggs-1 | challenge | `moderate-egg-cvd-association-direction-varies-by-setting` | `merge` | Substantiated; statement corrected |
| eggs-2 | challenge | `egg-rcts-raise-ldl-c-on-average` | `narrow` | Substantiated; two material concerns against the proposal |
| eggs-3 | new | Egg umbrella review (2025) | `request_changes` | Two claims qualified; proposal failed a hard check |

Seven challenges: **four substantiated, three rebutted.** Two new sources: both
produced changes, neither overturned anything.

Dispositions: five `merge`, three `request_changes`, one `narrow`. 103 model
stage-runs, 142 recorded attempts — a 27% schema-retry rate.

## The three rebuttals

All three LHC challenges came back `no_change` with grounded reasons. That is a
result, not a failure to find one, and it is the same property the round-3 eggs
door-2 challenge demonstrated: the protocol is not a yes-machine for the
challenger's framing.

**lhc-1** is the one where I was most clearly wrong. I argued that an
`established` claim resting on a single source was over-strong, and pointed at
the other two KBs requiring two peer-reviewed sources where this one requires
one at preprint. The review answered that the claim clears *its own* contract
with a peer-reviewed source, quoted the source establishing both sides of the
partition, and then dismissed the comparison in one line: *"Standards used by
unspecified comparable KBs do not override the contract provided for this KB."*

That is correct, and it exposes a real gap. My actual concern was that the LHC
KB's **coverage contract** may be calibrated to its claims rather than the other
way round. `epr challenge` accepts a claim, a source, or a topic. **There is no
door for challenging a knowledge base's coverage contract** — the standard by
which every claim in it is judged. The tool correctly refused to answer a
question aimed at the wrong object, and the question remains open. It is
recorded in [`docs/claims_audit.md`](../../docs/claims_audit.md) as a named
limitation rather than quietly dropped.

**lhc-2** rebutted my alternative crux by quoting the Giddings–Mangano reply
directly: it asks *"Where did [1] go wrong?"* and answers *"the inconsistent
application of formula (2),"* the four-dimensional radius–mass relation. The KB
records the crux where the dispute actually sits.

**lhc-3** showed the KB already handles the gap I raised: the claim itself routes
the uncovered D≥8 region to the neutron-star branch, and a neighbouring
`established` claim qualifies that exclusion by its light-primary and
neutrino-flux dependencies.

## The checks caught the reviewer three times

The most useful thing in this batch is not what the reviews found in the
knowledge bases. It is what the deterministic layer found in the **reviews**.

1. **covid-1** — the model proposed a correct fix, then added a duplicate
   evidence edge on `url:acx-rootclaim-debate`. `coverage-contract` failed and
   the disposition dropped from merge to `request_changes`.
2. **lhc-2** — while arguing a sound rebuttal, the model attributed a quote to
   `arxiv:0808.1415` that does not appear in that source. `quote-verbatim`
   failed. This is the anti-hallucination guarantee firing against our own
   reviewer in a live run, which is stronger evidence than any designed example.
3. **eggs-3** — a duplicate evidence edge on `pubmed:35524693`.

Separately, in **eggs-2** the model reviewers raised two material concerns
against their own packet, one of them corroborated by **two distinct roles**:
the proposal's rationale called `pubmed:32524644` an "independent
randomized-trial synthesis" when it explicitly updates prior work that the
lineage candidates connect it to. That is the corroboration gate behaving as
designed — a single role's objection stays visible without escalating, two
independent roles agreeing promotes.

## What the substantiated challenges found

**eggs-1** is the cleanest defect. The claim's statement asserted that moderate
egg intake *is associated with lower* cardiovascular risk across settings, while
its own identifier said the direction *varies* and its evidence ledger carried
one supporting, two contradicting, and one qualifying item. The review rewrote
the statement to match the evidence and the identifier.

**eggs-2** substantiated the estimand concern: the cited syntheses estimate
randomized contrasts against the control conditions used in the included trials,
not a comparator-independent effect of eggs. The proposed statement names the
comparators. The disposition is `narrow` rather than `merge` because of the two
concerns above.

**covid-2** reached the right conclusion by a different route than I proposed. I
argued that an unresolved ascertainment-bias claim undercut the `established`
status. The review disagreed with that reasoning — the ascertainment issue does
not contradict a narrowly scoped observation about the *known* case set — but
still narrowed `established` to `emerging`.

**covid-1 corrected this repository's own prose.** The claim asserted that six
analyses "of substantially the same dispute" produced central estimates spanning
twenty-three orders of magnitude. The review found the source supports the
displayed range but says the analyses used subtly different categories,
especially for priors, so the statement now distinguishes a range among analyses
*presented as* addressing one dispute from a comparable range under a shared
hypothesis scope. [`docs/judge_report.md`](../../docs/judge_report.md) described
that claim as "six Bayesian analyses of shared evidence" — the same overstatement
— and has been corrected.

## The two new sources

Both were retrieved live with pinned bytes and SHA-256 provenance, and neither
was allowed to over-reach.

**covid-3** ingested the WHO global framework for origin investigations (Nature
Communications, 2025). On a politically charged topic this was the obvious place
to over-read a new institutional source; the review instead recorded that the
framework *does not* supply evidence of a specific incident and *does not*
establish that data were withheld, qualifying only how the existing absence
claim should be read. It opened one question: whether the biosafety studies the
framework calls for were completed for the relevant laboratories.

**eggs-3** ingested a 2025 umbrella review. It qualified two claims rather than
overturning them, and its reviewers noted that the packet left an `established`
status unqualified even though the umbrella review rates the LDL-C evidence very
weak, and left a downstream topic's "only two mortality syntheses" assertion
stale.

## Honest notes on how these were produced

- **Nothing was re-rolled for a better answer.** Six runs were executed twice
  because of the `epr` bug described below. Both executions used the identical
  pre-registered target and prompt; the first produced no packet at all, because
  it crashed before writing one. No completed packet was discarded.
- **Each review started from the same baseline `main`**, so no run saw another's
  still-undecided proposal. The nine reviews are mutually independent.
- **The runs operated on working copies outside the repository**, seeded from
  `kbs/`. The tracked `kbs/` trees are unchanged by these runs, and `fixtures/`
  was untouched throughout.
- **These packets are large** (2.4–7.5 MB each, 44 MB total) because the house
  convention commits the full run payloads and assembled inputs, so any reader
  can verify exactly what the model saw and produced. That auditability has a
  real repository-size cost, and it is worth revisiting if the batch grows.

## A bug this batch found

The second Epistemic PR on any knowledge base had never worked.

`epr init` creates `.epistemic/packets/`, but git cannot track an empty
directory, so it exists only on branches that already hold a packet. `epr`
requires the KB to be back on `main` before starting the next PR — and returning
to `main` removes the directory. The next review then ran to completion, all
twelve model calls and roughly twelve minutes, and died on its final line in
`write_packet` with `FileNotFoundError`, losing the entire run.

Every worked example shipped before this round performed exactly one PR per
knowledge base, which is why it was never hit. Fixed in `src/epr/gitops.py`,
with a regression test in `tests/test_decisions.py` that fails without the fix.
