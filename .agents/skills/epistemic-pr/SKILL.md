---
name: epistemic-pr
description: Use in this repository to review new evidence, challenge a KB entity, replay a demo scenario, or audit an earlier Epistemic PR through the epr CLI. Do not use it to edit KB files or make merge decisions directly.
---

# Epistemic PR workflow

Run commands from the repository root. Let the CLI apply semantic deltas; never
edit `work/kb` files or packet JSON by hand.

1. If `work/kb` does not exist, run `uv run epr init`. Never add `--force`
   unless the user explicitly asks to replace the existing working KB.
2. Choose one entry point:
   - New evidence: `uv run epr new <ref> -m "<question>" --runner codex --effort focused`
   - Challenge: `uv run epr challenge <claim/source/topic/path> -m "<concern>" --runner codex --effort focused`
   - Audit: `uv run epr audit <merged-pr-id> --runner codex --effort thorough`
   - Offline demo: `uv run epr run <scenario> --runner fake`
3. Use `--effort thorough` when the user asks for corroboration or adversarial
   review; use `adversarial` only when they explicitly want the larger audit.
4. Report the packet path, semantic changes, hard failures, model concerns,
   bounded impact, open questions, and suggested disposition.
5. Treat the suggested disposition as advice. Never run `epr decide` unless the
   human explicitly chooses merge, narrow, request changes, or open issue.

The CLI loads the canonical stage contracts from `prompts/`; do not restate or
fork those prompts in this skill.
