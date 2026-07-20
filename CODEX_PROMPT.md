# Mission: the exhibit is new knowledge, governed well

You are working on **Epistemic PRs** (this repository, branch `codex/continue-impl`).

Round 2 earned a real result: on the controlled study, full-context EPR caught S3 3/3
and S2 1/3 while both reduced-context arms caught nothing, and S1 stayed null. That
evidence is honest and it stays. But the submission now reads as an experiment report
about constructed fixtures. A judge who opens it meets matrices, ledgers, and
quarantines before they ever meet the thing itself: **a living knowledge base changing
under governance**. The constructed scenarios were the mechanism check, not the product.

This round re-centers the whole submission on the product. The judge experience to
build, in order:

1. **Meet the tool** — README says what an Epistemic PR is in one screen.
2. **Meet a real change** — a genuinely new source enters the LHC wiki live through
   `epr new`, reviewed with the KB's memory, decided by the human owner, merged.
   Not seeded, not scripted, outcome unknown in advance.
3. **Browse the knowledge** — the viewer is organized around the KBs themselves.
4. **Try it** — the demo runs in one command, and there is a real "use it on your
   own knowledge base" path that works outside this repo.
5. **Then the evidence** — the controlled study appears as supporting material with
   its existing honest boundaries, not as the headline.

Read `SPEC.md` and `README.md` first; they remain the contract for tone and honesty.
Kill criteria in SPEC §9 stay in force.

## Ground rules — unchanged in spirit, trimmed to essentials

1. **No prose without an artifact.** Every empirical sentence in README/SPEC/report
   binds to a committed file. Regenerate `docs/claims_audit.md` before you finish.
2. **Live means live.** Nothing labeled live contains `"runner": "fake"`. Goldens
   stay for the zero-key replay, labeled as designed examples.
3. **No precommitted results.** Report whatever happens; a tie, a null, or a clean
   merge is a publishable outcome. No run is discarded.
4. **No fabricated grounding.** Byte-verbatim quotes against pinned bytes, real
   retrieval or a logged skip with a reason. Never substitute memory for retrieval.
5. **No fabricated decisions.** The owner will run `epr decide` themselves. You
   prepare; you never decide.
6. **Evidence moves, it never vanishes.** This round relocates bulk evidence to an
   archive branch by explicit owner decision (below). Ledgers and quarantines stay
   on main. Nothing is rewritten to look cleaner than it was.
7. **Workers stay tool-less.** The payload is the record.

## Decisions already made by the owner — do not relitigate

- The highlight is new knowledge entering a KB; S1/S2/S3 are demoted to supporting
  evidence and retained honestly.
- The answer to "how does epr attach to my KB": an installable CLI + a documented
  KB convention + git-native records inside the user's own repo. Not a submodule.
- `demo/live/v2` raw bulk moves to an `evidence/live-raw` archive branch; finals,
  summaries, clean-control, ledger, and quarantine stay on main.
- License is MIT.
- The owner will do the decide sitting for the flagship example.

## Outcome 1 — The hook: epr works on a KB that isn't ours

Today `epr init` copies a bundled fixture into a hardcoded `./work/kb`, overwrites
`coverage.yaml`, and the CLI only functions from this repo's root. Fix the adoption
story:

- `epr init` run inside an existing KB repo adopts it: validate the
  `claims/ sources/ topics/` layout, create `.epistemic/`, write `coverage.yaml`
  only if missing, never re-init git on an existing repo, copy nothing. The
  demo-fixture scaffold moves behind an explicit demo path (flag or `make seed`).
- Remove the cwd assumptions: stage prompts ship as package data; fixture and
  golden paths are demo-only concerns. The declared console script should work
  installed (`uvx` / `pipx`) from any directory.
- Write one short KB-contract doc: the directory layout, the frontmatter fields,
  what epr writes (`.epistemic/`, `issues/`, `sources/raw/`), what it never touches.
- Split the README: "Run the demo" and "Use it on your knowledge base" are two
  clearly separate paths.

**Acceptance:** a stranger test. In a scratch directory, hand-author a minimal KB
(a few claims/sources/topics), run `epr init` then `epr challenge <claim>` end to
end, with zero references to this repo's fixtures. The contract doc is the only
thing the stranger needed to read. You own the CLI ergonomics — keep the diff small
and the interface obvious.

## Outcome 2 — The flagship: a real addition to the LHC wiki

Choose a genuinely new source that is relevant to the LHC safety KB and not in it.
You pick it — record the choice and your rationale **before** running the review.
Then run `epr new` live (codex runner, thorough) and let the review find whatever
it finds.

- Commit the branch, the packet, full provenance, and a short adjudication note
  containing the exact `epr decide` command for the owner.
- If the review finds nothing alarming, that is still the exhibit: a clean merge
  under governance is the honest product story. Do not go fishing for drama and do
  not re-roll sources hunting for a catch — the pre-registered source choice is the
  discipline.
- After the owner's decision lands, wire the merged change + decision record in as
  the lead exhibit everywhere (viewer, README, report). If sequencing means the
  decision hasn't happened yet, the surfaces must present "awaiting human decision"
  honestly — that state is itself a demonstration of the authority boundary.
- Optional, same rules: one door-2 `epr challenge` on an existing LHC claim.

**Acceptance:** packet committed with provenance and rationale; adjudication note
exists; no seeding anywhere; the lead exhibit (or its honest awaiting-decision
state) is what a first-time visitor meets.

## Outcome 3 — Viewer: knowledge first, GitHub-register quiet

Reorganize the viewer around the knowledge bases. The linear case register from
round 2 is good — keep it. What's missing is everything around it:

- **Home**: the flagship worked example leads; three KB cards (Attention, LHC,
  Eggs) with a one-line description and claim/source/topic counts; a quiet link to
  the controlled study.
- **KB page**: what this KB is and where it came from (origin disclosures stay);
  browsable claims, sources, and topics; that KB's PR register as quiet list rows
  with disposition chips; issues if any exist.
- **Case page**: keep the current linear flow (change → evidence → concerns →
  suggestion → decision bar, one collapsed Details).
- **Study page**: S1/S2/S3, the boundary prose, effort observations, and the
  attempt audit trail all live here — off the landing.
- Finish the half-done work: labels and case purposes come from the manifest once
  (delete the hardcoded `casePurpose()` map and duplicate study-card titles); fix
  casing in the data and delete the runtime `sentence()` normalizer; resolve the
  "Placeholder / Unclassified" labels or make them honest one-liners.
- Preserve untouched: `_safe_json` escaping, `textContent`-only DOM, the locator
  allow-list, packet-hash verification, source/entity drawers, the decision bar.

**Acceptance:** a first-time reader lands on the flagship, can browse each KB's
knowledge, and answers "what changed / on what evidence / what's the concern /
what's suggested" in ≤60s per case. One naming and casing system. Desktop and
390 px clean with zero console errors — and **earn browser acceptance this time**:
if `file://` is still policy-blocked, serve `dist/` over local HTTP and test that.
If it is genuinely blocked again, record the attempt honestly; the owner's agent
will run the browser pass. Design details are yours; simplicity and elegance
outrank feature count.

## Outcome 4 — The report and README say what the thing is

Rewrite `docs/judge_report.md` to lead with the flagship and the properties a
reader can check by running the code: provenance binding, memory-in-review, human
authority, compounding records, bounded effort semantics, and the adoption path —
each with a "run this to see it" hook. The controlled study becomes one supporting
section that keeps its exact boundaries (narrow fixed-scenario contrast; W2 is
review-structure evidence, not memory evidence; the effort cells are observations,
not a curve). The next-tests section stays.

README mirrors the same order: what it is → run the demo → use it on your KB →
evidence summary → verification. SPEC §7/§8 get this round's decisions; kill
criteria untouched. Regenerate `docs/claims_audit.md`.

## Outcome 5 — A tree a judge can trust at a glance

- **Archive:** create `evidence/live-raw` from the current tip, then remove the
  `demo/live/v2` raw bulk (stdout/stderr/artifacts/inputs) from main going forward
  — an ordinary commit, no history rewriting. Keep on main whatever the publisher
  replay actually needs (finals, summaries, clean-control, ledgers, quarantine).
  The ledger records the archive branch name and commit. `make verify` stays green.
- **Delete from the tip:** `docs/implementation_plan.md`, the LessWrong `.html`,
  both `.docx` files, `demo/live-recovery-retry-plan.json`, the empty `.codex/`
  directory. Once real browser acceptance passes, consolidate the four
  `w1-browser-blocked-*.json` receipts into the passing receipt's history note.
- **Keep:** quarantine / adjudication / study-plan JSONs (they are evidence),
  `demo/source-captures/`, `demo/lhc-kb/`, and anything a test or ledger binds.
- Add `LICENSE` (MIT, owner's copyright). Report the clone-size delta in your
  final report.
- Anything else that looks off-path: delete it if nothing binds it, and list every
  deletion in your final report.

## Verification — you are not done until all of these hold

1. `make verify` green; fresh no-local clone → `uv sync && make verify` green.
2. The Outcome-1 stranger test passes on a scratch KB.
3. `docs/claims_audit.md` regenerated; no orphan claims; no doc references a
   deleted path.
4. `demo/live` on main shows only additions plus the decided archive moves; ledger
   hashes still verify.
5. Browser acceptance receipt contains real booleans, not another blocked record.
6. Adversarial self-read of the baked viewer and README as a skeptical judge with
   three minutes. Fix the prose or build the artifact.

## Working style

Work Outcome 1 → 2 (prepare) → 3 → 4 → 5, interleaving where natural — Outcome 2's
artifacts feed 3 and 4, and the owner's decide sitting can happen any time after 2
is prepared. You own the how; these outcomes own the what. If anything here
conflicts with what you find in the repo, stop and record the conflict in your
final report instead of silently choosing. Commit in coherent units with honest
messages; do not rewrite history. Use subagents where independent scrutiny helps
(adversarial reader over viewer/README, the claims audit) — the value is
independent eyes, not headcount.

When unsure whether something is on-path, ask: does it help a judge meet the tool,
the knowledge, or the evidence — in that order? Finish with a report: what shipped
per outcome, what the flagship review actually found, every deletion and deferral
with reasons, and the exact commands a judge should run first.
