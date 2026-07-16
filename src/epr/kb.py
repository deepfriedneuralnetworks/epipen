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

from .model import ClaimDelta, SourceDelta

WIKILINK = re.compile(r"\[\[(claim|source|topic):([^\]\s][^\]]*)\]\]")
FRONTMATTER = re.compile(r"\A---\n(.*?)\n---\n?", re.DOTALL)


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
                front, body = parse_file(p.read_text())
            except Exception:
                kb.parse_failures.append(rel)
                continue
            if kind == "claim":
                eid = str(front.get("id") or p.stem)
            elif kind == "source":
                eid = str(front.get("id") or p.stem)
            else:
                eid = str(p.relative_to(base).with_suffix(""))
            kb.entities[(kind, eid)] = Entity(kind, eid, rel, front, body)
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

def apply_claim_delta(root: Path, d: ClaimDelta) -> str:
    """Apply one claim delta to disk. Returns the repo-relative path touched."""
    path = root / "claims" / f"{d.claim_id}.md"
    if d.op == "add":
        if path.exists():
            raise FileExistsError(f"claim exists: {d.claim_id}")
        front = {
            "id": d.claim_id,
            "statement": d.statement.after,
            "topic": None,
            "status": d.status.after or "emerging",
            "tags": [],
            "evidence": [_ev_entry(e) for e in d.evidence if e.op == "add"],
            "resolution": {"state": "open", "summary": "", "open_questions": [], "would_resolve": ""},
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
    path = root / "sources" / f"{sanitize_source_id(d.source_id)}.md"
    if d.op == "add":
        if path.exists():
            raise FileExistsError(f"source exists: {d.source_id}")
        front = {
            "id": d.source_id,
            "type": "paper" if d.source_id.startswith("arxiv:") else "web",
            "title": d.title or d.source_id,
            "reliability": d.reliability or "preprint",
        }
        body = f"## Summary\n\n{d.summary.strip()}\n"
        path.write_text(render_file(front, body))
        return str(path.relative_to(root))

    front, body = parse_file(path.read_text())
    if d.reliability:
        front["reliability"] = d.reliability
    if d.title:
        front["title"] = d.title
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

    frontier = list(changed)
    for hop in range(1, hop_limit + 1):
        nxt: list[tuple[str, str]] = []
        for kind, eid in frontier:
            for kb in (base, head):
                ent = kb.get(kind, eid)
                if ent:
                    for lk, li in ent.links():
                        _note(explicit, f"{lk}:{li}", "cites", hop, changed_set)
                        nxt.append((lk, li))
                for back in kb.backlinks(kind, eid):
                    _note(explicit, f"{back.kind}:{back.id}", "cited-by", hop, changed_set)
                    nxt.append((back.kind, back.id))
        frontier = nxt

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
                if key in changed_set or key in explicit or key in scored:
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
                    scored[key] = (overlap, Neighbor(key, "+".join(rel), 1))
    ranked = [n for _, n in sorted(scored.values(), key=lambda t: -t[0])]
    truncated = max(0, len(ranked) - candidate_limit)
    return list(explicit.values()), ranked[:candidate_limit], truncated


def _note(acc: dict[str, Neighbor], target: str, rel: str, hop: int, changed: set[str]) -> None:
    if target in changed:
        return
    if target not in acc or acc[target].hops > hop:
        acc[target] = Neighbor(target, rel, hop)
