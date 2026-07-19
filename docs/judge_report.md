# Judge report

## Bottom line

This repository earns a narrow, replicated **context contrast**, not a general
causal-uplift claim. Under the committed fixtures, model, inputs, and scoring
contract, full-context EPR found the precommitted target in S2 once and in S3
three times; ordinary review and the matched no-KB arm found neither target.
S1 was null in every arm.

| Fixed Thorough scenario | Ordinary | No KB memory | EPR + KB memory |
|---|---:|---:|---:|
| S1 · correlated independence | 0/3 | 0/3 | 0/3 |
| S2 · omitted undercutter | 0/3 | 0/3 | 1/3 via `full_context` |
| S3 · existing equivalent claim | 0/3 | 0/3 | 3/3 via `full_context` |

The result is meaningful inside those exact scenarios and insufficient outside
them. It uses one configured model and intentionally constructed fixtures; it
does not measure whether a thoughtful person makes better decisions and does
not compare against the strongest deep-research or top Claude Code baseline.
S3 also contains a separate diff-visible qualification concern, so it is not
defect-pure.

## Alignment with the competition rubric

These ratings apply the
[published judging criteria](https://docs.google.com/document/d/1wtKAjpvEiMWn-RpFDi_2Vqcvt5i3sCFPmUt3MtsKOjo/edit?tab=t.v8o9nnadfvtm).
They are a candid repository self-audit, not organizer scores.

| Rubric dimension | Alignment today | Evidence and limiting boundary |
|---|---|---|
| Epistemic uplift | **Partial** | Exact grounding, qualifier/crux checks, visible uncertainty, and W2/W3 catches are real. The study is scenario-level; no reader-outcome study or strongest-baseline comparison was run. |
| Generalizability | **Partial** | Attention, LHC, and Eggs exercise different knowledge shapes through mostly case-agnostic code. The empirical study remains one model, supplied/constructed fixtures, and one repository KB convention. |
| Compounding and shareability | **Strong protocol evidence** | Packets, Decisions, Issues, source hashes, dissent, and immutable Git history make later challenge/audit reusable. External adoption evidence and a bring-your-own-KB adapter remain absent. |
| Scalability | **Partial** | Bounded graph scans, capped source grants, 1/3/5 sampling, independent roles, and deterministic reduction are implemented. Six fixed-fixture cells are complete but non-monotone and cannot establish a compute/precision curve. |
| Methodological transparency | **Strong** | The study plan, payload boundaries, exact failures, nulls, exclusions, replacements, hashes, and claim audit are committed. Browser/timed-reader acceptance is explicitly unearned. |
| Adversarial robustness | **Strong protocol evidence** | Hostile source text, fail-closed publishing, two-role promotion, dissent, exact quarantine, and hash-bound adjudication are tested. No independent motivated-human or cross-model red team was run. |
| Insight contribution | **Strong framing, narrow validation** | The useful object is an epistemic diff plus bounded memory, not merely a file diff; more compute buys scrutiny, not authority; and diff-visible catches must be separated from memory-only catches. Validation remains small. |

Overall, the repository is plausibly aligned with a **Strong methodological
submission** after the judge-path cleanup. The present evidence does not support
“Transformative,” broad uplift percentages, or claims of superiority over
state-of-the-art research agents.

## What changes about the problem

1. **The file diff is not the only review object.** A durable knowledge change
   needs semantic claim/evidence deltas, exact grounding, qualifier visibility,
   and bounded downstream impact.
2. **Memory value must be isolated.** The four target-bearing W2 cases were EPR
   4/4 versus ordinary 0/4, but all catches were `diff_or_cited`; only W3
   separates full KB context from matched reduced-context review.
3. **Compute increases scrutiny, not authority.** Effort changes context,
   samples, roles, and adversarial passes. Deterministic policy still produces
   the suggestion, and a separate hash-bound human record makes the decision.

## Evidence ledger

The fail-closed publisher derives every count from 91 immutable terminal
attempts: 63 recorded, 26 failed, and two invalid. Thirteen exact EPR originals
remain excluded by the hash-bound raw-directory incident quarantine, and five
older ordinary records remain ineligible because they lack model identity.
That leaves 45 eligible observations and 37 rows across eight complete matched
matrices. Failed, invalid, excluded, and replacement finals all remain
reachable from [`demo/live-results.json`](../demo/live-results.json) and
[`demo/live/v2/`](../demo/live/v2/).

W2 contains five complete ordinary/EPR matrices. The clean case has no target
defect. Eggs, LHC, qualifier loss, and source gaming are ordinary 0/1 versus
EPR 1/1, all through `diff_or_cited`. This supports the review structure on
those supplied inputs; it does not isolate added KB memory.

The six effort cells are also complete and exactly finding-adjudicated. Each
clean-control cell has target 0 / supported non-target 1. S3 has target /
supported-non-target counts of 0/1 at Focused, 3/5 at Thorough, and 1/4 at
Adversarial, with zero unsupported and zero indeterminate findings. The counts
are fixed-fixture observations, not independent error estimates or a monotone
precision curve. Focused also has a structural floor: one enabled role cannot
satisfy the unchanged two-role promotion threshold for a model-only concern.

## Workstream boundary

| Workstream | State | Honest boundary |
|---|---|---|
| W1 · viewer | **Static contract complete; browser partial** | Result-first, self-contained, hardened, responsive rules, all-attempt reachability. Four permitted local-page attempts were blocked before load, so desktop/390 px rendering, console silence, and timed-reader acceptance are not claimed. |
| W2 · live exhibits | **Complete** | Five exact-input matrices; four seeded EPR catches, all diff/cited rather than memory-only. |
| W3 · context study | **Complete, narrow** | S1 null, S2 weak signal, S3 strong context contrast. One model/three fixtures; S3 not defect-pure. |
| W3 · effort observations | **Complete, thesis unearned** | Six adjudicated cells; non-monotone counts and one cell per tier do not establish scaling precision. |
| W4 · context/effort semantics | **Functional; size miss** | Capped requests, rerun, 1/3/5 sampling, and reduction are tested. The implementation added 747 net `src/epr` lines, above the approximate 200-line target. |
| W5 · Eggs | **Partial with disclosed fallback** | Ten sources, seven estimand-separated claims, three topics, preserved construction evidence. No PR-per-source human-decision history was fabricated. |
| W6 · LHC | **Complete with retrieval bounds** | Required chain depth/origins landed; CERN-2003-001 remains unavailable and one recovered CERN artifact remains separately identified. |

No live `DecisionRecord` exists; model suggestions are never presented as
human decisions.

## Three-minute path and verification

From the repository root:

```bash
uv sync
make demo
```

The viewer landing is the result summary. Inspect S3, then S1. For the ledger
boundary without printing the 45,000-line full summary:

```bash
jq '{
  attempts: .attempt_count,
  statuses: .status_counts,
  eligible: (.eligible_rows | length),
  rows: (.head_to_head_rows | length),
  matrices: (.matrix_status | map(select(.complete)) | length),
  effort_cells: (.scaling_status | map(select(.complete)) | length)
}' demo/live-results.json
```

Then run the full follow-up:

```bash
make verify
```

This regenerates the demo and viewer, validates the bound inputs and ledgers,
and runs the complete test suite. Exact integrated-tree and no-untracked-input
clone receipts are in [`verification_receipt.md`](verification_receipt.md).
The browser boundary above remains unchanged.
