"""Verify the living Eggs KB's on-disk evidence and navigation contract."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from epr import kb as kb_mod


KB = Path(__file__).resolve().parents[1]
ROOT = Path(__file__).resolve().parents[3]
LEDGER = KB / "discovery-ledger.json"
ORIGIN = ROOT / "kbs" / "eggs.origin.json"


def main() -> None:
    state = kb_mod.load(KB)
    ledger = json.loads(LEDGER.read_text())
    origin = json.loads(ORIGIN.read_text())
    rows = ledger["sources"]
    ingested = {row["id"]: row for row in rows if row["status"] == "ingested"}
    skipped = [row for row in rows if row["status"] == "skipped"]

    assert not state.parse_failures, state.parse_failures
    claims = state.claims()
    sources = [entity for entity in state.entities.values()
               if entity.kind == "source"]
    topics = [entity for entity in state.entities.values()
              if entity.kind == "topic"]

    for entity in state.entities.values():
        for kind, entity_id in entity.links():
            assert state.get(kind, entity_id) is not None, (
                f"{entity.path} has unresolved {kind}:{entity_id}"
            )

    source_ids = {source.id for source in sources}
    assert source_ids == set(ingested), (
        f"source/ledger mismatch: records={sorted(source_ids)} "
        f"ledger={sorted(ingested)}"
    )
    for source in sources:
        assert source.front.get("url"), f"missing URL: {source.id}"
        raw_path = KB / "sources" / "raw" / (
            f"{kb_mod.sanitize_source_id(source.id)}.txt"
        )
        provenance_path = raw_path.with_suffix(".provenance.json")
        assert raw_path.is_file(), raw_path
        assert provenance_path.is_file(), provenance_path
        raw = raw_path.read_text()
        digest = hashlib.sha256(raw_path.read_bytes()).hexdigest()
        provenance = json.loads(provenance_path.read_text())
        row = ingested[source.id]
        assert provenance.get("source_id") == source.id
        assert provenance.get("ref")
        assert provenance.get("retrieved_at")
        assert provenance.get("sha256") == digest == row["raw_sha256"]
        assert ROOT / row["raw_path"] == raw_path
        assert ROOT / row["provenance_path"] == provenance_path
        assert ROOT / row["source_path"] == KB / source.path
        assert all(token in raw for token in row["identifiers"]), source.id
        for key in ("doi", "pmid", "pmcid"):
            if key in source.front:
                assert str(source.front[key]) in raw, f"{source.id}: {key}"

    raw_stems = {path.stem for path in (KB / "sources" / "raw").glob("*.txt")}
    provenance_stems = {
        path.name.removesuffix(".provenance.json")
        for path in (KB / "sources" / "raw").glob("*.provenance.json")
    }
    assert raw_stems == provenance_stems

    for claim in claims:
        for edge in claim.front.get("evidence", []):
            raw_path = KB / "sources" / "raw" / (
                f"{kb_mod.sanitize_source_id(edge['source'])}.txt"
            )
            assert edge["quote"] in raw_path.read_text(), (
                f"non-verbatim quote: {claim.id} <- {edge['source']}"
            )

    counts = origin["counts"]
    assert counts["discovered_sources"] == len(rows)
    assert counts["ingested_sources"] == len(ingested)
    assert counts["skipped_sources"] == len(skipped)
    assert counts["discovered_sources"] == (
        counts["ingested_sources"] + counts["skipped_sources"]
    )
    assert counts["source_records"] == len(sources)
    assert counts["raw_sources_with_provenance"] == len(raw_stems)
    assert counts["claims"] == len(claims)
    assert counts["topics"] == len(topics)
    assert all(state.get("claim", claim_id) for claim_id in origin["start_here"])
    assert origin["knowledge_layer_authorship"][
        "through_epistemic_pr_protocol"
    ] is False
    assert not list(KB.rglob(".epistemic"))
    assert not list(KB.rglob(".git"))

    print(json.dumps({
        "parse_failures": 0,
        "unresolved_links": 0,
        "non_verbatim_quotes": 0,
        "claims": len(claims),
        "sources": len(sources),
        "topics": len(topics),
        "skipped_discovery_rows": len(skipped),
        "raw_sources_with_provenance": len(raw_stems),
        "start_here": origin["start_here"],
    }, indent=2))


if __name__ == "__main__":
    main()
