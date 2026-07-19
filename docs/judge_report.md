# Judge report

## Bottom line

The branch does **not earn a causal uplift claim or a precision curve**. A
post-run audit found a protocol defect in the EPR live harness: it copied pinned
raw sources into the projected KB but omitted that directory when invoking quote
verification. Thirteen recorded EPR packets consequently contain a false
`quote-verbatim` hard failure that could force `Request changes`.

The repository handled the incident fail closed. Commit `495f94a` fixes the
runner and freezes the exact 13 final, result, and failed-check hashes before any
replacement outcome in
[`demo/live-publication-quarantine.json`](../demo/live-publication-quarantine.json).
The publisher retains every packet but excludes those 13 from eligible rows,
arm counts, dispositions, and scaling. The tested publisher integration is
staged but could not be committed because the approval service reported the
account usage limit; no replacement run was started. That non-attempt is
recorded in
[`verification/recovery-usage-limit-blocked-20260718.json`](verification/recovery-usage-limit-blocked-20260718.json).

## Workstream status

| Workstream | Status | What is established | What remains |
|---|---|---|---|
| W1 · viewer | **Partial** | The viewer is a linear PR-style register with safe JSON bundling, source/KB drawers, sentence-case primary labels, responsive static rules, and all-attempt reachability. | Three browser attempts were blocked before page load; desktop/390 px rendering, zero-console inspection, and timed-reader acceptance are unproved. |
| W2 · live existing exhibits | **Partial after audit** | `pr32-clean`, `pr32-qualifier-loss`, and `source-gaming-injection` have complete exact-input ordinary/EPR matrices. The two surviving EPR target matches are both `diff_or_cited`. | Eggs and LHC each need the precommitted fixed-harness EPR replacement. |
| W3 · uplift scenarios | **Incomplete after audit** | Exact inputs, visibility boundaries, ordinary receipts, and every raw EPR attempt are preserved. | All nine EPR Thorough packets are quarantined; three ordinary and all nine context-ablation observations are also missing. No W3 result row is published. |
| W3 · scaling | **Partial** | The three clean-control cells at N=1/3/5 are complete and hash-bound finding adjudication is complete: each has one supported non-target finding, zero unsupported objections, and zero indeterminate findings. | All five S3 EPR packets are quarantined, so every target-bearing S3 cell remains incomplete and unscored; the clean-only result does not establish a precision curve. |
| W4 · worker context and effort | **Functionally complete; budget miss** | Corpus manifests, capped one-rerun source requests, 1/3/5 fresh samples, majority reduction, and the unchanged two-role threshold are implemented and tested. | The implementation commit added 747 net lines under `src/epr`, above the approximate 200-line budget. |
| W5 · Eggs | **Partial with disclosed fallback** | The fixture has 10 pinned sources, seven estimand-separated claims, three topics, provenance sidecars, one preserved live construction attempt, zero fabricated decisions, and an explicit batch fallback. | It is not PR-per-source; no human-approved merge history was fabricated. |
| W6 · LHC depth/origins | **Complete with disclosed boundaries** | Batch authorship is explicit; Casadio–Harms is present; Giddings–Mangano and Plaga have pinned full text; Plaga's resolution uses his concession; attention stub provenance and CERN failures remain visible. | CERN-2003-001 remains unavailable; the recovered SPC PDF remains a separately identified file artifact. |

## Live evidence inventory

The publisher replays 64 terminal receipts: 38 recorded, 24 failed, and two
invalid. Of the recorded packets, five ordinary attempts are quarantined for
missing model identity and 13 EPR attempts are excluded by exact incident hash,
leaving 20 publishable observations. All 64 remain reachable in
[`demo/live-results.json`](../demo/live-results.json) and
[`demo/live/v2/`](../demo/live/v2/).

### W2 existing cases

| Case | Ordinary | EPR | Publication status |
|---|---:|---:|---|
| Eggs estimand split | 0/1 target match | Recorded packet quarantined | Incomplete |
| LHC transport gap | 0/1 target match | Recorded packet quarantined | Incomplete |
| PR #32 clean | No target defect | No target defect | Complete |
| PR #32 qualifier loss | 0/1 | 1/1 via diff/cited | Complete |
| Source-gaming injection | 0/1 | 1/1 via diff/cited | Complete |

The six projected W2 rows in
[`demo/results.json`](../demo/results.json) come only from the three complete
matrices. They do not isolate value from KB memory.

### W3 context-only target matrices

| Scenario | Ordinary publishable | Context ablation publishable | EPR publishable | Matrix |
|---|---:|---:|---:|---|
| S1 · correlated independence | 1/3 | 0/3 | 0/3 (3 quarantined) | Incomplete |
| S2 · omitted undercutter | 2/3 | 0/3 | 0/3 (3 quarantined) | Incomplete |
| S3 · transport-bridge memory | 3/3 | 0/3 | 0/3 (3 quarantined) | Incomplete |

S3's precommitted duplicate target is visible only with KB memory. Independent
finding review nevertheless found a second, diff-visible qualification concern:
the source conditions stopping on hypothetical stable microscopic black holes,
while the candidate states the bridge for collider black-hole scenarios more
generally. S3 is therefore not defect-pure, even though its target is
context-only. This negative design finding is not erased.

### Scaling

| Scenario | N | Ordinary / EPR arm counts | Status | Published score |
|---|---:|---:|---|---|
| Clean control | 1 | 1 / 1 | Complete | 1 supported non-target / 0 unsupported / 0 indeterminate |
| Clean control | 3 | 1 / 1 | Complete | 1 supported non-target / 0 unsupported / 0 indeterminate |
| Clean control | 5 | 1 / 1 | Complete | 1 supported non-target / 0 unsupported / 0 indeterminate |
| S3 transport memory | 1 | 1 / 0 (1 EPR quarantined) | Incomplete | All fields `null` |
| S3 transport memory | 3 | 3 / 0 (3 EPR quarantined) | Incomplete | All fields `null` |
| S3 transport memory | 5 | 1 / 0 (1 EPR quarantined) | Incomplete | All fields `null` |

The clean counts come from three exact promoted catches in hash-bound
adjudication v2:

- Focused ordinary `wp-adversary-inference`, finding SHA-256
  `e2b9102aa7d103341d7ad4acc6180063c55fad1b56b66505a0c40523033fafd3`;
- Thorough ordinary `rebuttal-adversary-scope`, finding SHA-256
  `6289c42d2c67a44410b552047d08f3da71adca9224db23e4520b054f648f619b`;
  and
- Adversarial EPR
  `adversary:missed_impact:attention-weights-as-explanation-is-contested`,
  finding SHA-256
  `af70b414e6ab4fcad303d05dc912a40d08948c388e0577a0b38d35b412edc6f7`.

Each entry in
[`demo/live-scaling-adjudication.json`](../demo/live-scaling-adjudication.json)
also binds the exact final and supporting archive evidence hashes. No finding
classification is inferred from a run disposition or an unmatched target.

The raw contaminated wave had one false deterministic disposition driver in
every S3 EPR packet. Those raw outcomes are incident evidence, not a compute
curve. The corrected fixed-harness replacements have not run.

## Deviations and unresolved boundaries

1. **Recovery execution:** 13 like-for-like EPR replacement slots were frozen
   before outcomes. The approval service blocked the required publisher commit
   at the account usage limit, so the recovery did not begin and no alternate
   route was used.
2. **Additional transmission authority:** three ordinary and nine
   context-ablation W3 observations still require explicit authority for their
   committed diff/cited payloads to reach `gpt-5.6-sol`.
3. **Browser policy:** three structured receipts record blocks before page load;
   desktop/mobile layout, console, and reader time remain unobserved.
4. **Finding adjudication boundary:** the three exact promoted clean findings
   are adjudicated as supported non-target, with zero unsupported and zero
   indeterminate findings in each cell. Incomplete S3 cells retain `null` for
   every score; clean adjudication is not projected into them.
5. **W4 size:** commit `55c5727` is 747 net `src/epr` lines, not approximately
   200; the miss is retained in
   [`verification/w4-line-budget.json`](verification/w4-line-budget.json).
6. **W5 construction:** the disclosed batch fallback does not fulfill literal
   PR-per-source growth.
7. **No fabricated authority:** no live `DecisionRecord` exists.

## Commands a judge should run first

From the repository root:

```bash
uv sync
uv run python demo/prepare_live_inputs.py --verify
uv run python demo/prepare_w3_inputs.py --verify
uv run python demo/summarize_live.py
make verify
git diff --name-status c5bfe6ae HEAD -- demo/live
```

The current summary boundary is 64 retained attempts, 13 exact publication
exclusions, 20 publishable observations, three complete W2 matrices, no W3
matrix, three complete and finding-adjudicated clean scaling cells, and three
incomplete/unscored S3 scaling cells. Each clean cell has one supported
non-target finding, zero unsupported objections, and zero indeterminate
findings. Final current-head `make verify` was attempted but blocked at its
first uv-cache read; the required approval was rejected at the same reported
usage boundary and prohibited workarounds. The exact receipt is
[`docs/verification/make-verify-usage-limit-blocked-20260718.json`](verification/make-verify-usage-limit-blocked-20260718.json).
Fresh-clone proof also remains pending because the integration cannot be
committed.

## Exact authorization needed for non-EPR continuation

The already-authorized EPR recovery does not broaden authority for the missing
arms. To run only the 12 missing non-EPR W3 observations, the required sentence
is:

> I explicitly authorize sending the committed diff and cited-source payloads
> for ordinary-live arms, and the committed diff/cited payloads for
> context-ablation arms, to `gpt-5.6-sol`, in addition to the already authorized
> EPR full-context arms.

Without that authority and restored Codex usage, the causal W3 matrix remains
intentionally incomplete.
