# Eggs door-2 adjudication note — awaiting the owner's decision

**PR:** `challenge-moderate-egg-intake-not-linked-to-over` on the standalone
Eggs & cholesterol KB (`work/flagship/eggs-kb`, baseline `ec329b6e`, branch
head `96101439`).

**What happened.** A pre-registered challenge
([eggs-challenge-preregistration.json](../flagship/eggs-challenge-preregistration.json))
questioned whether `moderate-egg-intake-not-linked-to-overall-cvd-in-prospective-synthesis`
deserves `established` status, given that observational nulls are exposed to
residual confounding and healthy-user effects. No new source; door 2 only.

**What the review found — and why it is the more interesting outcome.**

The challenge as framed was **not substantiated**. The claim describes what
prospective-cohort syntheses reported; it does not assert a causal protective
effect or proof of absence, and it already scopes itself to moderate intake,
overall CVD, and general populations while retaining geographic and subgroup
limits. Residual confounding does not undercut a correctly-scoped descriptive
statement.

But the review's own checks raised a *different*, real defect: the two
syntheses supporting the `established` status are **not independent** — the
2020 updated meta-analysis incorporates and cites the earlier cohort
literature, including the 2013 synthesis. One reviewer raised this against the
claim; two independently raised it against the no-change justification itself.
That is precisely what the coverage contract's independence requirement
exists to catch, so the deterministic suggestion ladder lands on **NARROW**
rather than a clean no-change.

A wrong question produced a right correction, and the packet records both.

**Your sitting.** Read `demo/eggs-challenge/packet.json` (or the case in the
viewer), then from the repo root:

```bash
uv run epr --kb work/flagship/eggs-kb decide \
  challenge-moderate-egg-intake-not-linked-to-over narrow \
  --by "<your name>" -m "<your rationale>"
```

`merge`, `narrow`, `request_changes`, and `open_issue` are all available; the
suggestion is not a decision. If `work/` has been cleaned, restore the KB with
`git clone demo/eggs-challenge/eggs-kb.bundle work/flagship/eggs-kb`.

**Honesty notes.** `branch.diff` is empty by design — a challenge ending in
`no_change` proposes no file edits, so the packet and its recorded concerns
are the entire product. The codex CLI reports no token usage, so `usage`
stays null rather than being estimated.
