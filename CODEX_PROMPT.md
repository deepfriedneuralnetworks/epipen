# Mission: complete the case set, and make the knowledge worth reading

You are working on **Epistemic PRs** (this repository, branch `codex/continue-impl`).

The tool works. Two live, pre-registered reviews have run end to end, adoption
works on a stranger's knowledge base, and the evidence ledger is honest. What
is thin now is **the knowledge itself**.

The competition is built on three cases: **COVID origins, black holes (LHC),
and eggs**. We have knowledge bases for two of them, and both are small — six
and seven claims. We have nothing at all for COVID, which is the case the brief
describes at greatest length and treats as the richest available record of a
real epistemic dispute.

Your job this round is knowledge, not plumbing. Build the COVID knowledge base
and grow the other two, to a standard where a judge who opens one learns
something they could not have got faster by reading the sources themselves.

## Read these before you design anything

1. **The competition brief**, in full:
   `https://www.lesswrong.com/posts/frizRHnA6AZpJSDqw/lab-leaks-black-holes-and-eggs-epistemic-case-study`
   — especially the COVID section and its list of starting material.
2. **The judging criteria** (linked from the brief). Seven dimensions; the ones
   your work moves most are epistemic uplift, generalizability, adversarial
   robustness, and insight contribution. Read what they actually reward.
3. `docs/kb_contract.md` — the on-disk contract you must satisfy.
4. `README.md` and `docs/judge_report.md` — what we claim and how we talk.
5. `SPEC.md` §9 kill criteria — still in force.

Do not skim the brief. The quality bar for this round is set by it, and a
knowledge base that merely summarises sources will not clear it.

## The hard constraint: `fixtures/` is frozen

Every directory under `fixtures/` is hash-bound into recorded live evidence. A
`sha256-tree-v2` hash over **every file** in each fixture is committed into
`demo/experiment-inputs/*/v1/comparison.json` and replicated across dozens of
receipts in `demo/live/v2/`. `tests/test_live_inputs.py` recomputes those
hashes and byte-compares a full rebuild.

**Editing anything under `fixtures/` — including adding a file, including
fixing a typo — invalidates the recorded 91-attempt study.** This is not a
style preference. It is the guarantee that makes our published results
checkable.

So knowledge lives somewhere new:

- `fixtures/` — frozen experiment inputs. Read them. Never write them.
- **`kbs/`** — new top level, the **living** knowledge bases. `kbs/covid-origins/`,
  `kbs/lhc-safety/`, `kbs/eggs/`. Seed the latter two by *copying* the
  corresponding fixture (copying does not alter the original), then grow them
  there.

Each `kbs/<name>/` conforms to `docs/kb_contract.md`: `claims/`, `sources/`,
`topics/`, `coverage.yaml`, plus the construction records described below.

## Ground rules — unchanged, and they bind knowledge work too

1. **Real retrieval only.** Every source is actually fetched, its bytes pinned
   under `sources/raw/<stem>.txt` with a `<stem>.provenance.json` sidecar
   recording `source_id`, `ref` (the full URL), `retrieved_at`, and a `sha256`
   that matches the bytes.
2. **Byte-verbatim quotes.** Every `evidence[].quote` must occur as an exact
   substring of that source's pinned raw text. Not paraphrased, not
   normalised, not reflowed. If you cannot quote it, you did not read it.
3. **Failures are recorded, never hidden.** Anything paywalled, bot-blocked, or
   otherwise unretrievable goes into the discovery ledger as `skipped` with the
   attempt text preserved. `demo/lhc-kb/source_ledger.json` does exactly this
   for two CERN endpoints that returned an anti-bot challenge — match that
   standard.
4. **No fabricated grounding and no invented identifiers.** A `doi`, `pmid`, or
   `pmcid` may appear on a source record only if that exact string occurs in
   the retrieved bytes.
5. **No fabricated human decisions.** These knowledge bases are authored, not
   reviewed. No `DecisionRecord`, no `.epistemic/decisions/` entries, no claim
   that anything was merged under the protocol. The origin receipt must say
   `"through_epistemic_pr_protocol": false`.
6. **Disagreement is preserved, not averaged.** Where sources conflict, the
   conflict is the knowledge. Record it in the claim's `resolution` block and
   in opposing `evidence[].stance` values. Never split the difference into a
   bland middle claim.

## Outcome 1 — `kbs/covid-origins/`, and it must be the good one

Build the COVID origins knowledge base from the starting material the brief
names: Scott Alexander's writeup of the Rootclaim/Miller debate, Judge Will's
decision, Judge Eric's decision, Michael Weissman's Bayesian analysis,
Rootclaim's response, and the debate sessions.

**What to capture is not "what happened."** A chronology of the debate would be
worthless — that already exists and is better written. What does not exist in
navigable form, and what the brief explicitly asks for, is **the structure of
the disagreement**:

- The competing hypotheses, stated precisely enough to be wrong.
- The **cruxes**: the specific sub-questions where a change of view actually
  moves the conclusion. The market-vs-lab geographic evidence, the furin
  cleavage site, early-case ascertainment bias, and the choice of priors are
  candidates — you decide, from the sources.
- **Which evidence is load-bearing and which is rhetorical.** The judging
  criteria ask for exactly this: "which pieces are actually driving the
  conclusion? Which claims and evidence are getting unearned weighting?" A
  claim carrying one dramatic anecdote and a claim carrying three independent
  analyses should not look alike in this knowledge base.
- **Why six independent Bayesian analyses of shared evidence spanned 23 orders
  of magnitude.** This is the most interesting fact in the whole case. It is
  almost never a disagreement about data; it is about priors, likelihood-ratio
  independence assumptions, and reference-class choice. If your knowledge base
  makes *that* legible, it earns its place.
- **What the judges' decisions actually turned on** — which is not the same as
  what the debaters argued about most.

`status: contested` should be doing real work throughout. So should
`resolution.open_questions` and `would_resolve` — for a live dispute, naming
what evidence *would* move a claim is more valuable than any current verdict.

Scale: substantial enough to be worth navigating. As a rough target, 20–30
claims across 5–8 topics with 15+ pinned sources — but coverage of the real
cruxes matters more than hitting a number, and a tight KB that nails the
disagreement structure beats a padded one.

### COVID retrieval works differently — plan for it

LHC and Eggs are indexed literature with clean identifiers (arXiv, PubMed/PMC).
COVID's material is web essays, judge decision documents, and video sessions.
`src/epr/ingest.py` handles URLs through its generic path, producing `url:<slug>`
ids where the slug is a lossy, dash-mangled derivative of the URL.

Two things this forces:

- **Every source record must carry an explicit `url:` frontmatter field** with
  the full canonical URL, and the provenance `ref` must be that URL, not a bare
  id. Slug reversal is lossy and must never be used to reconstruct a link — a
  source the reader cannot click through to is a dead end, and the viewer
  renders these links directly.
- **Video sessions cannot be cited as if their text had been read.** If a real
  transcript is retrievable, ingest it and say so. Otherwise record the session
  in the ledger as `skipped` with the reason. Never quote a video you did not
  transcribe.

## Outcome 2 — grow `kbs/lhc-safety/` and `kbs/eggs/`

Seed each from its frozen fixture, then grow it roughly threefold along the
same discipline that produced the original.

For LHC, `demo/lhc-kb/DISCOVERY.md` records the method to continue:
crux-first discovery, with explicit rejection criteria — it deliberately
rejected press pages, FAQs, and a proposed twenty-source expansion as "surface
area without clarifying this crux." Keep that standard. The existing six claims
separate natural exposure from transport, capture, and accretion; extend the
chain rather than restating it, and go after the parts the safety argument
actually leans on hardest.

For Eggs, the estimand separation is the spine: LDL-C, incident cardiovascular
disease, and mortality are different questions and must stay different claims.
Grow along real axes — effect modification by population, dose-response,
study-design dependence, the biomarker-to-outcome inferential gap.

Do not contradict or silently rewrite what is already there. If you believe an
existing claim is wrong, add a claim that says so with evidence, set the
statuses honestly, and note it in the KB's README. That is what the tool is
for.

## Outcome 3 — make each knowledge base enterable

For every KB, including the two you grow:

- **`README.md`** — what this knowledge base covers, what it deliberately does
  not, and how to read it.
- **A "start here" tour**: 2–3 named entry-point claims, recorded as
  `start_here: [<claim-id>, ...]` in the KB's origin receipt. The brief asks
  submissions to designate representative slices that fit a judge's reading
  budget; this is that. Choose the claims that best teach the shape of the
  case, not the most confident ones.
- **`discovery-ledger.json`** — model it on `fixtures/eggs-wiki/discovery-ledger.json`
  (`schema_version`, `created_on`, `scope`, `raw_root`, `provenance`, and a
  `sources` array whose rows carry `id`, `title`, `canonical_url`,
  `retrieval_ref`, `identifiers`, `status`, `ingest_scope`, `reliability`,
  `role`, `raw_path`, `provenance_path`, `source_path`, `raw_sha256`).
- **`kbs/<name>.origin.json`** — same shape as `fixtures/eggs-wiki.origin.json`:
  `counts` that reconcile arithmetically with what is on disk, and a
  `knowledge_layer_authorship` block with an honest `method`,
  `through_epistemic_pr_protocol: false`, `scope`, and a plain-language
  `disclosure` of exactly how the knowledge was authored.
- **`CONTRIBUTING.md`** — the authoring rules specific to that KB, in the style
  of `fixtures/eggs-wiki/CONTRIBUTING.md`.

The best existing ingest pattern is
`fixtures/eggs-wiki/construction-attempts/ingest_sources.py`: one-shot, refuses
to overwrite a raw payload or provenance sidecar, and assigns a stable source
id only *after* confirming the requested identifier appears in the retrieved
text. Reuse that shape; keep your ingest script under
`kbs/<name>/construction-attempts/`.

## What you are not doing

- Not running the review pipeline. No `epr new`, no `epr challenge`, no
  packets. The live governance demonstrations are ours to run and the owner's
  to decide.
- Not touching `fixtures/`, `demo/live/`, `demo/experiment-inputs/`, or any
  recorded evidence.
- Not touching the viewer, the report, or the README at the repository root —
  those are being rebuilt in parallel and will conflict.
- Not creating git repositories or `.epistemic/` directories inside the KBs.

## Acceptance — these are checkable, and they will be checked

For every knowledge base you deliver:

1. `epr` parses it with **zero parse failures**, and **every entity link
   resolves** — no claim pointing at a topic or source that does not exist.
2. **Every evidence quote is a byte-verbatim substring** of the bound raw text,
   and its source is present in the ledger with status `ingested`.
3. **Every `sources/raw/*.txt` has a `.provenance.json` sidecar** whose
   `sha256` matches the bytes and whose `source_id`, `ref`, and `retrieved_at`
   are non-empty.
4. Any `doi` / `pmid` / `pmcid` on a source **appears literally in that
   source's retrieved bytes**.
5. **Origin-receipt counts reconcile** with the files on disk.
6. Every source record has a working `url`.
7. `git status` shows **no modification under `fixtures/`**, and
   `uv run --extra dev pytest -q tests/test_live_inputs.py
   tests/test_fixture_provenance.py` still passes. Run this before you finish.
   (`test_fixture_provenance.py` asserts a global raw-file count that our new
   KBs will change if you place anything under `fixtures/` — another reason not
   to.)

Write your own `tests/test_covid_kb.py` modelled on
`tests/test_eggs_fixture.py`, asserting the invariants above against
`kbs/covid-origins/`. If a KB cannot pass its own test, it is not done.

## Working style

Outcome 1 is the one that matters; if you run short, deliver a superb COVID
knowledge base and less growth on the other two. Commit in coherent units with
honest messages. Do not rewrite history.

If anything here conflicts with what you find in the repository, stop and
record the conflict in your final report rather than silently choosing.

Finish with a report covering: what each KB now contains and why those claims;
which cruxes you identified for COVID and what made you confident they are the
cruxes; every source you could not retrieve and why; anything you believe is
wrong or weak in the existing knowledge; and the exact commands to verify your
work.

One test of whether you have succeeded: a reader who knows the COVID debate
well should open your knowledge base and find at least one thing that is
structurally clearer than it was in their own head.
