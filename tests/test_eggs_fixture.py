"""The eggs fixture keeps real bytes, estimands, and construction limits visible."""

import hashlib
import json
from pathlib import Path

import pytest

from epr import kb
from epr.model import LegacyPacketV1, Packet
ROOT = Path(__file__).parent.parent
FIXTURE = ROOT / "fixtures" / "eggs-wiki"
LEDGER = FIXTURE / "discovery-ledger.json"
ORIGIN = ROOT / "fixtures" / "eggs-wiki.origin.json"
INGESTION_REPORT = FIXTURE / "construction-attempts" / "ingestion-report.json"
ATTEMPT = FIXTURE / "construction-attempts" / "live-epr-new-01"


def test_eggs_fixture_has_pinned_identifier_bound_sources_and_exact_quotes():
    state = kb.load(FIXTURE)
    ledger = json.loads(LEDGER.read_text())
    report = json.loads(INGESTION_REPORT.read_text())
    rows = ledger["sources"]
    report_rows = {row["source_id"]: row for row in report["sources"]}

    assert not state.parse_failures
    assert len(rows) == 10
    assert report["source_count"] == 10
    assert set(report_rows) == {row["id"] for row in rows}
    assert len([entity for entity in state.entities.values()
                if entity.kind == "source"]) == 10
    assert len(state.claims()) == 7
    assert len([entity for entity in state.entities.values()
                if entity.kind == "topic"]) == 3

    for row in rows:
        raw_path = ROOT / row["raw_path"]
        provenance_path = ROOT / row["provenance_path"]
        provenance = json.loads(provenance_path.read_text())
        raw = raw_path.read_text()
        digest = hashlib.sha256(raw_path.read_bytes()).hexdigest()

        assert provenance["source_id"] == row["id"]
        assert provenance["ref"] == row["retrieval_ref"]
        assert provenance["sha256"] == digest == row["raw_sha256"]
        assert report_rows[row["id"]]["raw_sha256"] == digest
        assert all(identifier in raw for identifier in row["identifiers"])
        assert row["title"].lower() in raw.lower()
        source = state.get("source", row["id"])
        assert source is not None
        for key in ("pmid", "pmcid", "doi"):
            if key in source.front:
                assert str(source.front[key]) in raw

    for entity in state.entities.values():
        for kind, entity_id in entity.links():
            assert state.get(kind, entity_id) is not None, (
                f"{entity.path} has unresolved {kind}:{entity_id}"
            )
        if entity.kind != "claim":
            continue
        for edge in entity.front.get("evidence", []):
            raw_path = FIXTURE / "sources" / "raw" / (
                f"{kb.sanitize_source_id(edge['source'])}.txt"
            )
            assert edge["quote"] in raw_path.read_text()


def test_eggs_fixture_splits_design_outcome_population_and_mortality_scope():
    state = kb.load(FIXTURE)

    lipid = state.get("claim", "egg-rcts-raise-ldl-c-on-average")
    events = state.get(
        "claim",
        "moderate-egg-intake-not-linked-to-overall-cvd-in-prospective-synthesis",
    )
    mortality = state.get(
        "claim", "egg-mortality-associations-remain-heterogeneous"
    )
    population = state.get("claim", "cohort-results-vary-by-diabetes-population")
    estimand = state.get("claim", "egg-evidence-needs-explicit-estimands")

    assert all([lipid, events, mortality, population, estimand])
    assert "blood-lipid" in lipid.front["statement"]
    assert "cardiovascular disease" in events.front["statement"]
    assert "mortality" in mortality.front["statement"]
    assert "people with diabetes" in population.front["statement"]
    assert "different estimands" in estimand.front["statement"]
    assert {lipid.front["topic"], events.front["topic"], estimand.front["topic"]} == {
        "nutrition/eggs-and-blood-lipids",
        "cardiovascular/egg-consumption-and-events",
        "methods/estimands-and-evidence-translation",
    }


def test_eggs_construction_retains_live_attempt_without_inventing_a_decision():
    origin = json.loads(ORIGIN.read_text())
    packet_path = ATTEMPT / "packet.json"
    packet = json.loads(packet_path.read_text())
    packet_sha = hashlib.sha256(packet_path.read_bytes()).hexdigest()

    assert origin["date_basis"].startswith("UTC")
    assert packet_sha == origin["live_protocol_attempt"]["packet_sha256"]
    assert packet["schema_version"] == "epr.v1"
    attempt = origin["live_protocol_attempt"]
    assert attempt["packet_declared_schema_version"] == "epr.v1"
    assert attempt["artifact_class"] == "migration-era unvalidated run receipt"
    with pytest.raises(ValueError, match="epr.v2"):
        Packet.model_validate(packet)
    with pytest.raises(ValueError, match="v2 packet fields"):
        LegacyPacketV1.model_validate(packet)
    boundary = attempt["input_identity_boundary"]
    assert boundary == {
        "attempt_base_corpus": "fixtures/attention-wiki",
        "attempt_source_id": "url:pubmed-ncbi-nlm-nih-gov-29111915",
        "attempt_raw_sha256": (
            "284380e017b9115022056614c3193d23c84b2a3c94f52fb21bd0f9a443900233"
        ),
        "final_fixture_source_id": "pubmed:29111915",
        "final_fixture_raw_sha256": (
            "d68c80835c61a9b2201dc6da217e378dd833442ea38749f018379d1abbe9f96f"
        ),
        "equivalence_claimed": False,
    }
    assert packet["pr_id"] == "eggs-live-construction-01"
    assert packet["effort"]["tier"] == "focused"
    assert packet["suggested_disposition"] == "merge"
    assert packet["runs"] and {run["runner"] for run in packet["runs"]} == {
        "codex"
    }
    assert origin["live_protocol_attempt"]["human_decision"] is None
    assert origin["live_protocol_attempt"]["decision_record_created"] is False
    assert origin["counts"]["human_decisions"] == 0
    assert origin["knowledge_layer_authorship"][
        "through_epistemic_pr_protocol"
    ] is False
    assert "no human authorized" in origin["knowledge_layer_authorship"][
        "reason"
    ]
    assert (ATTEMPT / "terminal-live.typescript").is_file()
    assert (ATTEMPT / "terminal-sandbox-network-blocked.typescript").is_file()
    assert not list(FIXTURE.rglob("*decision*.json"))
    assert not list(FIXTURE.rglob(".git"))


def test_aha_pdf_failures_and_authoritative_fallback_are_disclosed():
    ledger = json.loads(LEDGER.read_text())
    report = json.loads(INGESTION_REPORT.read_text())
    aha = next(row for row in ledger["sources"] if row["id"].startswith("aha:"))

    failures = [attempt for attempt in report["publisher_pdf_attempts"]
                if attempt["status"] == "failed"]
    assert len(failures) == 2
    assert all("403" in attempt["error"] for attempt in failures)
    assert aha["status"] == "ingested-authoritative-fallback"
    assert len(aha["publisher_pdf_attempts"]) == 2
    assert "HTTP 403" in aha["publisher_pdf_attempts"][0]["result"]
    assert "official AHA" in aha["fallback_reason"]
    assert aha["identifiers"][0] in (ROOT / aha["raw_path"]).read_text()
