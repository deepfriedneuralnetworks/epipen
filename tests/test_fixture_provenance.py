"""Every fixture raw payload remains byte-bound to its provenance sidecar."""

import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures"


def test_all_fixture_raw_sources_have_matching_sha256_provenance():
    raw_paths = sorted(FIXTURES.glob("*/sources/raw/*.txt"))
    provenance_paths = sorted(
        FIXTURES.glob("*/sources/raw/*.provenance.json")
    )

    assert raw_paths
    assert {path.with_suffix("") for path in raw_paths} == {
        path.with_suffix("").with_suffix("") for path in provenance_paths
    }
    for raw_path in raw_paths:
        provenance_path = raw_path.with_suffix(".provenance.json")
        provenance = json.loads(provenance_path.read_text())
        assert provenance["sha256"] == hashlib.sha256(
            raw_path.read_bytes()
        ).hexdigest(), raw_path
        assert provenance["source_id"]
        assert provenance["ref"]
        assert provenance["retrieved_at"]
