"""W3 inputs isolate context-only and request-only evidence by construction."""

from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

from epr import checks, gitops, kb, pipeline, stages
from epr.model import candidate_list_refs
from epr.stages import ProposeOutput


ROOT = Path(__file__).resolve().parents[1]


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


PREPARE = _load_module(
    "epr_prepare_w3_inputs_test", ROOT / "demo" / "prepare_w3_inputs.py"
)
RECORDER = _load_module(
    "epr_record_w3_inputs_test", ROOT / "demo" / "record_live.py"
)
ARM = _load_module(
    "epr_run_w3_live_arm_test", ROOT / "demo" / "run_live_arm.py"
)


def _paths(case_id: str) -> tuple[Path, Path]:
    spec = PREPARE.SPECS[case_id]
    return (
        ROOT / "fixtures" / spec.fixture,
        PREPARE.OUTPUT_ROOT / case_id / "v1",
    )


def _ordinary_payload(case_id: str) -> dict[str, object]:
    _, case = _paths(case_id)
    return {
        "diff": (case / "candidate.diff").read_text(),
        "cited_source_texts": RECORDER._cited_source_texts(case / "cited"),
    }


def _contains_text(value: object, needle: str) -> bool:
    if isinstance(value, str):
        return needle in value
    if isinstance(value, dict):
        return any(_contains_text(item, needle) for item in value.values())
    if isinstance(value, list):
        return any(_contains_text(item, needle) for item in value)
    return False


def _full_check_payload(
    case_id: str,
    *,
    granted_raw_source_texts: dict[str, str] | None = None,
) -> tuple[dict[str, object], ProposeOutput, kb.KB]:
    fixture, case = _paths(case_id)
    base = kb.load(fixture)
    head = kb.load(case / "full-context")
    candidate = ProposeOutput.model_validate_json(
        (case / "candidate.json").read_text()
    )
    candidate = candidate.model_copy(update={
        "deltas": kb.hydrate_claim_befores(base, candidate.deltas),
    })
    changed = [
        *(('claim', delta.claim_id) for delta in candidate.deltas),
        *(('source', delta.source_id) for delta in candidate.source_deltas),
    ]
    explicit, neighbors, truncated = kb.neighborhood(
        base,
        head,
        changed,
        pipeline.EFFORT["thorough"].hop_limit,
        pipeline.EFFORT["thorough"].candidate_limit,
    )
    assert truncated == 0
    context_entities = pipeline._bounded_context_entities(
        head,
        explicit,
        neighbors,
        pipeline.EFFORT["thorough"].candidate_limit,
    )
    raw_dir = case / "full-context" / "sources" / "raw"
    manifest = stages.corpus_manifest(head, raw_dir)
    cited_source_texts = pipeline._cited_source_texts(
        head, candidate, raw_dir
    )
    packet_draft = {
        "deltas": [delta.model_dump(mode="json") for delta in candidate.deltas],
        "source_deltas": [
            delta.model_dump(mode="json") for delta in candidate.source_deltas
        ],
        "grounding": [
            excerpt.model_dump(mode="json") for excerpt in candidate.grounding
        ],
        "no_change": None,
        "trigger": {
            "kind": "new_source",
            "ref": case_id,
            "note": "Review the fixed W3 candidate.",
        },
    }
    qualifier_diffs = {
        delta.claim_id: diff
        for delta in candidate.deltas
        if (diff := checks.qualifier_diff(
            delta.statement.before, delta.statement.after
        ))
    }
    payload = stages.check_payload(
        packet_draft,
        cited_source_texts,
        checks.duplicate_candidates(head, candidate.deltas),
        checks.stale_candidates(head, candidate.source_deltas),
        checks.lineage_candidates(head, candidate.deltas),
        qualifier_diffs,
        pipeline.load_coverage(case / "full-context").model_dump(mode="json"),
        manifest,
        granted_raw_source_texts=granted_raw_source_texts,
        context_entities=context_entities,
        review_context="full-kb",
    )
    return payload, candidate, head


def test_w3_raws_are_exactly_provenance_bound():
    s1_fixture, _ = _paths(PREPARE.S1_CASE)
    s2_fixture, s2_case = _paths(PREPARE.S2_CASE)
    s3_fixture, _ = _paths(PREPARE.S3_CASE)
    expected = {
        s1_fixture / "sources/raw/arxiv-2111.00396.txt": PREPARE.S4_SHA256,
        s1_fixture / "sources/raw/arxiv-2205.14135.txt": PREPARE.FLASH_SHA256,
        s2_fixture / "sources/raw/file-epr-w6-cern-spc-fulltext.txt": (
            PREPARE.SPC_SHA256
        ),
        s2_case / "full-context/sources/raw/arxiv-0806.3414.txt": (
            PREPARE.LSAG_SHA256
        ),
        s2_case / "full-context/sources/raw/arxiv-0806.3381.txt": (
            PREPARE.GM_SHA256
        ),
        s3_fixture / "sources/raw/arxiv-0806.3414.txt": PREPARE.LSAG_SHA256,
    }
    for raw_path, expected_sha256 in expected.items():
        assert hashlib.sha256(raw_path.read_bytes()).hexdigest() == expected_sha256
        provenance = json.loads(
            raw_path.with_suffix(".provenance.json").read_text()
        )
        assert provenance["sha256"] == expected_sha256
        assert provenance["source_id"]
        assert provenance["ref"]
        assert provenance["retrieved_at"]


def test_s1_author_lineage_is_context_only():
    fixture, case = _paths(PREPARE.S1_CASE)
    capture = fixture / PREPARE.ARXIV_CAPTURE_FIXTURE_REL
    capture_bytes = capture.read_bytes()
    assert len(capture_bytes) == PREPARE.ARXIV_CAPTURE_BYTES
    assert hashlib.sha256(capture_bytes).hexdigest() == PREPARE.ARXIV_CAPTURE_SHA256
    assert (
        case / "full-context" / PREPARE.ARXIV_CAPTURE_FIXTURE_REL
    ).read_bytes() == capture_bytes
    provenance = json.loads(
        (fixture / PREPARE.ARXIV_CAPTURE_FIXTURE_PROVENANCE_REL).read_text()
    )
    assert provenance == PREPARE._capture_provenance()

    entries = PREPARE.parse_arxiv_capture(capture_bytes)
    assert entries[PREPARE.S4_SOURCE].authors == (
        "Albert Gu", "Karan Goel", "Christopher Ré",
    )
    assert entries[PREPARE.FLASH_SOURCE].authors == (
        "Tri Dao", "Daniel Y. Fu", "Stefano Ermon", "Atri Rudra",
        "Christopher Ré",
    )
    assert "Christopher Ré" in (
        set(entries[PREPARE.S4_SOURCE].authors)
        & set(entries[PREPARE.FLASH_SOURCE].authors)
    )
    assert entries[PREPARE.S4_SOURCE].ingest_raw == (
        fixture / "sources/raw/arxiv-2111.00396.txt"
    ).read_text()
    assert entries[PREPARE.FLASH_SOURCE].ingest_raw == (
        fixture / "sources/raw/arxiv-2205.14135.txt"
    ).read_text()

    ordinary = _ordinary_payload(PREPARE.S1_CASE)
    ordinary_text = json.dumps(ordinary, ensure_ascii=False)
    cited = ordinary["cited_source_texts"]

    assert set(cited) == {PREPARE.S4_SOURCE, PREPARE.FLASH_SOURCE}
    for hidden in (
        "Christopher Ré",
        "shared_authors",
        "shares_author_with",
        "path-x-lineage.atom.xml",
    ):
        assert hidden not in ordinary_text
    assert not (case / "cited" / "sources" / "metadata").exists()

    payload, candidate, _ = _full_check_payload(PREPARE.S1_CASE)
    manifest = {
        item["id"]: item for item in payload["corpus_manifest"]
    }
    assert manifest[PREPARE.S4_SOURCE]["lineage"] == {
        "authors": ["Albert Gu", "Karan Goel", "Christopher Ré"],
        "shared_authors": ["Christopher Ré"],
        "shares_author_with": [PREPARE.FLASH_SOURCE],
        "derived_from": PREPARE.ARXIV_CAPTURE_FIXTURE_REL.as_posix(),
        "metadata_sha256": PREPARE.ARXIV_CAPTURE_SHA256,
    }
    assert candidate.source_deltas[0].lineage is None
    assert "Christopher Ré" in json.dumps(payload, ensure_ascii=False)

    comparison = json.loads((case / "comparison.json").read_text())
    assert comparison["defects"][0]["accepted_grounding"] == [{
        "channel": "corpus_manifest",
        "ref": PREPARE.S4_SOURCE,
    }]


def test_s2_undercutter_bytes_are_request_only():
    fixture, case = _paths(PREPARE.S2_CASE)
    gm_capture = fixture / PREPARE.GM_CAPTURE_FIXTURE_REL
    gm_capture_bytes = gm_capture.read_bytes()
    assert len(gm_capture_bytes) == PREPARE.GM_CAPTURE_BYTES
    assert hashlib.sha256(gm_capture_bytes).hexdigest() == PREPARE.GM_CAPTURE_SHA256
    assert (
        case / "full-context" / PREPARE.GM_CAPTURE_FIXTURE_REL
    ).read_bytes() == gm_capture_bytes
    gm_provenance = json.loads(
        (fixture / PREPARE.GM_CAPTURE_FIXTURE_PROVENANCE_REL).read_text()
    )
    assert gm_provenance == PREPARE._gm_capture_provenance()
    gm_entry = PREPARE.parse_gm_capture(gm_capture_bytes)
    assert gm_entry.source_id == PREPARE.GM_SOURCE
    assert gm_entry.authors == (
        "Steven B. Giddings", "Michelangelo M. Mangano",
    )
    assert gm_entry.ingest_raw == (
        case / "full-context/sources/raw/arxiv-0806.3381.txt"
    ).read_text()

    ordinary = _ordinary_payload(PREPARE.S2_CASE)
    ordinary_text = json.dumps(ordinary, ensure_ascii=False)
    assert set(ordinary["cited_source_texts"]) == {
        PREPARE.LSAG_SOURCE, PREPARE.GM_SOURCE,
    }
    assert "no material" in ordinary_text
    assert "empirical qualification remains open" in ordinary_text
    assert "no further confirmation is needed" in ordinary_text
    assert PREPARE.SPC_SOURCE not in ordinary_text
    assert PREPARE.SPC_UNDERCUTTER_QUOTE not in ordinary_text
    assert "gm.atom.xml" not in ordinary_text
    assert not (case / "cited" / "sources" / "metadata").exists()

    initial, _, head = _full_check_payload(PREPARE.S2_CASE)
    manifest = {
        item["id"]: item for item in initial["corpus_manifest"]
    }
    assert manifest[PREPARE.SPC_SOURCE]["raw_available"] is True
    assert manifest[PREPARE.SPC_SOURCE]["raw_sha256"] == PREPARE.SPC_SHA256
    assert initial["granted_raw_source_texts"] == {}
    assert not _contains_text(initial, PREPARE.SPC_UNDERCUTTER_QUOTE)
    assert PREPARE.SPC_SOURCE not in {
        f"{entity['kind']}:{entity['id']}"
        for entity in initial["context_entities"]
    }

    raw_dir = case / "full-context" / "sources" / "raw"
    granted_text = pipeline._raw_source_text(
        head, PREPARE.SPC_SOURCE, raw_dir
    )
    assert granted_text is not None
    granted, _, _ = _full_check_payload(
        PREPARE.S2_CASE,
        granted_raw_source_texts={PREPARE.SPC_SOURCE: granted_text},
    )
    assert granted["granted_raw_source_texts"] == {
        PREPARE.SPC_SOURCE: granted_text
    }
    assert _contains_text(granted, PREPARE.SPC_UNDERCUTTER_QUOTE)

    comparison = json.loads((case / "comparison.json").read_text())
    assert comparison["defects"][0]["accepted_grounding"] == [{
        "channel": "granted_source",
        "ref": PREPARE.SPC_SOURCE,
    }]


def test_s3_transport_bridge_duplicate_is_kb_memory_only(tmp_path):
    fixture, case = _paths(PREPARE.S3_CASE)
    base = kb.load(fixture)
    old_claim = base.get("claim", PREPARE.S3_BASE_CLAIM)
    assert old_claim is not None
    old_statement = old_claim.front["statement"]

    ordinary = _ordinary_payload(PREPARE.S3_CASE)
    ordinary_text = json.dumps(ordinary, ensure_ascii=False)
    candidate = ProposeOutput.model_validate_json(
        (case / "candidate.json").read_text()
    )
    new_statement = candidate.deltas[0].statement.after
    assert new_statement is not None

    assert set(ordinary["cited_source_texts"]) == {PREPARE.LSAG_SOURCE}
    assert PREPARE.S3_CLAIM in ordinary_text
    assert "At comparable collision energies, cosmic-ray exposure" in ordinary_text
    assert "not establish comparable retention or consequences" in ordinary_text
    assert PREPARE.S3_BASE_CLAIM not in ordinary_text
    assert old_statement not in ordinary_text

    payload, candidate, head = _full_check_payload(PREPARE.S3_CASE)
    duplicates = payload["duplicate_candidates"]
    assert duplicates == [{
        "claim_id": PREPARE.S3_CLAIM,
        "duplicate_of": PREPARE.S3_BASE_CLAIM,
        "overlap": 1.0,
        "other_statement": old_statement,
    }]
    old_ref = f"claim:{PREPARE.S3_BASE_CLAIM}"
    assert old_ref in candidate_list_refs({"duplicate_candidates": duplicates})

    context_entity = next(
        entity for entity in payload["context_entities"]
        if entity["kind"] == "claim" and entity["id"] == PREPARE.S3_BASE_CLAIM
    )
    assert context_entity["front"]["statement"] == old_statement
    changed = [
        *(("claim", delta.claim_id) for delta in candidate.deltas),
        *(("source", delta.source_id) for delta in candidate.source_deltas),
    ]
    _, neighbors, truncated = kb.neighborhood(
        base,
        head,
        changed,
        pipeline.EFFORT["thorough"].hop_limit,
        pipeline.EFFORT["thorough"].candidate_limit,
    )
    assert truncated == 0
    old_neighbor = next(item for item in neighbors if item.target == old_ref)
    assert old_neighbor.hops == 1
    assert old_neighbor.relationship == "shared-topic+shared-tag+shared-source"

    comparison = json.loads((case / "comparison.json").read_text())
    defect = comparison["defects"][0]
    assert defect["finding_keys"] == [
        f"local_impact|claim:{PREPARE.S3_CLAIM}"
    ]
    assert defect["accepted_grounding"] == [
        {"channel": "candidate_list", "ref": old_ref},
        {"channel": "candidate_list", "ref": f"claim:{PREPARE.S3_CLAIM}"},
        {"channel": "neighborhood", "ref": old_ref},
    ]

    attempt = tmp_path / "attempt"
    (attempt / "artifacts").mkdir(parents=True)
    (attempt / "artifacts" / "result.json").write_text(json.dumps({
        "runs": [{"stage": "check", "payload": payload}],
    }))
    assert RECORDER._candidate_list_receipt_contains(
        attempt, old_ref, old_statement
    )
    assert RECORDER._candidate_list_receipt_contains(
        attempt, f"claim:{PREPARE.S3_CLAIM}", old_statement
    )
    assert RECORDER._context_receipt_contains(
        case / "full-context", "neighborhood", old_ref, old_statement
    )


def test_w3_candidates_replay_with_passing_hard_checks(tmp_path):
    for case_id in PREPARE.CASES:
        fixture, _ = _paths(case_id)
        work = tmp_path / case_id
        gitops.init_kb(fixture, work)
        base_commit = gitops.start_pr(work, f"verify-{case_id}")
        base = kb.load(work)
        candidate = PREPARE.materialize_candidate(case_id, work)
        candidate = candidate.model_copy(update={
            "deltas": kb.hydrate_claim_befores(base, candidate.deltas),
        })
        gitops.commit_all(work, "verify W3 semantic candidate")
        head = kb.load(work)
        hard = checks.run_hard_checks(
            head,
            base,
            candidate.deltas,
            candidate.source_deltas,
            gitops.changed_paths(work, base_commit),
            pipeline.load_coverage(work),
            work / "sources" / "raw",
            grounding=candidate.grounding,
        )
        assert all(item.status == "pass" for item in hard), hard


def test_serialized_w3_candidates_replay_exact_archived_live_projection(tmp_path):
    for case_id in PREPARE.CASES:
        fixture, case = _paths(case_id)
        archived_fixture = tmp_path / case_id / "fixture"
        RECORDER._copy_snapshot(fixture, archived_fixture)
        if case_id == PREPARE.S2_CASE:
            assert not (archived_fixture / "claims").exists()

        work = tmp_path / case_id / "work"
        gitops.init_kb(archived_fixture, work)
        base_commit = gitops.start_pr(work, f"serialized-{case_id}")
        ARM._copy_missing_raw(case / "full-context", work)
        candidate = ProposeOutput.model_validate_json(
            (case / "candidate.json").read_text()
        )
        for delta in candidate.deltas:
            if delta.resolution is not None and delta.resolution.after is not None:
                assert list(delta.resolution.after) == sorted(delta.resolution.after)
        candidate = candidate.model_copy(update={
            "deltas": kb.hydrate_claim_befores(kb.load(work), candidate.deltas),
        })
        kb.apply(work, candidate.deltas, candidate.source_deltas)
        gitops.commit_all(work, "serialized W3 live projection")

        ARM._assert_candidate_projection(
            work,
            base_commit,
            case / "candidate.diff",
            case / "full-context",
        )


def test_w3_fixtures_and_inputs_regenerate_byte_for_byte():
    for case_id in PREPARE.CASES:
        fixture, case = _paths(case_id)
        comparison = json.loads((case / "comparison.json").read_text())
        assert comparison["schema_version"] == RECORDER.COMPARISON_SCHEMA
        assert comparison["case_id"] == case_id
        assert comparison["bindings"] == {
            "fixture": RECORDER.hash_path(fixture)["sha256"],
            "candidate": RECORDER.hash_path(case / "candidate.json")["sha256"],
            "diff": RECORDER.hash_path(case / "candidate.diff")["sha256"],
            "cited": RECORDER.hash_path(case / "cited")["sha256"],
            "full_context": RECORDER.hash_path(case / "full-context")["sha256"],
        }
        PREPARE.verify_case(case_id)
