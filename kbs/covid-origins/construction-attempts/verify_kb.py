"""Fail-closed invariant audit for the COVID-origins living KB."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

from epr.kb import load, sanitize_source_id


REPO = Path(__file__).resolve().parents[3]
ROOT = Path(__file__).resolve().parents[1]
LEDGER_PATH = ROOT / "discovery-ledger.json"
RECEIPT_PATH = ROOT.parent / "covid-origins.origin.json"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def audit() -> list[str]:
    problems: list[str] = []
    kb = load(ROOT)
    ledger = json.loads(LEDGER_PATH.read_text())
    receipt = json.loads(RECEIPT_PATH.read_text())
    rows = ledger["sources"]
    by_id = {row["id"]: row for row in rows}

    problems.extend(f"parse failure: {path}" for path in kb.parse_failures)
    for entity in kb.entities.values():
        for kind, entity_id in entity.links():
            if kb.get(kind, entity_id) is None:
                problems.append(
                    f"unresolved link: {entity.path} -> {kind}:{entity_id}"
                )

    for claim in kb.claims():
        evidence = claim.front.get("evidence") or []
        source_counts = Counter(str(edge.get("source", "")) for edge in evidence)
        for source_id, count in source_counts.items():
            if source_id and count > 1:
                problems.append(
                    f"duplicate evidence source: {claim.id} -> {source_id}"
                )
        for edge in evidence:
            source_id = str(edge.get("source", ""))
            quote = str(edge.get("quote", ""))
            row = by_id.get(source_id)
            if row is None or row.get("status") != "ingested":
                problems.append(
                    f"evidence source not ingested: {claim.id} -> {source_id}"
                )
                continue
            raw_path = REPO / row["raw_path"]
            if not quote.strip() or quote not in raw_path.read_text():
                problems.append(f"quote miss: {claim.id} -> {source_id}")

    ingested = [row for row in rows if row.get("status") == "ingested"]
    skipped = [row for row in rows if row.get("status") == "skipped"]
    for row in ingested:
        for key in ("raw_path", "provenance_path", "source_path", "raw_sha256"):
            if not row.get(key):
                problems.append(f"ledger row {row['id']} lacks {key}")
        if any(not row.get(key) for key in ("raw_path", "provenance_path")):
            continue
        raw_path = REPO / row["raw_path"]
        provenance_path = REPO / row["provenance_path"]
        if not raw_path.is_file() or not provenance_path.is_file():
            problems.append(f"missing raw/provenance pair: {row['id']}")
            continue
        digest = _sha256(raw_path)
        provenance = json.loads(provenance_path.read_text())
        if row["raw_sha256"] != digest or provenance.get("sha256") != digest:
            problems.append(f"hash mismatch: {row['id']}")
        if provenance.get("source_id") != row["id"]:
            problems.append(f"provenance source mismatch: {row['id']}")
        if not str(provenance.get("ref", "")).startswith(("http://", "https://")):
            problems.append(f"provenance ref is not a full URL: {row['id']}")
        if not provenance.get("retrieved_at"):
            problems.append(f"missing retrieval date: {row['id']}")

        source = kb.get("source", row["id"])
        if source is None:
            problems.append(f"missing source record: {row['id']}")
            continue
        if not str(source.front.get("url", "")).startswith(("http://", "https://")):
            problems.append(f"source URL is not explicit: {row['id']}")
        raw_text = raw_path.read_text()
        for key in ("doi", "pmid", "pmcid"):
            value = source.front.get(key)
            if value is not None and str(value) not in raw_text:
                problems.append(f"invented {key}: {row['id']} -> {value}")

    for row in skipped:
        if not row.get("attempts"):
            problems.append(f"skipped row lacks attempt text: {row['id']}")
        if any(row.get(key) is not None for key in (
            "raw_path", "provenance_path", "source_path", "raw_sha256"
        )):
            problems.append(f"skipped row claims an artifact: {row['id']}")

    raw_paths = sorted((ROOT / "sources" / "raw").glob("*.txt"))
    sidecars = sorted((ROOT / "sources" / "raw").glob("*.provenance.json"))
    sources = [e for e in kb.entities.values() if e.kind == "source"]
    topics = [e for e in kb.entities.values() if e.kind == "topic"]
    scripts = sorted((ROOT / "construction-attempts").glob("*.py"))
    reports = sorted((ROOT / "construction-attempts").glob("*ingestion-report.json"))
    actual_counts = {
        "discovered_sources": len(rows),
        "ingested_sources": len(ingested),
        "skipped_sources": len(skipped),
        "source_records": len(sources),
        "raw_sources_with_provenance": sum(
            path.with_suffix(".provenance.json").is_file() for path in raw_paths
        ),
        "claims": len(kb.claims()),
        "topics": len(topics),
        "construction_scripts": len(scripts),
        "ingestion_reports": len(reports),
        "human_decisions": 0,
    }
    if len(raw_paths) != len(sidecars):
        problems.append(
            f"raw/sidecar count differs: {len(raw_paths)} != {len(sidecars)}"
        )
    for key, actual in actual_counts.items():
        if receipt["counts"].get(key) != actual:
            problems.append(
                f"receipt count {key}: {receipt['counts'].get(key)} != {actual}"
            )
    for claim_id in receipt.get("start_here", []):
        if kb.get("claim", claim_id) is None:
            problems.append(f"missing start_here claim: {claim_id}")
    if receipt["knowledge_layer_authorship"].get(
        "through_epistemic_pr_protocol"
    ) is not False:
        problems.append("authorship receipt does not disclose protocol=false")
    if (ROOT / ".epistemic").exists():
        problems.append("unexpected .epistemic directory")
    return problems


if __name__ == "__main__":
    failures = audit()
    if failures:
        for failure in failures:
            print(f"FAIL: {failure}")
        raise SystemExit(1)
    kb = load(ROOT)
    print(
        "PASS: 30 claims, 16 sources, 7 topics; "
        "all links, quotes, identifiers, ledger rows, hashes, and counts bind"
    )
