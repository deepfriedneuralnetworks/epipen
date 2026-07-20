"""Fail-closed verification for the living LHC safety knowledge base."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import yaml

from epr import kb as kb_mod
from epr.model import CoverageContract


KB = Path(__file__).resolve().parents[1]
ROOT = KB.parents[1]
LEDGER = KB / "discovery-ledger.json"
ORIGIN = ROOT / "kbs" / "lhc-safety.origin.json"

LEDGER_FIELDS = {
    "id",
    "title",
    "canonical_url",
    "retrieval_ref",
    "identifiers",
    "status",
    "ingest_scope",
    "reliability",
    "role",
    "raw_path",
    "provenance_path",
    "source_path",
    "raw_sha256",
}


def _record(problems: list[str], condition: bool, message: str) -> None:
    if not condition:
        problems.append(message)


def _repo_path(value: Any) -> Path:
    if not isinstance(value, str) or not value:
        raise ValueError(f"expected repository-relative path, got {value!r}")
    return ROOT / value


def main() -> None:
    state = kb_mod.load(KB)
    ledger = json.loads(LEDGER.read_text())
    origin = json.loads(ORIGIN.read_text())
    CoverageContract.model_validate(
        yaml.safe_load((KB / "coverage.yaml").read_text())
    )

    problems = [f"parse failure: {path}" for path in state.parse_failures]
    rows = ledger.get("sources", [])
    rows_by_id = {row.get("id"): row for row in rows}

    for entity in state.entities.values():
        for kind, entity_id in entity.links():
            _record(
                problems,
                state.get(kind, entity_id) is not None,
                f"unresolved link in {entity.path}: {kind}:{entity_id}",
            )

    for claim in state.claims():
        seen_sources: set[str] = set()
        for index, edge in enumerate(claim.front.get("evidence", [])):
            source_id = str(edge.get("source", ""))
            _record(
                problems,
                source_id not in seen_sources,
                f"duplicate evidence source in {claim.id}: {source_id}",
            )
            seen_sources.add(source_id)
            _record(
                problems,
                rows_by_id.get(source_id, {}).get("status") == "ingested",
                f"evidence lacks ingested ledger row: {claim.id} -> {source_id}",
            )
            raw_path = KB / "sources" / "raw" / (
                f"{kb_mod.sanitize_source_id(source_id)}.txt"
            )
            _record(
                problems,
                raw_path.is_file(),
                f"missing evidence raw text: {claim.id} -> {source_id}",
            )
            if raw_path.is_file():
                _record(
                    problems,
                    str(edge.get("quote", "")) in raw_path.read_text(),
                    f"non-verbatim quote: {claim.id}[{index}] -> {source_id}",
                )

    for row in rows:
        source_id = str(row.get("id", ""))
        missing = sorted(LEDGER_FIELDS - set(row))
        _record(
            problems,
            not missing,
            f"ledger row {source_id} lacks fields: {', '.join(missing)}",
        )
        _record(
            problems,
            str(row.get("canonical_url", "")).startswith(("https://", "http://")),
            f"ledger row {source_id} lacks canonical URL",
        )
        if row.get("status") != "ingested":
            continue

        try:
            raw_path = _repo_path(row.get("raw_path"))
            provenance_path = _repo_path(row.get("provenance_path"))
            source_path = _repo_path(row.get("source_path"))
        except ValueError as error:
            problems.append(f"ledger path for {source_id}: {error}")
            continue

        _record(problems, raw_path.is_file(), f"missing raw: {source_id}")
        _record(
            problems,
            provenance_path.is_file(),
            f"missing provenance: {source_id}",
        )
        _record(problems, source_path.is_file(), f"missing source: {source_id}")
        if not raw_path.is_file() or not provenance_path.is_file():
            continue

        raw_text = raw_path.read_text()
        digest = hashlib.sha256(raw_path.read_bytes()).hexdigest()
        provenance = json.loads(provenance_path.read_text())
        _record(
            problems,
            provenance.get("source_id") == source_id,
            f"provenance source_id mismatch: {source_id}",
        )
        _record(
            problems,
            str(provenance.get("ref", "")).startswith(("https://", "http://")),
            f"provenance ref is not a full URL: {source_id}",
        )
        _record(
            problems,
            bool(provenance.get("retrieved_at")),
            f"provenance retrieved_at missing: {source_id}",
        )
        _record(
            problems,
            provenance.get("sha256") == digest == row.get("raw_sha256"),
            f"raw SHA-256 mismatch: {source_id}",
        )
        for identifier in row.get("identifiers", []):
            _record(
                problems,
                str(identifier) in raw_text,
                f"ungrounded ledger identifier {identifier!r}: {source_id}",
            )

        source = state.get("source", source_id)
        _record(problems, source is not None, f"source entity missing: {source_id}")
        if source is None:
            continue
        _record(
            problems,
            str(source.front.get("url", "")).startswith(("https://", "http://")),
            f"source URL missing: {source_id}",
        )
        for key in ("doi", "pmid", "pmcid"):
            if key in source.front:
                _record(
                    problems,
                    str(source.front[key]) in raw_text,
                    f"ungrounded {key}: {source_id}",
                )

    raw_files = list((KB / "sources" / "raw").glob("*.txt"))
    provenance_files = list(
        (KB / "sources" / "raw").glob("*.provenance.json")
    )
    raw_stems = {path.stem for path in raw_files}
    provenance_stems = {
        path.name.removesuffix(".provenance.json") for path in provenance_files
    }
    _record(
        problems,
        raw_stems == provenance_stems,
        "raw/provenance sidecar sets differ",
    )

    ingested = [row for row in rows if row.get("status") == "ingested"]
    skipped = [row for row in rows if row.get("status") == "skipped"]
    actual_counts = {
        "discovered_sources": len(rows),
        "ingested_sources": len(ingested),
        "skipped_sources": len(skipped),
        "source_records": sum(
            entity.kind == "source" for entity in state.entities.values()
        ),
        "raw_sources_with_provenance": len(raw_files),
        "claims": len(state.claims()),
        "topics": sum(
            entity.kind == "topic" for entity in state.entities.values()
        ),
        "construction_scripts": len(
            list((KB / "construction-attempts").glob("*.py"))
        ),
        "human_decisions": len(list(KB.rglob("*decision*.json"))),
    }
    for key, value in actual_counts.items():
        _record(
            problems,
            origin.get("counts", {}).get(key) == value,
            f"origin count mismatch for {key}: "
            f"{origin.get('counts', {}).get(key)!r} != {value}",
        )

    counts = origin.get("counts", {})
    _record(
        problems,
        counts.get("canonical_full_text_sources", 0)
        + counts.get("abstract_sources", 0)
        + counts.get("full_text_file_artifacts", 0)
        == counts.get("ingested_sources"),
        "ingest-scope counts do not sum to ingested_sources",
    )
    for claim_id in origin.get("start_here", []):
        _record(
            problems,
            state.get("claim", str(claim_id)) is not None,
            f"missing start_here claim: {claim_id}",
        )
    _record(
        problems,
        not list(KB.rglob(".epistemic")) and not list(KB.rglob(".git")),
        "nested .epistemic or .git directory found",
    )

    result = {
        **actual_counts,
        "parse_failures": state.parse_failures,
        "start_here": origin.get("start_here", []),
        "problems": problems,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    if problems:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
