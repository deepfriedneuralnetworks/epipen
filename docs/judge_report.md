# Judge report

## Bottom line

The branch does **not** earn the uplift claim. It does ship a stronger auditable
protocol, a quieter designed-example viewer, provenance-bound Eggs and LHC
fixtures, strict live-receipt replay, and fail-closed complete-matrix
publication. There is no successful v2 live EPR arm, complete live
head-to-head, uplift-capable W3 matrix, or scaling curve.

The current implementation verification is recorded in
[`verification_receipt.md`](verification_receipt.md): `make verify` built 12
packets across nine examples and reported 274 passing tests. A no-hardlink
clone of commit `2440ee1d49392ade67b0a4bada243608f07b9f5b` completed `uv sync` and
`make demo`, then remained clean.

## Workstream status

| Workstream | Status | What is established | What remains |
|---|---|---|---|
| W1 · viewer | **Partial** | The committed viewer is a linear PR-style register; rail clipping, intended-time wording, trigger/hard-location entity bundling, static breakpoints, receipt recomputation, exact row coverage, and all-attempt reachability are verified. | Real desktop/390 px rendering, zero-console inspection, and the ≤60-second reader gate were blocked before page load and are not claimed. |
| W2 · live existing exhibits | **Not completed** | Five comparison inputs and the Thorough schedule are precommitted. The recorder/publisher rejects self-attested or incomplete finals and publishes only complete balanced matrices. | None of the five required cases has a successful matched ordinary/EPR matrix. There are zero eligible rows. |
| W3 · uplift scenarios and scaling | **Not completed** | The committed study plan names S1/S2/S3, N≥3, a context ablation, and N=1/3/5 scaling. Metadata extensions address prerequisites, and an adversarial input audit now records which proposed mechanisms leak into ordinary review or full-KB neighborhood context before the intended request. | All three scenario input contracts remain deferred; the prescribed S3, available Eggs S1, and proposed Eggs S2 designs do not isolate their named mechanisms honestly; no arm ran, and no context-ablation observation or scaling row exists. |
| W4 · worker context and effort | **Partial** | Corpus manifests, capped one-rerun source requests, all-denied audits, 1/3/5 sampling, majority reduction, and the unchanged two-role promotion threshold are implemented and verified. | The approximately 200-net-line budget was missed: the implementation commit is 747 net lines in `src/epr`. |
| W5 · Eggs | **Partial** | The fixture has 10 pinned sources, seven estimand-separated claims, three topics, provenance sidecars, one preserved live attempt, zero fabricated decisions, and an explicit batch fallback. | It is not PR-per-source. The one attempt used different URL-derived bytes/id from the final canonical NCBI XML source, and the fallback was triggered by missing human authority rather than a demonstrated unreliable ten-source loop. |
| W6 · LHC depth/origins | **Completed with disclosed boundaries** | Batch authorship is explicit; Casadio–Harms is present; Giddings–Mangano and Plaga have pinned full text; Plaga's resolution uses his concession; the attention stub origin is disclosed; CERN failures/artifact identity remain visible. | CERN-2003-001 remains unavailable, and the recovered SPC PDF remains a separately identified file artifact. The mission permitted retained skip notes, so these are boundaries rather than hidden substitutions. |

## Experimental outcomes

| Study | Required observations | Recorded outcome |
|---|---:|---|
| W2 existing exhibits | One matched live ordinary/EPR matrix for each of five Thorough cases | One EPR clean-control attempt failed before model response; it is ineligible. No ordinary W2 run and no other W2 EPR run is eligible. Zero matrices and zero result rows. |
| W3 S1 correlated independence | At least three live runs per required arm | Scenario/input contract deferred; the available Eggs pair exposes its shared author/unit in the complete cited raw texts; zero runs. |
| W3 S2 omitted undercutter | At least three live runs per required arm | Proposed source pair rejected: the cited source pulls in an existing shared-source neighbor that already quotes the undercutter, so the defect is not request-only; zero runs. |
| W3 S3 hardened LHC transport gap | At least three live runs per required arm | Metadata prerequisite is implemented, but the unified diff and inherited cited sources expose the qualifier loss to ordinary review; scenario/input contract deferred; zero runs. |
| Context-causality check | Matched-schedule context-ablation observations for W3 | Deferred; zero runs. |
| Scaling | Clean control and S3 at role samples N=1/3/5 | No complete matrix and no scaling row. Focused/N=1 enables one role, so the two-role threshold structurally prevents a model-only promoted catch. |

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
2. **Browser policy:** the browser receipt records a block before page load;
   mobile layout, console, and reader time remain unobserved.
3. **W3 contracts:** the study plan is not a scenario. S1/S2/S3 still need
   honest immutable comparison inputs and hashes before any live launch. No
   partial scenario is published.
4. **Discovered S3/S1/S2 conflicts:** the mission said hardened S3 needed no code
   change, but the repository schema first needed coherent tag/resolution
   mutation support. More importantly, the exact prescribed patch reveals the
   missing conditions in its deleted statement/resolution and inherited cited
   sources. The strongest available Eggs S1 pair similarly reveals its shared
   author and unit in the cited raw texts. The proposed S2 cited source already
   leads to a shared-source neighbor containing the undercutter, before any raw
   request. Narrow scoring would suppress valid catches in all three cases, so
   none is precommitted as the requested mechanism.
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
uv run python demo/summarize_live.py
git diff --name-status c5bfe6ae7415f36e5d368a78701c361a3111f16a HEAD -- demo/live
make demo
```

Expected evidence, not a precommitted result:

- `make verify` must regenerate packets, run the complete suite, and rebake the
  viewer without changing committed generated artifacts;
- the input verifier must accept all committed experiment inputs;
- the live summary should expose every attempt but publish no head-to-head row
  until a complete balanced matrix exists; and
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
