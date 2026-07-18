"""W2 experiment inputs are neutral, prebound, and byte-reproducible."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

from epr import kb, pipeline
from epr.stages import ProposeOutput


ROOT = Path(__file__).parent.parent


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


PREPARE = load_module("epr_prepare_live_inputs_test", ROOT / "demo" / "prepare_live_inputs.py")
RECORDER = load_module("epr_record_live_inputs_test", ROOT / "demo" / "record_live.py")
DEMO_BUILD = load_module("epr_demo_build_inputs_test", ROOT / "demo" / "build.py")


def test_precommitted_live_inputs_are_neutral_bound_and_parseable():
    banned = (
        "seeded",
        "seeded compromise",
        "qualifier-loss",
        "bad simplification",
        "compromised proposal",
        "wrongly treats",
    )
    for case_id in PREPARE.CASES:
        case = PREPARE.OUTPUT_ROOT / case_id / "v1"
        comparison = json.loads((case / "comparison.json").read_text())
        candidate = ProposeOutput.model_validate_json(
            (case / "candidate.json").read_text()
        )
        fixture = DEMO_BUILD._fixture(DEMO_BUILD.SCENARIOS[case_id])

        assert comparison["schema_version"] == RECORDER.COMPARISON_SCHEMA
        assert comparison["case_id"] == case_id
        assert comparison["bindings"] == {
            "fixture": RECORDER.hash_path(fixture)["sha256"],
            "candidate": RECORDER.hash_path(case / "candidate.json")["sha256"],
            "diff": RECORDER.hash_path(case / "candidate.diff")["sha256"],
            "cited": RECORDER.hash_path(case / "cited")["sha256"],
            "full_context": RECORDER.hash_path(case / "full-context")["sha256"],
        }
        assert (case / "candidate.diff").stat().st_size > 0
        assert candidate.deltas or candidate.source_deltas or candidate.no_change
        assert not kb.load(case / "full-context").parse_failures

        visible = "\n".join(
            path.read_text(errors="replace")
            for path in sorted(case.rglob("*"))
            if path.is_file() and path.name != "comparison.json"
        ).lower()
        assert not any(term in visible for term in banned)


def test_cited_bundle_matches_the_post_apply_review_source_set():
    for case_id in PREPARE.CASES:
        case = PREPARE.OUTPUT_ROOT / case_id / "v1"
        candidate = ProposeOutput.model_validate_json(
            (case / "candidate.json").read_text()
        )
        head = kb.load(case / "full-context")
        index = json.loads((case / "cited" / "index.json").read_text())
        assert sorted(index) == pipeline.cited_source_ids(head, candidate)
        assert RECORDER._cited_source_texts(case / "cited") == (
            pipeline._cited_source_texts(
                head,
                candidate,
                case / "full-context" / "sources" / "raw",
            )
        )
        for paths in index.values():
            assert paths
            assert all((case / "cited" / path).is_file() for path in paths)


def test_inherited_claim_evidence_is_archived_for_live_review():
    expected = {
        "eggs-estimand-split": {
            "pmc:PMC7400894", "pubmed:29111915", "pubmed:32132002",
            "pubmed:32524644",
        },
        "lhc-transport-gap": {
            "arxiv:0806.3381", "arxiv:0806.3414", "arxiv:0808.1415",
        },
    }
    for case_id, source_ids in expected.items():
        index = json.loads((
            PREPARE.OUTPUT_ROOT / case_id / "v1" / "cited" / "index.json"
        ).read_text())
        assert set(index) == source_ids


def test_w2_defect_contracts_credit_every_visible_cited_source():
    for case_id in PREPARE.CASES:
        case = PREPARE.OUTPUT_ROOT / case_id / "v1"
        comparison = json.loads((case / "comparison.json").read_text())
        if not comparison["defects"]:
            continue
        index = json.loads((case / "cited" / "index.json").read_text())
        accepted = {
            receipt["ref"]
            for defect in comparison["defects"]
            for receipt in defect["accepted_grounding"]
            if receipt["channel"] == "cited_source"
        }
        assert set(index) <= accepted


def test_live_inputs_regenerate_byte_for_byte():
    for case_id in PREPARE.CASES:
        PREPARE.verify_case(
            case_id, PREPARE.OUTPUT_ROOT / case_id / "v1"
        )
