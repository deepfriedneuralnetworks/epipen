"""Read and write the knowledge base (attention-wiki markdown format).

The KB is a directory of markdown files with YAML frontmatter:
  claims/<slug>.md, sources/<sanitized-id>.md, topics/<category>/<node>.md,
  issues/<id>.md, coverage.yaml, taxonomy.yaml.

This module owns the *deterministic* half of the pipeline's knowledge work:
parsing, applying semantic deltas to files (the model never free-edits
markdown), and computing the base/head-union link neighborhood that seeds the
impact scan. Rewriting frontmatter drops YAML comments — the KB's history
lives in git, not in comments.
"""

from __future__ import annotations

import io
import re
import subprocess
import tarfile
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Optional

import yaml

from .model import (
    ClaimDelta, ResolutionBeforeAfter, SourceDelta, TagsBeforeAfter,
)

WIKILINK = re.compile(r"\[\[(claim|source|topic):([^\]\s][^\]]*)\]\]")
FRONTMATTER = re.compile(r"\A---\n(.*?)\n---\n?", re.DOTALL)
RESOLUTION_KEY_ORDER = (
    "state", "summary", "open_questions", "would_resolve",
)


def sanitize_source_id(source_id: str) -> str:
    return source_id.replace(":", "-").replace("/", "-")


@dataclass
class Entity:
    kind: str                   # claim | source | topic
    id: str                     # claim slug, source namespaced id, topic category/node
    path: str                   # repo-relative
    front: dict
    body: str

    def links(self) -> set[tuple[str, str]]:
        """All outgoing references: frontmatter fields + body wikilinks."""
        out: set[tuple[str, str]] = set()
        f = self.front
        if self.kind == "claim":
            for ev in f.get("evidence") or []:
                if isinstance(ev, dict) and ev.get("source"):
                    out.add(("source", str(ev["source"])))
            for rel in f.get("related") or []:
                out.add(("claim", str(rel)))
            if f.get("topic"):
                out.add(("topic", str(f["topic"])))
        elif self.kind == "source":
            for c in f.get("claims_touched") or []:
                out.add(("claim", str(c)))
            for r in f.get("references_relevant") or []:
                out.add(("source", str(r)))
        elif self.kind == "topic":
            for c in f.get("key_claims") or []:
                out.add(("claim", str(c)))
            for s in f.get("sources") or []:
                out.add(("source", str(s)))
        for kind, ref in WIKILINK.findall(self.body):
            out.add((kind, ref.strip()))
        return out


@dataclass
class KB:
    root: Path
    entities: dict[tuple[str, str], Entity] = field(default_factory=dict)
    parse_failures: list[str] = field(default_factory=list)

    def get(self, kind: str, id: str) -> Optional[Entity]:
        return self.entities.get((kind, id))

    def claims(self) -> list[Entity]:
        return [e for e in self.entities.values() if e.kind == "claim"]

    def backlinks(self, kind: str, id: str) -> list[Entity]:
        return [e for e in self.entities.values() if (kind, id) in e.links()]


def parse_file(text: str) -> tuple[dict, str]:
    m = FRONTMATTER.match(text)
    if not m:
        return {}, text
    front = yaml.safe_load(m.group(1)) or {}
    if not isinstance(front, dict):
        raise ValueError("frontmatter is not a mapping")
    return front, text[m.end():]


def render_file(front: dict, body: str) -> str:
    fm = yaml.safe_dump(front, sort_keys=False, allow_unicode=True, width=88).rstrip()
    return f"---\n{fm}\n---\n\n{body.lstrip()}" if body.strip() else f"---\n{fm}\n---\n"


def load(root: Path | str) -> KB:
    root = Path(root)
    kb = KB(root=root)
    specs = [("claim", "claims"), ("source", "sources"), ("topic", "topics")]
    for kind, sub in specs:
        base = root / sub
        if not base.is_dir():
            continue
        for p in sorted(base.rglob("*.md")):
            rel = str(p.relative_to(root))
            try:
                text = p.read_text()
                if kind == "source" and not FRONTMATTER.match(text):
                    raise ValueError("source Markdown lacks YAML frontmatter")
                front, body = parse_file(text)
            except Exception:
                kb.parse_failures.append(rel)
                continue
            if kind == "claim":
                eid = str(front.get("id") or p.stem)
            elif kind == "source":
                eid = str(front.get("id") or p.stem)
            else:
                eid = str(p.relative_to(base).with_suffix(""))
            key = (kind, eid)
            if kind == "source" and key in kb.entities:
                kb.parse_failures.append(
                    f"{rel}: duplicate source id {eid} (also {kb.entities[key].path})")
                continue
            kb.entities[key] = Entity(kind, eid, rel, front, body)
    return kb


def load_at(root: Path | str, commit: str) -> KB:
    """Load the KB as it stood at a given commit (via git archive)."""
    proc = subprocess.run(["git", "-C", str(root), "archive", commit],
                          capture_output=True)
    if proc.returncode != 0:
        raise RuntimeError(f"git archive {commit}: {proc.stderr.decode()[:200]}")
    with tempfile.TemporaryDirectory() as td:
        with tarfile.open(fileobj=io.BytesIO(proc.stdout)) as tar:
            tar.extractall(td, filter="data")
        return load(td)


# --- applying semantic deltas -------------------------------------------------

def _contained_path(root: Path, directory: str, filename: str) -> Path:
    root = root.resolve()
    base = (root / directory).resolve()
    path = (base / filename).resolve()
    if not base.is_relative_to(root) or not path.is_relative_to(base):
        raise ValueError(f"unsafe KB path: {directory}/{filename}")
    return path


def _staleness_key(value: object) -> object:
    """Compare free-text metadata for CONTENT drift, not for formatting.

    The staleness guard exists to catch a proposal written against a base that
    has since moved. It is not a style checker. A model asked to echo a claim's
    resolution block back verbatim will faithfully reproduce the content while
    normalizing markdown emphasis or rewrapping a line, and failing on
    `*sufficient*` versus `sufficient` rejects a sound proposal after the whole
    review has run.

    So string leaves compare on markup- and whitespace-normalized text, exactly
    as quote verification already does. Structure is still compared exactly:
    a changed key, a changed `state`, or a reordered or resized list of open
    questions all remain stale, because those are content.
    """
    if isinstance(value, str):
        text = re.sub(r"[*_`]", "", value)
        return re.sub(r"\s+", " ", text).strip()
    if isinstance(value, dict):
        return {key: _staleness_key(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_staleness_key(item) for item in value]
    return value


def _canonical_resolution(value: object) -> object:
    """Return a stable domain-first ordering for a resolution mapping."""
    if not isinstance(value, dict):
        return value
    domain_keys = [key for key in RESOLUTION_KEY_ORDER if key in value]
    remaining_keys = sorted(
        (key for key in value if key not in RESOLUTION_KEY_ORDER),
        key=str,
    )
    return {key: value[key] for key in (*domain_keys, *remaining_keys)}


def apply_claim_delta(root: Path, d: ClaimDelta) -> str:
    """Apply one claim delta to disk. Returns the repo-relative path touched."""
    root = root.resolve()
    path = _contained_path(root, "claims", f"{d.claim_id}.md")
    if d.op == "add":
        if path.exists():
            raise FileExistsError(f"claim exists: {d.claim_id}")
        path.parent.mkdir(parents=True, exist_ok=True)
        front = {
            "id": d.claim_id,
            "statement": d.statement.after,
            "topic": d.topic,
            "status": d.status.after or "emerging",
            "tags": d.tags.after if d.tags is not None else [],
            "evidence": [_ev_entry(e) for e in d.evidence if e.op == "add"],
            "resolution": _canonical_resolution(
                d.resolution.after if d.resolution is not None else {
                    "state": "open", "summary": "", "open_questions": [],
                    "would_resolve": "",
                }
            ),
            "related": [],
        }
        body = f"## Discussion\n\n{d.rationale.strip()}\n"
        path.write_text(render_file(front, body))
        return str(path.relative_to(root))

    front, body = parse_file(path.read_text())
    if d.statement.after:
        front["statement"] = d.statement.after
    if d.status.after:
        front["status"] = d.status.after
    if d.topic is not None:
        front["topic"] = d.topic
    if d.tags is not None:
        front["tags"] = d.tags.after
    if d.resolution is not None:
        front["resolution"] = d.resolution.after
    if "resolution" in front:
        front["resolution"] = _canonical_resolution(front["resolution"])
    evidence = list(front.get("evidence") or [])
    for e in d.evidence:
        if e.op == "add":
            evidence.append(_ev_entry(e))
        elif e.op == "remove":
            evidence = [x for x in evidence if x.get("source") != e.source]
        elif e.op == "restance":
            for x in evidence:
                if x.get("source") == e.source:
                    x["stance"] = e.stance
                    if e.note:
                        x["note"] = e.note
    front["evidence"] = evidence
    path.write_text(render_file(front, body))
    return str(path.relative_to(root))


def _ev_entry(e) -> dict:
    entry = {"source": e.source, "stance": e.stance, "quote": e.quote}
    if e.note:
        entry["note"] = e.note
    return entry


def apply_source_delta(root: Path, d: SourceDelta) -> str:
    root = root.resolve()
    path = _contained_path(root, "sources", f"{sanitize_source_id(d.source_id)}.md")
    if d.op == "add":
        if path.exists():
            raise FileExistsError(f"source exists: {d.source_id}")
        front = {
            "id": d.source_id,
            "type": "paper" if d.source_id.startswith("arxiv:") else "web",
            "title": d.title or d.source_id,
            "reliability": d.reliability or (
                "preprint" if d.source_id.startswith("arxiv:") else "anecdotal"),
        }
        if d.description is not None:
            front["description"] = d.description
        if d.perspective_tags is not None:
            front["perspective_tags"] = d.perspective_tags
        if d.lineage is not None:
            front["lineage"] = d.lineage
        body = f"## Summary\n\n{d.summary.strip()}\n"
        path.write_text(render_file(front, body))
        return str(path.relative_to(root))

    front, body = parse_file(path.read_text())
    if str(front.get("id")) != d.source_id:
        raise ValueError(f"source id/path collision: {d.source_id}")
    if d.reliability:
        front["reliability"] = d.reliability
    if d.title:
        front["title"] = d.title
    if d.description is not None:
        front["description"] = d.description
    if d.perspective_tags is not None:
        front["perspective_tags"] = d.perspective_tags
    if d.lineage is not None:
        front["lineage"] = d.lineage
    if d.note or d.summary:
        body = body.rstrip() + f"\n\n## Amendment\n\n{(d.note or d.summary).strip()}\n"
    path.write_text(render_file(front, body))
    return str(path.relative_to(root))


def apply(root: Path | str, claim_deltas: Iterable[ClaimDelta],
          source_deltas: Iterable[SourceDelta]) -> list[str]:
    """Apply a proposal's deltas in a safe order (sources first, so new
    evidence never dangles). Returns repo-relative paths touched."""
    root = Path(root)
    touched = [apply_source_delta(root, d) for d in source_deltas]
    touched += [apply_claim_delta(root, d) for d in claim_deltas]
    return touched


def hydrate_claim_befores(base: KB, deltas: Iterable[ClaimDelta]) -> list[ClaimDelta]:
    """Bind a model-authored semantic diff to the actual base state.

    Missing ``before`` values are filled from the KB. Supplied values must
    match exactly: silently replacing a stale or invented before-value would
    make the packet look trustworthy while hiding a bad proposal. Adds keep
    their natural empty before-side.
    """
    out: list[ClaimDelta] = []
    for delta in deltas:
        existing = base.get("claim", delta.claim_id)
        if delta.op == "add":
            if existing:
                raise ValueError(f"claim already exists: {delta.claim_id}")
            out.append(delta)
            continue
        if not existing:
            raise ValueError(f"claim does not exist for {delta.op}: {delta.claim_id}")

        actual_statement = existing.front.get("statement")
        actual_status = existing.front.get("status")
        actual_statement = None if actual_statement is None else str(actual_statement)
        actual_status = None if actual_status is None else str(actual_status)
        for label, supplied, actual in (
            ("statement", delta.statement.before, actual_statement),
            ("status", delta.status.before, actual_status),
        ):
            if supplied is not None and supplied != actual:
                raise ValueError(
                    f"stale {label}.before for {delta.claim_id}: "
                    f"proposal has {supplied!r}, base has {actual!r}")

        metadata_updates = {}
        for label, change, mutation_type in (
            ("tags", delta.tags, TagsBeforeAfter),
            ("resolution", delta.resolution, ResolutionBeforeAfter),
        ):
            if change is None:
                continue
            actual = existing.front.get(label)
            hydrated = mutation_type.model_validate({
                "before": actual, "after": change.after,
            })
            if ("before" in change.model_fields_set and
                    _staleness_key(change.before) != _staleness_key(hydrated.before)):
                raise ValueError(
                    f"stale {label}.before for {delta.claim_id}: "
                    f"proposal has {change.before!r}, base has {hydrated.before!r}")
            metadata_updates[label] = hydrated

        out.append(delta.model_copy(update={
            "statement": delta.statement.model_copy(update={"before": actual_statement}),
            "status": delta.status.model_copy(update={"before": actual_status}),
            **metadata_updates,
        }))
    return out


# --- neighborhood -------------------------------------------------------------

@dataclass
class Neighbor:
    target: str                 # "kind:id"
    relationship: str           # cites | cited-by | related | shared-topic | shared-source | shared-tag
    hops: int


def neighborhood(base: KB, head: KB, changed: list[tuple[str, str]],
                 hop_limit: int, candidate_limit: int) -> tuple[list[Neighbor], list[Neighbor], int]:
    """Bounded local neighborhood of a change, on the base/head UNION so
    removed dependencies are not lost.

    Returns (explicit, candidates, truncated_count):
      explicit   — deterministically linked (cites / cited-by / related), within hop_limit
      candidates — plausibly related via shared topic/tags/sources; the model
                   adjudicates these, capped at candidate_limit
    """
    explicit: dict[str, Neighbor] = {}
    changed_set = {f"{k}:{i}" for k, i in changed}

    frontier = set(changed)
    expanded: set[tuple[str, str]] = set()
    for hop in range(1, hop_limit + 1):
        nxt: set[tuple[str, str]] = set()
        for kind, eid in sorted(frontier):
            if (kind, eid) in expanded:
                continue
            expanded.add((kind, eid))
            for state in (base, head):
                ent = state.get(kind, eid)
                if ent:
                    for lk, li in sorted(ent.links()):
                        _note(explicit, f"{lk}:{li}", "cites", hop, changed_set)
                        nxt.add((lk, li))
                for back in sorted(state.backlinks(kind, eid),
                                   key=lambda e: (e.kind, e.id, e.path)):
                    _note(explicit, f"{back.kind}:{back.id}", "cited-by", hop, changed_set)
                    nxt.add((back.kind, back.id))
        frontier = nxt - expanded

    # candidates: shared topic / tags / cited sources with any changed claim
    changed_claims = [head.get(k, i) or base.get(k, i) for k, i in changed if k == "claim"]
    scored: dict[str, tuple[int, Neighbor]] = {}
    for cc in [c for c in changed_claims if c]:
        cc_topic = cc.front.get("topic")
        cc_tags = set(cc.front.get("tags") or [])
        cc_sources = {i for k, i in cc.links() if k == "source"}
        for kb in (base, head):
            for other in kb.claims():
                key = f"claim:{other.id}"
                if key in changed_set or key in explicit:
                    continue
                overlap = 0
                rel = []
                if cc_topic and other.front.get("topic") == cc_topic:
                    overlap += 2
                    rel.append("shared-topic")
                shared_tags = cc_tags & set(other.front.get("tags") or [])
                if shared_tags:
                    overlap += len(shared_tags)
                    rel.append("shared-tag")
                shared_src = cc_sources & {i for k, i in other.links() if k == "source"}
                if shared_src:
                    overlap += 2 * len(shared_src)
                    rel.append("shared-source")
                if overlap:
                    candidate = (overlap, Neighbor(key, "+".join(rel), 1))
                    previous = scored.get(key)
                    if (not previous or overlap > previous[0] or
                            (overlap == previous[0] and
                             candidate[1].relationship < previous[1].relationship)):
                        scored[key] = candidate
    ranked = [n for _, n in sorted(scored.values(),
                                   key=lambda t: (-t[0], t[1].target,
                                                  t[1].relationship))]
    truncated = max(0, len(ranked) - candidate_limit)
    explicit_out = sorted(explicit.values(),
                          key=lambda n: (n.hops, n.target, n.relationship))
    return explicit_out, ranked[:candidate_limit], truncated


def _note(acc: dict[str, Neighbor], target: str, rel: str, hop: int, changed: set[str]) -> None:
    if target in changed:
        return
    if target not in acc or acc[target].hops > hop:
        acc[target] = Neighbor(target, rel, hop)
