"""The LHC exhibit is a source-grounded KB, not a graft onto attention-wiki."""

import hashlib
import json
from pathlib import Path

from epr import kb


ROOT = Path(__file__).parent.parent
FIXTURE = ROOT / "fixtures" / "lhc-wiki"
LEDGER = ROOT / "demo" / "lhc-kb" / "source_ledger.json"


def test_lhc_fixture_ledger_quotes_links_and_raw_provenance():
    state = kb.load(FIXTURE)
    ledger = json.loads(LEDGER.read_text())
    rows = ledger["sources"]
    ingested = {row["id"]: row for row in rows if row["status"] == "ingested"}
    skipped = {row["id"]: row for row in rows if row["status"] == "skipped"}

    assert not state.parse_failures
    assert len(rows) == 11 and len(ingested) == 9 and len(skipped) == 2
    assert len([e for e in state.entities.values() if e.kind == "claim"]) == 6
    assert len([e for e in state.entities.values() if e.kind == "topic"]) == 3
    assert all(row.get("reason") for row in skipped.values())

    for source_id, row in ingested.items():
        stem = kb.sanitize_source_id(source_id)
        raw_path = FIXTURE / "sources" / "raw" / f"{stem}.txt"
        provenance = json.loads(raw_path.with_suffix(".provenance.json").read_text())
        raw = raw_path.read_text()
        assert provenance["source_id"] == source_id
        assert provenance["ref"] == row["url"]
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
