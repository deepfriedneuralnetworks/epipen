# The KB contract

This is everything epr assumes about a knowledge base, and everything it will
ever write into one. If your repository matches this page, `epr init` adopts
it in place — no copying, no submodule, no framework.

## Layout

```
your-kb/
  claims/<slug>.md            one claim per file
  sources/<sanitized-id>.md   one source per file
  topics/<category>/<node>.md topic notes (id = path without .md)
  coverage.yaml               review contract (created if missing)
  taxonomy.yaml               optional, yours; epr never touches it
```

Every entity is markdown with YAML frontmatter. Links between entities come
from the frontmatter fields below plus `[[claim:<id>]]` / `[[source:<id>]]` /
`[[topic:<id>]]` wikilinks anywhere in a body.

## Frontmatter

**Claim** (`claims/<slug>.md`, id = `id:` field or the filename):

```yaml
id: coffee-improves-focus
statement: Moderate coffee intake improves short-term focus.
topic: general/habits
status: emerging        # established | contested | open | refuted | emerging | superseded
tags: [nutrition]
evidence:
  - source: url:example-review
    stance: supports    # supports | contradicts | qualifies | mentions
    quote: "Caffeine improved sustained-attention scores."
resolution: {state: open, summary: '', open_questions: [], would_resolve: ''}
related: []             # other claim ids
```

**Source** (`sources/<sanitized-id>.md`; ids are namespaced —
`arxiv:2307.08691`, `url:<slug>`, `file:<name>` — with `:` and `/` becoming
`-` in the filename):

```yaml
id: url:example-review
type: web
title: Example caffeine review
reliability: anecdotal  # ranked weakest to strongest, see below
```

`reliability` is ranked: `anecdotal` · `blog` · `vendor` · `model-card` ·
`preprint` · `institutional` · `institutional-review` · `peer-reviewed`. The
two institutional tiers name expert-committee documents — a scientific advisory,
a laboratory safety review — which are stronger than an unreviewed preprint but
are syntheses rather than independently refereed results. Only the relative
order matters: it is used solely by the coverage check, to decide whether a
claim's supporting evidence clears the floor its status demands. A value outside
this list is scored as the weakest tier, so keep to the vocabulary.

**Topic** (`topics/<category>/<node>.md`): optional `key_claims:` and
`sources:` lists; the id is the path, e.g. `general/habits`.

`coverage.yaml` states the review contract the checks enforce — e.g. "a claim
with `status=established` needs ≥2 supporting sources at `peer-reviewed` or
better." Adoption writes a minimal default only when the file is absent.

## What epr writes

- `.epistemic/packets/<pr_id>.json` — the immutable review packet per PR
- `.epistemic/decisions/<pr_id>.json` — the human decision record
- `.epistemic/runs/` — raw run transcripts, gitignored at adoption
- `issues/<id>.md` — epistemic debt opened by a decision, greppable markdown
- `sources/raw/<id>.txt` + `<id>.provenance.json` — pinned source bytes with
  SHA-256, so quotes verify against what was actually retrieved
- `claims/` and `sources/` files — only through reviewed deltas on an
  `epr/<pr_id>` branch. Models propose semantic deltas; epr applies them
  deterministically. A model never free-edits your markdown.

## What epr never touches

Your topics, `taxonomy.yaml`, an existing `coverage.yaml`, your git history,
and anything outside the surfaces above. Adoption adds files; it rewrites
nothing.

## The git model

The KB is a git repository (cleanest as its own repo; `epr init` creates one
only if none exists, and never re-inits). Each Epistemic PR is a branch
`epr/<pr_id>`. `epr decide merge` is a human act: a `--no-ff` merge bound to
the packet's hash. `git log --first-parent`, the packets, and the decision
records are the complete audit trail — there is no database.

## Adopt it

```bash
cd your-kb
epr init                         # validates layout, adds the surfaces above
epr challenge <claim-id> -m "why do we believe this?"
epr new <url|arxiv|file> -m "should this change what we hold?"
epr decide <pr_id> merge|narrow|request_changes|open_issue
```

`epr` is installable (`uvx --from <wheel-or-repo> epr`, or `pipx install`) and
runs from any directory via `--kb <path>` or `$EPR_KB`.
