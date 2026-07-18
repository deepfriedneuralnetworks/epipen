"""Every fixture raw payload remains byte-bound to its provenance sidecar."""

import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures"


def test_all_fixture_raw_sources_have_matching_sha256_provenance():
    raw_paths = sorted(FIXTURES.rglob("*.txt"))
    assert len(raw_paths) == 26
    for raw_path in raw_paths:
        provenance_path = raw_path.with_suffix(".provenance.json")
        assert provenance_path.is_file(), raw_path
        provenance = json.loads(provenance_path.read_text())
        assert provenance["sha256"] == hashlib.sha256(
            raw_path.read_bytes()
        ).hexdigest(), raw_path
        assert provenance["source_id"]
        assert provenance["ref"]
        assert provenance["retrieved_at"]

    metadata_paths = sorted(FIXTURES.rglob("*.atom.xml"))
    assert len(metadata_paths) == 2
    for metadata_path in metadata_paths:
        provenance_path = metadata_path.with_suffix(".provenance.json")
        assert provenance_path.is_file(), metadata_path
        provenance = json.loads(provenance_path.read_text())
        payload = metadata_path.read_bytes()
        assert provenance["sha256"] == hashlib.sha256(payload).hexdigest()
        assert provenance["bytes"] == len(payload)
        assert provenance["ref"]
        assert provenance["retrieved_at"]
