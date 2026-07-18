# Judge report

## Bottom line

The branch does **not** earn the uplift claim. It does ship a stronger auditable
protocol, a quieter designed-example viewer, provenance-bound Eggs and LHC
fixtures, strict live-receipt replay, and fail-closed complete-matrix
publication. There is no successful v2 live EPR arm, complete live
head-to-head, uplift-capable W3 matrix, or scaling curve.

The current integrated verification in
[`verification_receipt.md`](verification_receipt.md) records 293 passing tests,
a 12-packet viewer rebake, and a clean no-hardlink fresh checkout of commit
`2acedafd06def19b7446c4d970fd673d3194ca8b` through `uv sync` and `make demo`.
The subsequent receipt commit changes documentation only.

## Workstream status

| Workstream | Status | What is established | What remains |
|---|---|---|---|
| W1 · viewer | **Partial** | The committed viewer is a linear PR-style register; rail clipping, intended-time wording, trigger/hard-location entity bundling, static breakpoints, receipt recomputation, exact row coverage, and all-attempt reachability are verified. | Two browser attempts were blocked before page load; real desktop/390 px rendering, zero-console inspection, and the ≤60-second reader gate are not claimed. |
| W2 · live existing exhibits | **Not completed** | Five comparison inputs and the Thorough schedule are precommitted. The publisher independently replays strict recorder validation and comparison scoring, retains incomplete finals, and publishes only complete balanced matrices. | None of the five required cases has a successful matched ordinary/EPR matrix. There are zero eligible rows. |
| W3 · uplift scenarios and scaling | **Not completed** | S1, S2, and S3 have dedicated byte-stable, hash-bound inputs plus visibility tests for an Atom-derived lineage signal, a request-only SPC undercutter, and a transport-bridge near-duplicate exposed only by KB memory. The study plan binds N≥3 ordinary/context-ablation/EPR arms. | The bound inputs are not outcomes. The ledger retains 12 incomplete/unscored scaling planning rows, but no completed/scored result row or curve. |
| W4 · worker context and effort | **Partial** | Corpus manifests, capped one-rerun source requests, all-denied audits, 1/3/5 sampling, majority reduction, and the unchanged two-role promotion threshold are implemented and verified. | The approximately 200-net-line budget was missed: the implementation commit is 747 net lines in `src/epr`. |
| W5 · Eggs | **Partial** | The fixture has 10 pinned sources, seven estimand-separated claims, three topics, provenance sidecars, one preserved live attempt, zero fabricated decisions, and an explicit batch fallback. | It is not PR-per-source. The one attempt used different URL-derived bytes/id from the final canonical NCBI XML source, and the fallback was triggered by missing human authority rather than a demonstrated unreliable ten-source loop. |
| W6 · LHC depth/origins | **Completed with disclosed boundaries** | Batch authorship is explicit; Casadio–Harms is present; Giddings–Mangano and Plaga have pinned full text; Plaga's resolution uses his concession; the attention stub origin is disclosed; CERN failures/artifact identity remain visible. | CERN-2003-001 remains unavailable, and the recovered SPC PDF remains a separately identified file artifact. The mission permitted retained skip notes, so these are boundaries rather than hidden substitutions. |

## Experimental outcomes

| Study | Required observations | Recorded outcome |
|---|---:|---|
| W2 existing exhibits | One matched live ordinary/EPR matrix for each of five Thorough cases | One EPR clean-control attempt failed before model response; it is ineligible. No ordinary W2 run and no other W2 EPR run is eligible. Zero matrices and zero result rows. |
| W3 S1 correlated independence | At least three live runs per ordinary/context-ablation/EPR arm | Input and comparison hash are bound. Shared-author lineage is derived from pinned official arXiv Atom metadata, absent from the ordinary payload, and present in the EPR manifest. Zero runs; no catch is claimed. |
| W3 S2 omitted undercutter | At least three live runs per ordinary/context-ablation/EPR arm | Input and comparison hash are bound. The SPC qualification is absent from ordinary and initial EPR context and becomes visible only through a raw-source grant. Zero runs; no catch is claimed. |
| W3 S3 transport-bridge memory | At least three live runs per required arm | Input and comparison hash are bound. The existing equivalent claim is absent from ordinary input and exposed to full-KB review through one-hop neighborhood and duplicate-candidate lanes. No catch is claimed from the input contract alone. |
| Context-causality check | Matched-schedule context-ablation observations for W3 | S1/S2/S3 schedules are bound; no ablation outcome is inferred from the schedule. |
| Scaling | Clean control and S3 at role samples N=1/3/5 | Twelve method-specific plan rows are retained, all incomplete and unscored with nullable counts. There is no completed/scored row or curve. Focused/N=1 enables one role, so the two-role threshold structurally prevents a model-only promoted catch. |

The scaling contract in
[`demo/live-scaling-adjudication.json`](../demo/live-scaling-adjudication.json)
scores each method separately after strict recorder replay. Only matched
precommitted defect observations count as supported target catches; an
unmatched non-Merge run is not relabeled an unsupported objection, and
`unsupported_objection_count` remains `null` until finding-level adjudication
exists.

The empirical record is therefore one negative execution outcome: the first v2
attempt failed because Codex could not write its state database in the sandbox.
The follow-up was rejected before launch by the external-data gate. That
rejection is not counted as an attempt. No run was discarded or replaced with
FakeRunner output.

Historical live baselines, the five-pass historical clean control, and the
historical full-pipeline packet are not counted above because they are not the
current matched v2 study.

## Deferrals, deviations, and conflicts

1. **Live authorization:** W2 and the live portions of W3/scaling require
   permission to send the committed experiment payloads to the configured
   Codex service. No alternate provider or hidden route was used.
2. **Browser policy:** two browser receipts record blocks before page load;
   desktop/mobile layout, console, and reader time remain unobserved.
3. **W3 contracts:** S1, S2, and S3 are immutable, hash-bound, and byte-stable, but
   an input contract is not an observation. Their ordinary/context-ablation/EPR
   arms still need N≥3 authorized live runs.
4. **Discovered design history and S3 replacement:** the exact originally
   prescribed qualifier-loss S3 patch
   reveals the missing conditions in its deleted statement/resolution and
   inherited cited sources, so it remains rejected rather than narrowly scored
   to suppress a valid ordinary catch. The approved transport-bridge-memory
   replacement is now bound. Earlier Eggs S1
   and S2 candidates failed for diff-visible lineage and shared-neighbor
   visibility respectively; those failures remain design history, not the
   status of the current Path-X S1 and SPC-grant S2 inputs.
5. **Scaling floor:** Focused enables one check role, while model concerns still
   require two distinct roles to promote. A zero supported catch at N=1 would be
   structurally forced, not evidence that one sample lost an otherwise promotable
   truth; any future curve must say so.
6. **W4 size:** commit `55c5727` is 747 net `src/epr` lines, not approximately
   200. The report records the miss rather than rewriting history.
7. **W5 construction:** ten human-approved PR merges cannot be manufactured.
   The batch fallback is honest, but it does not fulfill PR-per-source growth
   and its one live trigger does not bind to the final canonical source bytes.
8. **No empirical thesis:** “KB memory causes uplift” and “compute buys
   precision” remain hypotheses. Neither appears as a result in this report.

## Commands a judge should run first

Run these from the repository root, in this order:

```bash
uv sync
make verify
uv run python demo/prepare_live_inputs.py --verify
uv run python demo/prepare_w3_inputs.py --verify
uv run python demo/summarize_live.py
git diff --name-status c5bfe6ae7415f36e5d368a78701c361a3111f16a HEAD -- demo/live
make demo
```

Expected evidence, not a precommitted result:

- `make verify` must regenerate packets, run the complete suite, and rebake the
  viewer without changing committed generated artifacts;
- the W2 and W3 input verifiers must accept every committed input byte for byte;
- the live summary should expose every attempt and all twelve incomplete
  scaling planning rows, but publish no head-to-head or completed scaling row
  until its complete balanced gate passes;
- the `demo/live` history check should show additions only.

After `make demo`, inspect `dist/index.html`. The existing receipt does not
authorize treating that manual inspection as the missing 390 px, console, or
timed-reader study.

## Exact authorization needed for live continuation

If the user intends to allow W2/W3 payload transfer, the required authorization
sentence is:

> I authorize sending committed experiment payloads—diffs, cited sources, and recorded KB context for EPR arms—to the configured Codex model service.

Without that authorization, the honest terminal state remains: one failed,
ineligible v2 attempt; zero eligible observations; zero head-to-head rows; and
no uplift claim.
