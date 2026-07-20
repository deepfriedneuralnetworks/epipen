"""Generic knowledge-base viewer: bake one self-contained HTML page.

Two layers share one template (viewer_shell.html, shipped as package data):

  - the KB browser layer renders any conforming KB — claims, sources, topics,
    their links, and origin disclosures;
  - the Epistemic PR register layer renders `.epistemic/` records (packets,
    decisions) and `issues/` where they exist.

`epr view` calls :func:`build_kb_view` on an adopted KB. The competition demo
builder (viewer/build.py) assembles richer, provenance-verified data and bakes
the same template, so there is exactly one viewer.
"""

from __future__ import annotations

import json
from importlib import resources
from pathlib import Path
from typing import Any

from . import kb as kbmod
from .model import Packet

DATA_MARKER = "__EPR_VIEWER_DATA__"
VIEWER_SCHEMA = "epr.viewer.v2"


def template_text() -> str:
    return resources.files("epr").joinpath("viewer_shell.html").read_text()


def safe_json(value: Any) -> str:
    """Serialize deterministically and prevent data from ending the script tag."""
    text = json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )
    return (
        text.replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace(" ", "\\u2028")
        .replace(" ", "\\u2029")
    )


def viewer_packet(packet: Packet) -> dict[str, Any]:
    """Project bulky audit evidence to hashes/counts for the offline viewer."""
    data = packet.model_dump(mode="json")
    for run in data.get("runs", []):
        run.pop("payload", None)
        run.pop("normalized_output", None)
        run["attempt_traces"] = [{
            "assembled_input_sha256": trace.get("assembled_input_sha256"),
            "raw_output_sha256": trace.get("raw_output_sha256"),
            "normalized_output_sha256": trace.get("normalized_output_sha256"),
            "validation_error_present": trace.get("validation_error") is not None,
        } for trace in run.get("attempt_traces", [])]
    return data


def packet_evidence_class(packet: Packet) -> tuple[str, str]:
    runners = {run.runner for run in packet.runs}
    if runners == {"fake"}:
        return "designed", "Designed FakeRunner example"
    return "local", "Validated local packet"


# --- the KB browser layer ------------------------------------------------------


def _string_list(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, (list, tuple)):
        return [str(item) for item in value]
    return []


def _resolution_view(value: Any) -> dict[str, Any] | None:
    """The state/summary/open-questions block every conforming claim may carry.

    This is the most epistemically interesting field on a claim — what is still
    unsettled and what would settle it — so the viewer surfaces it rather than
    dropping it as the first projection did.
    """
    if not isinstance(value, dict):
        return None
    view = {
        "state": str(value.get("state") or ""),
        "summary": str(value.get("summary") or ""),
        "open_questions": _string_list(value.get("open_questions")),
        "would_resolve": str(value.get("would_resolve") or ""),
    }
    if not any(view.values()):
        return None
    return view


def _claim_view(entity: kbmod.Entity) -> dict[str, Any]:
    front = entity.front
    evidence = []
    for item in front.get("evidence") or []:
        if isinstance(item, dict) and item.get("source"):
            evidence.append({
                "source": str(item["source"]),
                "stance": str(item.get("stance") or ""),
                "quote": str(item.get("quote") or ""),
                "note": str(item.get("note") or ""),
            })
    return {
        "id": entity.id,
        "path": entity.path,
        "statement": str(front.get("statement") or ""),
        "status": str(front.get("status") or ""),
        "topic": str(front.get("topic") or "") or None,
        "tags": _string_list(front.get("tags")),
        "evidence": evidence,
        "resolution": _resolution_view(front.get("resolution")),
        "related": _string_list(front.get("related")),
        "body": entity.body,
    }


def _source_view(entity: kbmod.Entity) -> dict[str, Any]:
    """Carry the identifiers a reader needs to leave for the real document.

    `url` is authoritative. The id namespace is only a fallback, because
    `url:<slug>` slugs are a lossy derivative of the URL and can never be
    reversed back into a link.
    """
    front = entity.front
    return {
        "id": entity.id,
        "path": entity.path,
        "title": str(front.get("title") or entity.id),
        "type": str(front.get("type") or ""),
        "reliability": str(front.get("reliability") or ""),
        "description": str(front.get("description") or ""),
        "url": str(front.get("url") or ""),
        "archive_url": str(front.get("archive_url") or ""),
        "doi": str(front.get("doi") or ""),
        "pmid": str(front.get("pmid") or ""),
        "pmcid": str(front.get("pmcid") or ""),
        "year": str(front.get("year") or ""),
        "authors": _string_list(front.get("authors")),
        "ingest_scope": str(front.get("ingest_scope") or ""),
        "body": entity.body,
    }


def _topic_view(entity: kbmod.Entity) -> dict[str, Any]:
    front = entity.front
    return {
        "id": entity.id,
        "path": entity.path,
        "title": str(front.get("title") or ""),
        "maturity": str(front.get("maturity") or ""),
        "key_claims": _string_list(front.get("key_claims")),
        "sources": _string_list(front.get("sources")),
        "body": entity.body,
    }


def kb_summary(
    root: Path,
    kb_id: str,
    *,
    title: str | None = None,
    description: str = "",
    origin: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """One browsable KB: entity projections plus the 1-hop link graph."""
    kb = kbmod.load(root)
    claims = sorted(
        (e for e in kb.entities.values() if e.kind == "claim"), key=lambda e: e.id
    )
    sources = sorted(
        (e for e in kb.entities.values() if e.kind == "source"), key=lambda e: e.id
    )
    topics = sorted(
        (e for e in kb.entities.values() if e.kind == "topic"), key=lambda e: e.id
    )

    links: dict[str, dict[str, list[str]]] = {}
    for entity in kb.entities.values():
        ref = f"{entity.kind}:{entity.id}"
        outgoing = sorted(
            f"{kind}:{eid}" for kind, eid in entity.links()
            if kb.get(kind, eid) is not None
        )
        incoming = sorted(
            f"{back.kind}:{back.id}"
            for back in kb.backlinks(entity.kind, entity.id)
        )
        if outgoing or incoming:
            links[ref] = {"out": outgoing, "in": incoming}

    return {
        "id": kb_id,
        "title": title or kb_id,
        "description": description,
        "origin": origin,
        "counts": {
            "claims": len(claims), "sources": len(sources), "topics": len(topics),
        },
        "claims": [_claim_view(e) for e in claims],
        "sources": [_source_view(e) for e in sources],
        "topics": [_topic_view(e) for e in topics],
        "links": links,
        "parse_failures": list(kb.parse_failures),
    }


# --- the Epistemic PR register layer (adopted KBs) -------------------------------


def _bundled_sources(root: Path, packet: Packet) -> dict[str, dict[str, Any]]:
    wanted: dict[str, list[dict[str, Any]]] = {}
    for grounding in packet.grounding:
        wanted.setdefault(grounding.source_id, []).append({
            "quote": grounding.quote,
            "heading": grounding.locator.heading,
            "why_relevant": grounding.why_relevant,
        })
    for source_id in packet.scan.source_set:
        wanted.setdefault(source_id, [])
    for delta in packet.deltas:
        for evidence in delta.evidence:
            wanted.setdefault(evidence.source, [])

    out: dict[str, dict[str, Any]] = {}
    for source_id in sorted(wanted):
        stem = kbmod.sanitize_source_id(source_id)
        raw = root / "sources" / "raw" / f"{stem}.txt"
        record = root / "sources" / f"{stem}.md"
        found = raw if raw.is_file() else record if record.is_file() else None
        quotes: list[dict[str, Any]] = []
        for quote in wanted[source_id]:
            if quote not in quotes:
                quotes.append(quote)
        out[source_id] = {
            "path": str(found.relative_to(root)) if found else "",
            "text": found.read_text() if found else "",
            "quotes": quotes,
        }
    return out


def _bundled_entities(root: Path, packet: Packet) -> dict[str, dict[str, str]]:
    references = {f"claim:{d.claim_id}" for d in packet.deltas}
    references.update(f"topic:{d.topic}" for d in packet.deltas if d.topic)
    references.update(packet.scan.roots)
    references.update(item.target for item in packet.impact)
    references.update(item.target for item in packet.checks.model)
    references.update(
        location for item in packet.checks.hard for location in item.locations
    )
    if packet.trigger.ref:
        references.add(packet.trigger.ref)

    entities: dict[str, dict[str, str]] = {}
    resolved_root = root.resolve()
    for ref in sorted(references):
        kind, _, entity_id = ref.partition(":")
        if kind not in {"claim", "topic"} or not entity_id:
            continue
        base = "claims" if kind == "claim" else "topics"
        path = (root / base / f"{entity_id}.md").resolve()
        if not path.is_relative_to(resolved_root) or not path.is_file():
            continue
        entities[ref] = {
            "path": str(path.relative_to(resolved_root)),
            "text": path.read_text(),
            "version": "current",
        }
    return entities


def register_data(
    root: Path, kb_id: str
) -> tuple[list[dict[str, Any]], dict[str, Any], list[dict[str, Any]]]:
    """Project .epistemic/ packets, decisions, and issues/ into viewer cases."""
    cases: list[dict[str, Any]] = []
    packets_dir = root / ".epistemic" / "packets"
    for path in sorted(packets_dir.glob("*.json")) if packets_dir.is_dir() else []:
        packet = Packet.model_validate_json(path.read_text())
        evidence_class, evidence_label = packet_evidence_class(packet)
        cases.append({
            "id": packet.pr_id,
            "label": packet.title,
            "kind": "register",
            "section": "Epistemic PRs",
            "kb": kb_id,
            "evidence_class": evidence_class,
            "evidence_label": evidence_label,
            "summary": packet.trigger.note or "",
            "diff": "", "diff_path": "",
            "upstream_diff": "", "upstream_diff_path": "",
            "baseline": None,
            "sources": _bundled_sources(root, packet),
            "entities": _bundled_entities(root, packet),
            "tiers": {packet.effort.tier: {
                "packet": viewer_packet(packet),
                "packet_sha256": packet.sha256(),
                "path": str(path.relative_to(root)),
                "evidence_class": evidence_class,
                "evidence_label": evidence_label,
            }},
        })

    decisions: dict[str, Any] = {}
    decisions_dir = root / ".epistemic" / "decisions"
    for path in sorted(decisions_dir.glob("*.json")) if decisions_dir.is_dir() else []:
        record = json.loads(path.read_text())
        if isinstance(record, dict) and record.get("pr_id"):
            decisions[str(record["pr_id"])] = record

    issues: list[dict[str, Any]] = []
    issues_dir = root / "issues"
    for path in sorted(issues_dir.glob("*.md")) if issues_dir.is_dir() else []:
        front, body = kbmod.parse_file(path.read_text())
        issues.append({
            "id": str(front.get("issue_id") or path.stem),
            "opened_by": str(front.get("opened_by") or ""),
            "question": str(front.get("question") or ""),
            "would_resolve": str(front.get("would_resolve") or ""),
            "body": body,
        })
    return cases, decisions, issues


# --- baking ----------------------------------------------------------------------


def bake(data: dict[str, Any], output_path: Path) -> Path:
    template = template_text()
    if template.count(DATA_MARKER) != 1:
        raise ValueError(f"viewer template must contain exactly one {DATA_MARKER}")
    output_path = Path(output_path).resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(template.replace(DATA_MARKER, safe_json(data)))
    return output_path


def build_kb_view(kb_root: Path, output_path: Path | None = None) -> Path:
    """Bake the two-layer viewer for one adopted KB."""
    kb_root = Path(kb_root).resolve()
    kb_id = kb_root.name
    summary = kb_summary(kb_root, kb_id, title=kb_id)
    cases, decisions, issues = register_data(kb_root, kb_id)
    data = {
        "schema_version": VIEWER_SCHEMA,
        "mode": "kb",
        "kbs": [summary],
        "cases": cases,
        "decisions": decisions,
        "issues": {kb_id: issues},
        "flagship": None,
        "results": {"rows": [], "live_attempts": [],
                    "scaling_rows": [], "completed_scaling_rows": []},
        "default_case": cases[0]["id"] if cases else None,
    }
    destination = output_path or (kb_root / ".epistemic" / "viewer.html")
    return bake(data, Path(destination))
