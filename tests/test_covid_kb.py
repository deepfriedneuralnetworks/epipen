"""Integrity contract for the COVID-origins living knowledge base."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path
from urllib.parse import urlparse

from epr.kb import load


REPO = Path(__file__).resolve().parents[1]
ROOT = REPO / "kbs" / "covid-origins"
LEDGER_PATH = ROOT / "discovery-ledger.json"
RECEIPT_PATH = REPO / "kbs" / "covid-origins.origin.json"


def _ledger() -> dict:
    return json.loads(LEDGER_PATH.read_text())


def _receipt() -> dict:
    return json.loads(RECEIPT_PATH.read_text())


def test_covid_kb_parses_and_all_entity_links_resolve():
    kb = load(ROOT)
    assert kb.parse_failures == []
    assert len(kb.claims()) == 30
    assert sum(e.kind == "source" for e in kb.entities.values()) == 16
    assert sum(e.kind == "topic" for e in kb.entities.values()) == 7

    unresolved = []
    for entity in kb.entities.values():
        for kind, entity_id in entity.links():
            if kb.get(kind, entity_id) is None:
                unresolved.append((entity.path, kind, entity_id))
    assert unresolved == []

    for source in (e for e in kb.entities.values() if e.kind == "source"):
        parsed = urlparse(str(source.front.get("url", "")))
        assert parsed.scheme == "https", source.path
        assert parsed.netloc, source.path


def test_covid_quotes_are_byte_bound_to_ingested_ledger_sources():
    kb = load(ROOT)
    rows = {row["id"]: row for row in _ledger()["sources"]}
    contested = 0
    contested_with_opposing_stances = 0
    for claim in kb.claims():
        evidence = claim.front.get("evidence") or []
        assert evidence, claim.path
        source_ids = [str(edge["source"]) for edge in evidence]
        assert len(source_ids) == len(set(source_ids)), claim.path
        stances = {str(edge.get("stance")) for edge in evidence}
        if claim.front.get("status") == "contested":
            contested += 1
            if len(stances) > 1:
                contested_with_opposing_stances += 1
        resolution = claim.front.get("resolution") or {}
        assert resolution.get("open_questions"), claim.path
        assert str(resolution.get("would_resolve", "")).strip(), claim.path
        if claim.front.get("status") == "established":
            supporting = [
                edge for edge in evidence if edge.get("stance") == "supports"
            ]
            assert len(supporting) >= 2, claim.path
            assert any(
                kb.get("source", str(edge["source"])).front.get("reliability")
                == "peer-reviewed"
                for edge in supporting
            ), claim.path
        for edge in evidence:
            source_id = str(edge["source"])
            row = rows[source_id]
            assert row["status"] == "ingested", (claim.id, source_id)
            quote = str(edge["quote"])
            assert quote.strip(), (claim.id, source_id)
            assert quote in (REPO / row["raw_path"]).read_text(), (
                claim.id,
                source_id,
            )
    assert contested >= 6
    assert contested_with_opposing_stances >= 3


def test_covid_ledger_raw_provenance_and_urls_bind():
    kb = load(ROOT)
    ledger = _ledger()
    rows = ledger["sources"]
    assert ledger["schema_version"] == "epr.covid-origins-discovery.v1"
    assert len(rows) == 20
    statuses = Counter(row["status"] for row in rows)
    assert statuses == {"ingested": 16, "skipped": 4}

    for row in rows:
        canonical = urlparse(row["canonical_url"])
        retrieval = urlparse(row["retrieval_ref"])
        assert canonical.scheme == retrieval.scheme == "https"
        assert canonical.netloc and retrieval.netloc
        if row["status"] == "skipped":
            assert row["attempts"]
            assert row["raw_path"] is None
            assert row["provenance_path"] is None
            assert row["source_path"] is None
            assert row["raw_sha256"] is None
            assert kb.get("source", row["id"]) is None
            continue

        raw_path = REPO / row["raw_path"]
        provenance_path = REPO / row["provenance_path"]
        source_path = REPO / row["source_path"]
        assert raw_path.is_file()
        assert provenance_path.is_file()
        assert source_path.is_file()
        provenance = json.loads(provenance_path.read_text())
        digest = hashlib.sha256(raw_path.read_bytes()).hexdigest()
        assert row["raw_sha256"] == digest
        assert provenance["sha256"] == digest
        assert provenance["source_id"] == row["id"]
        assert provenance["ref"] == row["canonical_url"]
        assert provenance["retrieved_at"]
        source = kb.get("source", row["id"])
        assert source is not None
        assert source.front["url"] == row["canonical_url"]

    raw_paths = sorted((ROOT / "sources" / "raw").glob("*.txt"))
    sidecars = sorted((ROOT / "sources" / "raw").glob("*.provenance.json"))
    assert len(raw_paths) == len(sidecars) == 16
    assert all(path.with_suffix(".provenance.json").is_file() for path in raw_paths)


def test_covid_source_identifiers_are_present_in_pinned_bytes():
    kb = load(ROOT)
    rows = {row["id"]: row for row in _ledger()["sources"]}
    for source in (e for e in kb.entities.values() if e.kind == "source"):
        raw_text = (REPO / rows[source.id]["raw_path"]).read_text()
        for key in ("doi", "pmid", "pmcid"):
            identifier = source.front.get(key)
            if identifier is not None:
                assert str(identifier) in raw_text, (source.id, key, identifier)


def test_covid_origin_receipt_counts_and_authorship_reconcile():
    kb = load(ROOT)
    ledger = _ledger()
    receipt = _receipt()
    rows = ledger["sources"]
    raw_paths = sorted((ROOT / "sources" / "raw").glob("*.txt"))
    expected = {
        "discovered_sources": len(rows),
        "ingested_sources": sum(r["status"] == "ingested" for r in rows),
        "skipped_sources": sum(r["status"] == "skipped" for r in rows),
        "source_records": sum(e.kind == "source" for e in kb.entities.values()),
        "raw_sources_with_provenance": sum(
            path.with_suffix(".provenance.json").is_file() for path in raw_paths
        ),
        "claims": len(kb.claims()),
        "topics": sum(e.kind == "topic" for e in kb.entities.values()),
        "construction_scripts": len(
            list((ROOT / "construction-attempts").glob("*.py"))
        ),
        "ingestion_reports": len(
            list((ROOT / "construction-attempts").glob("*ingestion-report.json"))
        ),
        "human_decisions": 0,
    }
    assert receipt["counts"] == expected
    assert receipt["knowledge_layer_authorship"][
        "through_epistemic_pr_protocol"
    ] is False
    assert not (ROOT / ".epistemic").exists()
    assert len(receipt["start_here"]) == 3
    assert all(kb.get("claim", claim_id) for claim_id in receipt["start_here"])
