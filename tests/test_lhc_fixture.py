"""The LHC exhibit is a source-grounded KB, not a graft onto attention-wiki."""

import hashlib
import json
from pathlib import Path

from epr import kb


ROOT = Path(__file__).parent.parent
FIXTURE = ROOT / "fixtures" / "lhc-wiki"
LEDGER = ROOT / "demo" / "lhc-kb" / "source_ledger.json"
LHC_ORIGIN = ROOT / "fixtures" / "lhc-wiki.origin.json"
ATTENTION_ORIGIN = ROOT / "fixtures" / "attention-wiki.origin.json"


def test_lhc_fixture_ledger_quotes_links_and_raw_provenance():
    state = kb.load(FIXTURE)
    ledger = json.loads(LEDGER.read_text())
    rows = ledger["sources"]
    ingested = {row["id"]: row for row in rows if row["status"] == "ingested"}
    skipped = {row["id"]: row for row in rows if row["status"] == "skipped"}

    assert not state.parse_failures
    assert len(rows) == 12 and len(ingested) == 10 and len(skipped) == 2
    assert len([e for e in state.entities.values() if e.kind == "claim"]) == 6
    assert len([e for e in state.entities.values() if e.kind == "topic"]) == 3
    assert all(row.get("reason") for row in skipped.values())

    for source_id, row in ingested.items():
        stem = kb.sanitize_source_id(source_id)
        raw_path = FIXTURE / "sources" / "raw" / f"{stem}.txt"
        provenance = json.loads(raw_path.with_suffix(".provenance.json").read_text())
        raw = raw_path.read_text()
        assert provenance["source_id"] == source_id
        assert provenance["ref"] == row.get("ingest_ref", row["url"])
        assert provenance["sha256"] == hashlib.sha256(raw.encode()).hexdigest()
        assert state.get("source", source_id) is not None

    for entity in state.entities.values():
        for kind, entity_id in entity.links():
            assert state.get(kind, entity_id) is not None, (
                f"{entity.path} has unresolved {kind}:{entity_id}")
        if entity.kind != "claim":
            continue
        for edge in entity.front.get("evidence", []):
            source_id = edge["source"]
            raw_path = FIXTURE / "sources" / "raw" / (
                f"{kb.sanitize_source_id(source_id)}.txt")
            assert source_id in ingested
            assert edge["quote"] in raw_path.read_text()


def test_lhc_fixture_discloses_authorship_and_full_text_identity_boundary():
    state = kb.load(FIXTURE)
    ledger = json.loads(LEDGER.read_text())
    origin = json.loads(LHC_ORIGIN.read_text())
    artifacts = ledger["full_text_artifacts"]

    authorship = origin["knowledge_layer_authorship"]
    assert authorship["method"] == "single_codex_batch_pass"
    assert authorship["through_epistemic_pr_protocol"] is False
    assert set(authorship["scope"]) == {"claims", "topics"}

    assert len(artifacts) == 1
    assert origin["counts"]["canonical_full_text_sources"] == 2
    assert origin["counts"]["full_text_file_artifacts"] == len(artifacts)
    assert origin["counts"]["raw_sources_with_provenance"] == (
        origin["counts"]["ingested_sources"] + len(artifacts))

    canonical_ids = {row["id"] for row in ledger["sources"]}
    for artifact in artifacts:
        raw_path = ROOT / artifact["raw_path"]
        provenance = json.loads(raw_path.with_suffix(".provenance.json").read_text())
        raw = raw_path.read_text()
        assert artifact["source_id"].startswith("file:")
        assert artifact["canonical_source"] in canonical_ids
        assert artifact["identity_status"] == (
            "pending canonical-ID full-text ingestion support")
        assert artifact["download_ref"].startswith("https://")
        assert provenance["source_id"] == artifact["source_id"]
        assert provenance["ref"] == artifact["download_ref"]
        assert provenance["sha256"] == artifact["raw_sha256"]
        assert provenance["retrieval_sha256"] == artifact["download_sha256"]
        assert artifact["raw_sha256"] == hashlib.sha256(raw.encode()).hexdigest()
        assert len(raw) > 10_000

    rows = {row["id"]: row for row in ledger["sources"]}
    for source_id in ("arxiv:0806.3381", "arxiv:0808.1415"):
        row = rows[source_id]
        raw_path = FIXTURE / "sources" / "raw" / (
            f"{kb.sanitize_source_id(source_id)}.txt")
        provenance = json.loads(raw_path.with_suffix(".provenance.json").read_text())
        assert row["ingest_scope"] == "full_text"
        assert row["ingest_ref"].startswith("https://arxiv.org/pdf/")
        assert provenance["source_id"] == source_id
        assert provenance["ref"] == row["ingest_ref"]
        assert provenance["retrieval_sha256"] == row["retrieval_sha256"]
        assert len(raw_path.read_text()) > 40_000

    plaga = state.get("claim", "plaga-metastable-scenario-is-contested")
    assert plaga is not None
    summary = plaga.front["resolution"]["summary"]
    assert "not because any of their technical conclusions are incorrect" in summary
    assert "publication-status vote" in summary

    casadio = state.get("source", "arxiv:hep-th/0110255")
    assert casadio is not None
    assert casadio.front["authors"] == ["Casadio, R.", "Harms, B."]
    assert casadio.front["year"] == 2002
    assert "doi" not in casadio.front
    plaga_raw = (FIXTURE / "sources" / "raw" / "arxiv-0808.1415.txt").read_text()
    assert "R.Casadio, B.Harms" in plaga_raw
    assert "[hep-th/0110255]" in plaga_raw


def test_cern_retry_notes_and_attention_stub_prior_art_are_explicit():
    ledger = json.loads(LEDGER.read_text())
    rows = {row["id"]: row for row in ledger["sources"]}

    predecessor = rows["cern:2003-001"]
    spc = rows["cern:spc-lsag-2008"]
    assert predecessor["status"] == "skipped"
    assert spc["status"] == "skipped"
    assert any("anti-bot challenge" in attempt["result"]
               for attempt in predecessor["attempts"])
    assert any("did not resolve" in attempt["result"]
               for attempt in predecessor["attempts"])
    assert any("file:epr-w6-cern-spc-fulltext" in attempt["result"]
               for attempt in spc["attempts"])

    attention_origin = json.loads(ATTENTION_ORIGIN.read_text())
    disclosure = attention_origin["stub_topic_disclosure"]
    assert "maturity: stub" in disclosure
    assert "external prior art" in disclosure


def test_retained_doi_metadata_is_present_in_bound_ingest_bytes():
    state = kb.load(FIXTURE)
    ledger = json.loads(LEDGER.read_text())
    origin = json.loads(LHC_ORIGIN.read_text())

    assert "exact string" in origin["doi_policy"]

    def bound_bytes(source_id):
        stem = kb.sanitize_source_id(source_id)
        raw_path = FIXTURE / "sources" / "raw" / f"{stem}.txt"
        provenance_path = raw_path.with_suffix(".provenance.json")
        return "\n".join(
            path.read_text() for path in (raw_path, provenance_path)
            if path.exists())

    for entity in state.entities.values():
        if entity.kind == "source" and entity.front.get("doi"):
            assert entity.front["doi"] in bound_bytes(entity.id)

    for row in ledger["sources"]:
        if row.get("doi"):
            assert row["doi"] in bound_bytes(row["id"])
