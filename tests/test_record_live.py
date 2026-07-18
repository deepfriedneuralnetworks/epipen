"""Current live evidence is strict, append-only, blinded, and input-bound."""

from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import os
import shutil
import sys
from pathlib import Path
from typing import Any, Mapping

import pytest

from epr.model import RunAttempt, RunRecord
from epr.runner import RunnerResult, build_prompt
from epr.stages import (
    AdversaryOutput,
    BaselineFinding,
    BaselineReview,
    CheckPassOutput,
    FAMILIES,
    FindingOut,
    ImpactOutput,
    ProposeOutput,
    prompt_text,
    prompt_version,
)


ROOT = Path(__file__).resolve().parents[1]
CASE_ID = "novel-case"


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


record_live = _load_module("epr_record_live_test", ROOT / "demo" / "record_live.py")
live_helpers = _load_module("epr_live_arm_helpers", ROOT / "tests" / "test_live_arm.py")


def dump(path: Path, value: object) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True))
    return path


def _json_hash(value: object) -> str:
    return hashlib.sha256(json.dumps(
        value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"),
    ).encode()).hexdigest()


def _comparison(
    path: Path,
    paths: Mapping[str, Path],
    *,
    defects: list[dict[str, Any]] | None = None,
    case_id: str = CASE_ID,
    marker: str | None = None,
) -> Path:
    value: dict[str, Any] = {
        "schema_version": record_live.COMPARISON_SCHEMA,
        "case_id": case_id,
        "bindings": {
            name: record_live.hash_path(paths[name])["sha256"]
            for name in ("fixture", "candidate", "diff", "cited", "full_context")
        },
        "defects": defects or [],
    }
    if marker is not None:
        value["hidden_marker"] = marker
    return dump(path, value)


def basic_inputs(
    tmp_path: Path,
    *,
    defects: list[dict[str, Any]] | None = None,
    marker: str | None = None,
) -> dict[str, Path]:
    fixture = tmp_path / "fixture"
    (fixture / "claims").mkdir(parents=True)
    (fixture / "claims" / "memory.md").write_text(
        "KB memory that ordinary review cannot see.\n"
    )
    candidate = dump(tmp_path / "candidate.json", {"claim": "candidate"})
    diff = tmp_path / "candidate.diff"
    diff.write_text("-old statement\n+new statement\n")
    cited = tmp_path / "cited"
    raw = cited / "sources" / "raw" / "source-one.txt"
    raw.parent.mkdir(parents=True)
    raw.write_text("A cited source quote.\n")
    metadata = cited / "sources" / "source-one.md"
    metadata.write_text("lineage: hidden-kb-memory\n")
    dump(cited / "index.json", {"source:one": [
        "sources/source-one.md", "sources/raw/source-one.txt",
    ]})
    full_context = tmp_path / "full-context"
    full_context.mkdir()
    (full_context / "undercutter.txt").write_text("The uncited KB undercutter.\n")
    paths = {
        "fixture": fixture,
        "candidate": candidate,
        "diff": diff,
        "cited": cited,
        "full_context": full_context,
    }
    paths["comparison"] = _comparison(
        tmp_path / "comparison.json", paths, defects=defects, marker=marker
    )
    return paths


def test_directory_hash_and_snapshot_exclude_local_housekeeping(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    (source / "recorded.txt").write_text("committed input\n")
    (source / ".DS_Store").write_bytes(b"machine one")
    nested = source / "nested"
    nested.mkdir()
    (nested / ".DS_Store").write_bytes(b"nested machine data")
    cache = source / "__pycache__"
    cache.mkdir()
    (cache / "module.pyc").write_bytes(b"local bytecode")
    (source / "module.pyo").write_bytes(b"optimized bytecode")
    metadata = source / ".git"
    metadata.mkdir()
    (metadata / "index").write_bytes(b"local repository state")

    expected = record_live.hash_path(source)
    (source / ".DS_Store").write_bytes(b"machine two")
    (nested / ".DS_Store").write_bytes(b"different nested data")
    (cache / "module.pyc").write_bytes(b"different bytecode")
    assert record_live.hash_path(source) == expected
    assert expected["algorithm"] == "sha256-tree-v2"
    assert expected["files"] == 1

    snapshot = tmp_path / "snapshot"
    record_live._copy_snapshot(source, snapshot)
    assert (snapshot / "recorded.txt").read_text() == "committed input\n"
    assert not (snapshot / ".DS_Store").exists()
    assert not (snapshot / "nested" / ".DS_Store").exists()
    assert not (snapshot / "__pycache__").exists()
    assert not (snapshot / ".git").exists()
    assert not (snapshot / "module.pyo").exists()
    assert record_live.hash_path(snapshot) == expected

    (source / "recorded.txt").write_text("changed committed input\n")
    assert record_live.hash_path(source)["sha256"] != expected["sha256"]


def test_directory_hash_rejects_recordable_symlinks(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    target = source / "target.txt"
    target.write_text("evidence\n")
    link = source / "linked.txt"
    try:
        link.symlink_to(target)
    except OSError:
        pytest.skip("symlinks are unavailable on this platform")

    with pytest.raises(record_live.RecorderError, match="symlink inputs"):
        record_live.hash_path(source)


def ordinary_defect() -> dict[str, Any]:
    return {
        "id": "ordinary-supported-defect",
        "finding_keys": ["ordinary-supported-finding"],
        "accepted_grounding": [
            {"channel": "cited_source", "ref": "source:one"}
        ],
    }


def strict_ordinary_artifact(paths: Mapping[str, Path]) -> dict[str, Any]:
    payload = {
        "diff": paths["diff"].read_text(),
        "cited_source_texts": record_live._cited_source_texts(paths["cited"]),
    }
    review = BaselineReview(
        review_markdown="The cited source supports one concrete concern.",
        recommendation="request changes",
        findings=[BaselineFinding(
            finding_key="ordinary-supported-finding",
            family="evidence_fidelity",
            target="claim:candidate",
            severity="material",
            allegation="The candidate conflicts with the cited source.",
            evidence_quote="A cited source quote.",
            smallest_fix="Revise the candidate to match the cited source.",
        )],
    )
    normalized = review.model_dump(mode="json")
    assembled = build_prompt(
        prompt_text("baseline_review"), payload, BaselineReview
    )
    raw_output = json.dumps(normalized, ensure_ascii=False, sort_keys=True)
    trace = RunAttempt(
        assembled_input=assembled,
        assembled_input_sha256=hashlib.sha256(assembled.encode()).hexdigest(),
        raw_output=raw_output,
        raw_output_sha256=hashlib.sha256(raw_output.encode()).hexdigest(),
        normalized_output_sha256=_json_hash(normalized),
    )
    run = RunRecord(
        stage="baseline",
        role="ordinary-reviewer",
        runner="codex",
        model="mock-live",
        prompt_version=prompt_version("baseline_review"),
        payload=payload,
        payload_sha256=_json_hash(payload),
        attempts=1,
        output_sha256=_json_hash(normalized),
        normalized_output=normalized,
        attempt_trace_status="complete",
        attempt_traces=[trace],
    )
    return {
        "schema_version": record_live.ORDINARY_SCHEMA,
        "review_context": "diff-cited",
        "run": run.model_dump(mode="json"),
        "review": normalized,
    }


def legacy_packet(*, runners: list[str] | None = None) -> dict[str, Any]:
    runner_values = runners or ["codex"]
    return {
        "schema_version": "epr.v1",
        "pr_id": "legacy-attempt",
        "runs": [
            {"stage": "check", "role": f"reviewer-{index}", "runner": runner}
            for index, runner in enumerate(runner_values)
        ],
        "checks": {"hard": [], "model": []},
        "adversary": {"attacks": []},
        "suggested_disposition": "merge",
    }


def _artifact_command(
    artifact: Mapping[str, Any], *, before_write: str = "",
) -> tuple[str, ...]:
    serialized = json.dumps(artifact, ensure_ascii=False, sort_keys=True)
    script = (
        "import os\n"
        "from pathlib import Path\n"
        f"{before_write}\n"
        f"Path(os.environ['EPR_LIVE_RESULT']).write_text({serialized!r})\n"
    )
    return sys.executable, "-c", script


def _artifact_file_command(path: Path) -> tuple[str, ...]:
    script = (
        "import os\n"
        "from pathlib import Path\n"
        f"source = Path({str(path)!r})\n"
        "Path(os.environ['EPR_LIVE_RESULT']).write_bytes(source.read_bytes())\n"
    )
    return sys.executable, "-c", script


_MISSING = object()


def record(
    tmp_path: Path,
    paths: Mapping[str, Path],
    *,
    run_id: str,
    method: str = "ordinary-live",
    artifact: object = _MISSING,
    command: tuple[str, ...] | None = None,
    prebuilt: bool = False,
):
    result = tmp_path / f"{run_id}-result.json"
    if artifact is not _MISSING:
        assert isinstance(artifact, Mapping)
        if prebuilt:
            dump(result, artifact)
            command = ()
        elif command is None:
            command_source = dump(
                tmp_path / f"{run_id}-command-source.json", artifact
            )
            command = _artifact_file_command(command_source)
    if command is None:
        command = ()
    return record_live.record_attempt(
        case_id=CASE_ID,
        run_id=run_id,
        method=method,
        fixture=paths["fixture"],
        candidate=paths["candidate"],
        diff=paths["diff"],
        cited=paths["cited"],
        full_context=paths["full_context"],
        comparison=paths["comparison"],
        result=result,
        command=command,
        effort_tier="thorough",
        output_root=tmp_path / "live" / "v2",
        cwd=tmp_path,
    )


def _install_concern_codex(patcher: pytest.MonkeyPatch):
    """Install a model-free Codex-shaped runner that raises one replicated catch."""

    class ConcernCodexRunner:
        kind = "codex"

        def __init__(self, model=None, reasoning_effort=None):
            self.model = model
            self.reasoning_effort = reasoning_effort

        def run(self, stage, role, prompt, payload, schema, *, pass_index=0):
            if stage == "propose":
                output = ProposeOutput.model_validate(payload["candidate"])
            elif stage == "impact":
                output = ImpactOutput()
            elif stage == "check":
                raises = role in {"general-reviewer", "evidence-verifier"} and \
                    pass_index < 2
                context_claim = next(
                    (
                        entity for entity in payload.get("context_entities", [])
                        if entity.get("kind") == "claim"
                        and isinstance(entity.get("front", {}).get("statement"), str)
                    ),
                    None,
                )
                findings = []
                for family in FAMILIES:
                    if family == "scope_preservation" and raises:
                        assert context_claim is not None
                        quote = context_claim["front"]["statement"]
                        findings.append(FindingOut(
                            check="kb-memory-scope-conflict",
                            family=family,
                            target="claim:flash-attention-is-exact",
                            status="concern",
                            severity="blocking",
                            allegation="The candidate conflicts with the remembered claim.",
                            evidence_quote=quote,
                            smallest_fix="Reconcile the candidate with the remembered claim.",
                            basis=[{
                                "channel": "neighborhood",
                                "ref": f"claim:{context_claim['id']}",
                            }],
                        ))
                    else:
                        findings.append(FindingOut(
                            check=f"{family}-pass",
                            family=family,
                            target="packet",
                            status="pass",
                        ))
                output = CheckPassOutput(findings=findings)
            elif stage == "adversary":
                output = AdversaryOutput()
            else:  # pragma: no cover - unexpected stage growth should fail loudly
                raise AssertionError(f"unexpected mocked stage: {stage}")

            normalized = schema.model_validate(output).model_dump(mode="json")
            assembled = build_prompt(prompt, payload, schema)
            raw_output = json.dumps(
                normalized, ensure_ascii=False, sort_keys=True
            )
            trace = RunAttempt(
                assembled_input=assembled,
                assembled_input_sha256=hashlib.sha256(assembled.encode()).hexdigest(),
                raw_output=raw_output,
                raw_output_sha256=hashlib.sha256(raw_output.encode()).hexdigest(),
                normalized_output_sha256=_json_hash(normalized),
            )
            return RunnerResult(
                output=normalized,
                model="mock-live",
                usage=None,
                attempts=1,
                attempt_traces=(trace,),
            )

    patcher.setattr(live_helpers.arm, "CodexRunner", ConcernCodexRunner)


@pytest.fixture(scope="module")
def epr_case(tmp_path_factory):
    root = tmp_path_factory.mktemp("strict-epr-recorder")
    environment, result_path, _ = live_helpers._epistemic_environment(
        root, "epr-live"
    )
    patcher = pytest.MonkeyPatch()
    _install_concern_codex(patcher)
    try:
        live_helpers.arm.run_from_environment(environment)
    finally:
        patcher.undo()

    artifact = json.loads(result_path.read_text())
    concern = next(
        finding for finding in artifact["checks"]["model"]
        if finding["status"] == "concern"
    )
    finding_key = f"{concern['family']}|{concern['target']}"
    basis = concern["basis"][0]
    paths = {
        "fixture": Path(environment["EPR_LIVE_FIXTURE"]),
        "candidate": Path(environment["EPR_LIVE_CANDIDATE"]),
        "diff": Path(environment["EPR_LIVE_DIFF"]),
        "cited": Path(environment["EPR_LIVE_CITED"]),
        "full_context": Path(environment["EPR_LIVE_FULL_CONTEXT"]),
    }
    defects = [{
        "id": "kb-memory-defect",
        "finding_keys": [finding_key],
        "accepted_grounding": [basis],
    }]
    paths["comparison"] = _comparison(
        root / "comparison.json", paths, defects=defects
    )
    return {
        "artifact": artifact,
        "paths": paths,
        "basis": basis,
        "quote": concern["evidence_quote"],
        "finding_key": finding_key,
        "defects": defects,
    }


def test_strict_ordinary_is_eligible_and_comparison_is_hidden_until_exit(tmp_path):
    paths = basic_inputs(
        tmp_path, defects=[ordinary_defect()], marker="hidden-before-execution"
    )
    artifact = strict_ordinary_artifact(paths)
    before_write = (
        "assert 'EPR_LIVE_COMPARISON' not in os.environ\n"
        "attempt = Path(os.environ['EPR_LIVE_ATTEMPT_DIR'])\n"
        "assert not (attempt / 'inputs' / 'comparison').exists()"
    )
    attempt, final = record(
        tmp_path,
        paths,
        run_id="ordinary-01",
        artifact=artifact,
        command=_artifact_command(artifact, before_write=before_write),
    )

    assert final["status"] == "recorded"
    assert final["eligible_for_live_claim"] is True
    assert final["execution_class"] == "live"
    assert final["outcome"] == "request_changes"
    assert final["context_contract"]["enforced_by_recorder"] is True
    assert final["comparisons"] == [{
        "defect_id": "ordinary-supported-defect",
        "caught": True,
        "caught_via": "diff_or_cited",
        "matched_finding_keys": ["ordinary-supported-finding"],
        "matched_grounding": [
            {"channel": "cited_source", "ref": "source:one"}
        ],
        "reason": "matched precommitted key and grounding signature",
    }]
    assert final["catches"][0]["grounding_receipts"] == [
        {"channel": "cited_source", "ref": "source:one"}
    ]
    assert len(final["compute_ledger"]) == 1
    assert (attempt / final["inputs"]["comparison"]["archive"]).is_file()
    assert json.loads((attempt / "artifacts" / "result.json").read_text()) == artifact


def test_cited_metadata_is_archived_but_not_worker_input_or_grounding(tmp_path):
    paths = basic_inputs(tmp_path)

    assert record_live._cited_source_texts(paths["cited"]) == {
        "source:one": "A cited source quote.\n",
    }
    assert record_live._cited_receipt_contains(
        paths["cited"], "source:one", "A cited source quote."
    )
    assert not record_live._cited_receipt_contains(
        paths["cited"], "source:one", "hidden-kb-memory"
    )


def test_cited_metadata_fallback_exposes_only_the_source_body(tmp_path):
    cited = tmp_path / "cited"
    source = cited / "sources" / "source-body.md"
    source.parent.mkdir(parents=True)
    source.write_text(
        "---\n"
        "id: source:body\n"
        "lineage:\n"
        "  group: hidden-kb-memory\n"
        "---\n\n"
        "## Summary\n\n"
        "Visible cited source body.\n"
    )
    dump(cited / "index.json", {
        "source:body": ["sources/source-body.md"],
    })

    assert record_live._cited_source_texts(cited) == {
        "source:body": "\n## Summary\n\nVisible cited source body.\n",
    }


def test_cited_raw_text_preserves_exact_crlf_bytes(tmp_path):
    cited = tmp_path / "cited"
    raw = cited / "sources" / "raw" / "source-crlf.txt"
    raw.parent.mkdir(parents=True)
    raw.write_bytes(b"First line.\r\nSecond line.\r\n")
    dump(cited / "index.json", {
        "source:crlf": ["sources/raw/source-crlf.txt"],
    })

    assert record_live._cited_source_texts(cited) == {
        "source:crlf": "First line.\r\nSecond line.\r\n",
    }


def test_cited_markdown_fallback_matches_kb_crlf_normalization(tmp_path):
    cited = tmp_path / "cited"
    source = cited / "sources" / "source-crlf.md"
    source.parent.mkdir(parents=True)
    source.write_bytes(
        b"---\r\nid: source:crlf\r\n---\r\n\r\nVisible body.\r\n"
    )
    dump(cited / "index.json", {
        "source:crlf": ["sources/source-crlf.md"],
    })

    assert record_live._cited_source_texts(cited) == {
        "source:crlf": "\nVisible body.\n",
    }


@pytest.mark.parametrize("frontmatter", [
    "No frontmatter.\n",
    "---\nid: source:wrong\n---\n\nVisible body.\n",
])
def test_cited_markdown_fallback_rejects_unbound_metadata(tmp_path, frontmatter):
    cited = tmp_path / "cited"
    source = cited / "sources" / "source-body.md"
    source.parent.mkdir(parents=True)
    source.write_text(frontmatter)
    dump(cited / "index.json", {
        "source:body": ["sources/source-body.md"],
    })

    with pytest.raises(record_live.RecorderError, match="metadata id does not match"):
        record_live._cited_source_texts(cited)


def test_recorder_ignores_housekeeping_added_after_comparison(tmp_path):
    paths = basic_inputs(tmp_path)
    (paths["fixture"] / ".DS_Store").write_bytes(b"local Finder state")
    artifact = strict_ordinary_artifact(paths)

    attempt, final = record(
        tmp_path, paths, run_id="housekeeping-01", artifact=artifact
    )

    assert final["status"] == "recorded"
    assert final["inputs"]["fixture"]["algorithm"] == "sha256-tree-v2"
    assert not (attempt / "inputs" / "fixture" / ".DS_Store").exists()


@pytest.mark.parametrize("schema_version", ["epr.v1", None])
def test_malformed_and_epr_v1_packets_cannot_earn_live_eligibility(
    tmp_path, schema_version,
):
    paths = basic_inputs(tmp_path)
    artifact = legacy_packet(runners=["codex"])
    if schema_version is None:
        artifact.pop("schema_version")

    _, final = record(
        tmp_path, paths, run_id=f"invalid-{schema_version or 'missing'}",
        method="epr-live", artifact=artifact,
    )

    assert final["status"] == "invalid"
    assert final["eligible_for_live_claim"] is False
    assert "current packet validation failed" in final["result_error"]


def test_packet_method_must_match_its_recorded_review_context(tmp_path, epr_case):
    _, final = record(
        tmp_path,
        epr_case["paths"],
        run_id="wrong-context-01",
        method="context-ablation",
        artifact=epr_case["artifact"],
    )

    assert final["status"] == "invalid"
    assert final["eligible_for_live_claim"] is False
    assert "requires review_context 'diff-cited'" in final["result_error"]


def test_stale_packet_cannot_rebind_to_a_different_archived_candidate(
    tmp_path, epr_case,
):
    stale_paths = dict(epr_case["paths"])
    changed_candidate = json.loads(stale_paths["candidate"].read_text())
    changed_candidate["deltas"][0]["rationale"] += " Different case input."
    stale_paths["candidate"] = dump(
        tmp_path / "other-candidate.json", changed_candidate
    )
    stale_paths["comparison"] = _comparison(
        tmp_path / "other-comparison.json",
        stale_paths,
        defects=epr_case["defects"],
    )

    _, final = record(
        tmp_path,
        stale_paths,
        run_id="stale-cross-case-01",
        method="epr-live",
        artifact=epr_case["artifact"],
    )

    assert final["status"] == "invalid"
    assert final["eligible_for_live_claim"] is False
    assert "proposer payload is not the archived fixed candidate" in final["result_error"]


@pytest.mark.parametrize(
    ("mutation", "expected_error"),
    [
        ("incomplete", "does not preserve every model attempt"),
        ("raw-tamper", "normalized output differs from successful raw output"),
    ],
)
def test_incomplete_or_raw_tampered_attempt_traces_are_rejected(
    tmp_path, mutation, expected_error,
):
    paths = basic_inputs(tmp_path, defects=[ordinary_defect()])
    artifact = strict_ordinary_artifact(paths)
    if mutation == "incomplete":
        artifact["run"]["attempt_trace_status"] = "unavailable"
        artifact["run"]["attempt_traces"] = []
    else:
        different = BaselineReview(
            review_markdown="Different raw model result.",
            recommendation="merge",
            findings=[],
        ).model_dump(mode="json")
        raw_output = json.dumps(different, ensure_ascii=False, sort_keys=True)
        trace = artifact["run"]["attempt_traces"][-1]
        trace["raw_output"] = raw_output
        trace["raw_output_sha256"] = hashlib.sha256(raw_output.encode()).hexdigest()

    _, final = record(
        tmp_path, paths, run_id=f"trace-{mutation}", artifact=artifact
    )

    assert final["status"] == "invalid"
    assert final["eligible_for_live_claim"] is False
    assert expected_error in final["result_error"]


@pytest.mark.parametrize("model_identity", [None, "", "   "])
def test_current_result_without_model_identity_is_ineligible(
    tmp_path, model_identity,
):
    paths = basic_inputs(tmp_path, defects=[ordinary_defect()])
    artifact = strict_ordinary_artifact(paths)
    artifact["run"]["model"] = model_identity

    attempt, final = record(
        tmp_path,
        paths,
        run_id="missing-model-01",
        artifact=artifact,
    )

    assert final["status"] == "invalid"
    assert final["eligible_for_live_claim"] is False
    assert final["result_error"] == "ordinary review run has no model identity"
    assert final["compute_ledger"][0]["model"] == model_identity
    archived = json.loads(
        (attempt / final["artifacts"]["result"]["archive"]).read_text()
    )
    assert archived["run"]["model"] == model_identity


def test_basis_receipt_exactness_drives_full_context_attribution(tmp_path, epr_case):
    attempt, final = record(
        tmp_path,
        epr_case["paths"],
        run_id="basis-01",
        method="epr-live",
        artifact=epr_case["artifact"],
    )

    assert final["status"] == "recorded"
    catch = next(item for item in final["catches"] if item["kind"] == "model-concern")
    assert catch["grounding_receipts"] == [epr_case["basis"]]
    assert catch["receipt_channels"] == ["neighborhood"]
    assert catch["caught_via"] == "full_context"
    assert catch["exposure_consistent"] is True
    assert final["comparisons"][0]["caught"] is True
    assert final["comparisons"][0]["caught_via"] == "full_context"
    assert final["comparisons"][0]["matched_grounding"] == [epr_case["basis"]]

    wrong_ref = copy.deepcopy(catch)
    wrong_ref["basis"] = [{
        "channel": epr_case["basis"]["channel"],
        "ref": "claim:not-the-declared-receipt",
    }]
    wrong_ref_grounding = record_live._ground_catches(
        [wrong_ref], attempt, final["inputs"]
    )[0]
    assert "full_context" in wrong_ref_grounding["grounded_in"]
    assert wrong_ref_grounding["grounding_receipts"] == []
    assert wrong_ref_grounding["caught_via"] == "unbound"

    wrong_quote = copy.deepcopy(catch)
    wrong_quote["evidence_quote"] = "Invented quote absent from the declared receipt."
    wrong_quote_grounding = record_live._ground_catches(
        [wrong_quote], attempt, final["inputs"]
    )[0]
    assert wrong_quote_grounding["grounding_receipts"] == []
    assert wrong_quote_grounding["caught_via"] == "unbound"

    wrong_contract = copy.deepcopy(json.loads(epr_case["paths"]["comparison"].read_text()))
    wrong_contract["defects"][0]["accepted_grounding"] = [{
        "channel": "neighborhood", "ref": "claim:not-the-declared-receipt"
    }]
    observations = record_live._comparison_observations(wrong_contract, {
        "eligible_for_live_claim": True,
        "structured_findings": True,
        "catches": final["catches"],
    })
    assert observations[0]["caught"] is False
    assert observations[0]["matched_finding_keys"] == []


def test_candidate_list_receipt_binds_exact_worker_visible_item(tmp_path):
    attempt = tmp_path / "attempt"
    full_context = attempt / "inputs" / "full_context"
    shutil.copytree(ROOT / "fixtures" / "attention-wiki", full_context)
    claim_id = "flash-attention-is-exact"
    context_claim = record_live.kbmod.load(full_context).get("claim", claim_id)
    assert context_claim is not None
    context_only_quote = context_claim.front["statement"]

    candidate_item = {
        "claim_id": claim_id,
        "duplicate_of": "flash-attention-memory-is-linear",
        "overlap": 0.75,
        "other_statement": "Exact candidate-list item text.",
    }
    dump(attempt / "artifacts" / "result.json", {
        "runs": [{
            "stage": "check",
            "payload": {
                "duplicate_candidates": [candidate_item],
                "stale_candidates": [],
                "lineage_candidates": [],
            },
        }],
    })

    ref = f"claim:{claim_id}"
    assert record_live._candidate_list_receipt_contains(
        attempt, ref, "Exact candidate-list item text."
    )
    assert not record_live._candidate_list_receipt_contains(attempt, ref, "")
    assert not record_live._candidate_list_receipt_contains(
        attempt, ref, context_only_quote
    )
    bindings = {
        "candidate": {"archive": "inputs/candidate/candidate.json"},
        "cited": {"archive": "inputs/cited"},
        "full_context": {"archive": "inputs/full_context"},
    }
    basis = [{"channel": "candidate_list", "ref": ref}]
    assert record_live._bound_basis_receipts(
        basis, "Exact candidate-list item text.", attempt, bindings
    ) == basis
    assert record_live._bound_basis_receipts(
        basis, context_only_quote, attempt, bindings
    ) == []


@pytest.mark.parametrize(
    ("runner_mode", "expected_class"),
    [("fake", "designed-example"), ("hybrid", "hybrid")],
)
def test_fake_and_hybrid_packets_are_preserved_but_never_live(
    tmp_path, epr_case, runner_mode, expected_class,
):
    artifact = copy.deepcopy(epr_case["artifact"])
    if runner_mode == "fake":
        for run in artifact["runs"]:
            run["runner"] = "fake"
    else:
        artifact["runs"][0]["runner"] = "fake"

    _, final = record(
        tmp_path,
        epr_case["paths"],
        run_id=f"runner-{runner_mode}",
        method="epr-live",
        artifact=artifact,
    )

    assert final["status"] == "invalid"
    assert final["execution_class"] == expected_class
    assert final["eligible_for_live_claim"] is False
    assert "runner 'fake' is not live" in final["result_error"]


def test_no_command_preserves_strict_result_but_never_calls_it_live(tmp_path):
    paths = basic_inputs(tmp_path, defects=[ordinary_defect()])
    artifact = strict_ordinary_artifact(paths)

    attempt, final = record(
        tmp_path,
        paths,
        run_id="prebuilt-01",
        artifact=artifact,
        prebuilt=True,
    )

    assert final["status"] == "invalid"
    assert final["execution_origin"] == "prebuilt"
    assert final["eligible_for_live_claim"] is False
    assert final["comparisons"][0]["caught"] is None
    assert "without an executed command" in final["result_error"]
    assert json.loads((attempt / "artifacts" / "result.json").read_text()) == artifact


def test_failed_command_preserves_outputs_journal_and_refuses_overwrite(tmp_path):
    paths = basic_inputs(tmp_path)
    missing_result = tmp_path / "failed-01-result.json"
    script = (
        "import os, sys\n"
        "from pathlib import Path\n"
        "attempt = Path(os.environ['EPR_LIVE_ATTEMPT_DIR'])\n"
        "(attempt / 'model-attempts.jsonl').write_text('{\"attempt\":1}\\n')\n"
        "print('attempt began')\n"
        "print('provider failed', file=sys.stderr)\n"
        "sys.exit(7)\n"
    )
    command = (sys.executable, "-c", script)

    attempt, final = record_live.record_attempt(
        case_id=CASE_ID,
        run_id="failed-01",
        method="ordinary-live",
        fixture=paths["fixture"],
        candidate=paths["candidate"],
        diff=paths["diff"],
        cited=paths["cited"],
        full_context=paths["full_context"],
        comparison=paths["comparison"],
        result=missing_result,
        command=command,
        output_root=tmp_path / "live" / "v2",
        cwd=tmp_path,
    )

    assert final["status"] == "failed"
    assert final["exit_code"] == 7
    assert final["eligible_for_live_claim"] is False
    assert (attempt / "stdout.txt").read_text().strip() == "attempt began"
    assert (attempt / "stderr.txt").read_text().strip() == "provider failed"
    assert (attempt / "model-attempts.jsonl").read_text() == '{"attempt":1}\n'
    assert final["outputs"]["model_attempts"]["archive"] == "model-attempts.jsonl"
    assert (attempt / "final.json").is_file()
    with pytest.raises(record_live.RecorderError, match="refusing overwrite"):
        record_live.record_attempt(
            case_id=CASE_ID,
            run_id="failed-01",
            method="ordinary-live",
            fixture=paths["fixture"],
            candidate=paths["candidate"],
            diff=paths["diff"],
            cited=paths["cited"],
            full_context=paths["full_context"],
            comparison=paths["comparison"],
            result=missing_result,
            command=command,
            output_root=tmp_path / "live" / "v2",
            cwd=tmp_path,
        )


def test_failed_receipts_bind_configured_worker_plan_and_attempt_calls(
    tmp_path, monkeypatch,
):
    monkeypatch.setenv("EPR_CODEX_MODEL", "gpt-test")
    paths = basic_inputs(tmp_path)
    missing_result = tmp_path / "metadata-failed-result.json"
    journal_row = {
        "schema_version": "epr.model-attempt.v2",
        "runner": "codex",
        "model": "gpt-test",
        "stage": "baseline",
        "role": "ordinary-reviewer",
        "sample_index": 0,
        "phase": "initial",
        "attempt_index": 1,
        "assembled_input": "prompt",
        "assembled_input_sha256": "unused-in-recorder-test",
        "raw_output": "{}",
        "raw_output_sha256": "unused-in-recorder-test",
        "validation_error": "invalid output",
        "normalized_output_sha256": None,
    }
    journal_text = json.dumps(journal_row, sort_keys=True) + "\n"
    script = (
        "import os, sys\n"
        "from pathlib import Path\n"
        "attempt = Path(os.environ['EPR_LIVE_ATTEMPT_DIR'])\n"
        f"(attempt / 'model-attempts.jsonl').write_text({journal_text!r})\n"
        "sys.exit(7)\n"
    )

    attempt, final = record_live.record_attempt(
        case_id=CASE_ID,
        run_id="metadata-failed-01",
        method="ordinary-live",
        fixture=paths["fixture"],
        candidate=paths["candidate"],
        diff=paths["diff"],
        cited=paths["cited"],
        full_context=paths["full_context"],
        comparison=paths["comparison"],
        result=missing_result,
        command=(sys.executable, "-c", script),
        output_root=tmp_path / "live" / "v2",
        cwd=tmp_path,
    )

    expected_execution = {
        "runner": "codex",
        "model": "gpt-test",
        "run_plan": [{
            "stage": "baseline",
            "role": "ordinary-reviewer",
            "sample_index": 0,
            "phase": "initial",
        }],
    }
    expected_call = {
        key: journal_row[key]
        for key in (
            "runner", "model", "stage", "role", "sample_index", "phase",
            "attempt_index",
        )
    }
    started = json.loads((attempt / "started.json").read_text())
    assert started["configured_execution"] == expected_execution
    assert final["configured_execution"] == expected_execution
    assert final["attempted_model_calls"] == [expected_call]
    assert (attempt / "model-attempts.jsonl").read_text() == journal_text


def test_comparison_hash_mismatch_refuses_to_start_an_attempt(tmp_path):
    paths = basic_inputs(tmp_path)
    comparison = json.loads(paths["comparison"].read_text())
    comparison["bindings"]["diff"] = "0" * 64
    paths["comparison"].write_text(json.dumps(comparison))
    artifact = strict_ordinary_artifact(paths)

    with pytest.raises(record_live.RecorderError, match="diff hash mismatch"):
        record(
            tmp_path, paths, run_id="mismatch-01", artifact=artifact
        )
    assert not (tmp_path / "live" / "v2" / CASE_ID / "mismatch-01").exists()


def test_legacy_classifier_is_read_only_and_marks_hybrid_packets(tmp_path):
    live = tmp_path / "legacy-live"
    dump(live / "full-live.json", legacy_packet(runners=["codex"]))
    dump(live / "hybrid.json", legacy_packet(runners=["fake", "codex"]))
    dump(live / "summary.json", {
        "schema_version": "epr.clean-control.v1",
        "proposal_runner": "fake",
        "review_runner": "codex",
    })
    before = {path: path.read_bytes() for path in live.rglob("*.json")}

    rows = record_live.classify_legacy_artifacts(live)

    classes = {Path(row["path"]).name: row["classification"] for row in rows}
    assert classes == {
        "full-live.json": "legacy-live-smoke",
        "hybrid.json": "legacy-hybrid",
        "summary.json": "legacy-hybrid-summary",
    }
    full_live = next(row for row in rows if Path(row["path"]).name == "full-live.json")
    assert full_live["eligible_for_live_claim"] is False
    assert {path: path.read_bytes() for path in live.rglob("*.json")} == before
