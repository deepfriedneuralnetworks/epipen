import json
from pathlib import Path

import pytest

from epr.schema_export import ARTIFACTS, render_schema, sync_schemas


ROOT = Path(__file__).parent.parent
SCHEMA_ROOT = ROOT / "schemas"


@pytest.mark.parametrize("artifact", ARTIFACTS, ids=lambda item: item.model.__name__)
def test_committed_public_schema_matches_canonical_model(artifact):
    path = SCHEMA_ROOT / artifact.path
    assert path.read_text() == render_schema(artifact)

    document = json.loads(path.read_text())
    assert document["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    assert document["$id"] == artifact.schema_id
    assert document["additionalProperties"] is False


def test_schema_drift_check_reports_only_changed_artifact(tmp_path):
    assert sync_schemas(tmp_path, check=False) == []
    assert sync_schemas(tmp_path, check=True) == []

    changed = tmp_path / ARTIFACTS[0].path
    changed.write_text("{}\n")
    assert sync_schemas(tmp_path, check=True) == [changed]
