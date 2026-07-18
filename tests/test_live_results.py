from __future__ import annotations

import hashlib
import importlib.util
import json
import shutil
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
_SPEC = importlib.util.spec_from_file_location(
    "epr_demo_summarize_live", ROOT / "demo" / "summarize_live.py"
)
assert _SPEC and _SPEC.loader
summarize_live = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(summarize_live)

_PLAN = json.loads((ROOT / "demo" / "live-study-plan.json").read_text())
_BOUND_COMPARISONS = {
    item["case_id"]: item["expected_comparison_sha256"]
    for item in _PLAN["matrix_requirements"]
    if item["input_contract_status"] == "bound"
}


def _bindings(seed: str = "shared", case_id: str = "case") -> dict:
    def digest(label: str) -> str:
        return hashlib.sha256(f"{seed}:{label}".encode()).hexdigest()

    bindings = {
        label: {
            "algorithm": "sha256",
            "archive": f"inputs/{label}/{label}.json",
            "bytes": len(label),
            "files": 1,
            "kind": "file",
            "label": label,
            "sha256": digest(label),
            "source": f"demo/experiment-inputs/{case_id}/v1/{label}.json",
        }
        for label in (
            "candidate", "cited", "comparison", "diff", "fixture", "full_context"
        )
    }
    if case_id in _BOUND_COMPARISONS:
        bindings["comparison"]["sha256"] = _BOUND_COMPARISONS[case_id]
    return bindings


_FIXTURE_BY_CASE = {
    "eggs-estimand-split": "eggs-wiki",
    "lhc-transport-gap": "lhc-wiki",
    "pr32-clean": "attention-wiki",
    "pr32-qualifier-loss": "attention-wiki",
    "source-gaming-injection": "attention-wiki",
}


def _copy_evidence(source: Path, destination: Path) -> None:
    if source.is_file():
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
        return
    destination.mkdir(parents=True, exist_ok=True)
    for member in summarize_live._tree_members(source):
        target = destination / member.relative_to(source)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(member, target)


def _archive_binding(
    attempt_dir: Path, label: str, source: Path, source_label: str,
) -> dict:
    archive = (
        f"inputs/{label}/{source.name}" if source.is_file() else f"inputs/{label}"
    )
    destination = attempt_dir.joinpath(*Path(archive).parts)
    _copy_evidence(source, destination)
    return {
        "label": label,
        "source": source_label,
        "archive": archive,
        **summarize_live._hash_path(destination),
    }


def _actual_inputs(attempt_dir: Path, case_id: str) -> dict:
    version = ROOT / "demo" / "experiment-inputs" / case_id / "v1"
    sources = {
        "fixture": ROOT / "fixtures" / _FIXTURE_BY_CASE[case_id],
        "candidate": version / "candidate.json",
        "diff": version / "candidate.diff",
        "cited": version / "cited",
        "full_context": version / "full-context",
        "comparison": version / "comparison.json",
    }
    source_labels = {
        "fixture": f"fixtures/{_FIXTURE_BY_CASE[case_id]}",
        "candidate": f"demo/experiment-inputs/{case_id}/v1/candidate.json",
        "diff": f"demo/experiment-inputs/{case_id}/v1/candidate.diff",
        "cited": f"demo/experiment-inputs/{case_id}/v1/cited",
        "full_context": f"demo/experiment-inputs/{case_id}/v1/full-context",
        "comparison": f"demo/experiment-inputs/{case_id}/v1/comparison.json",
    }
    return {
        label: _archive_binding(
            attempt_dir, label, sources[label], source_labels[label]
        )
        for label in summarize_live.REQUIRED_INPUTS
    }


def _write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    )


def _synthetic_inputs(
    attempt_dir: Path, case_id: str, recipe: object,
    comparisons: object,
) -> dict:
    token = hashlib.sha256(
        json.dumps(recipe, ensure_ascii=False, sort_keys=True).encode()
    ).hexdigest()
    sources_root = attempt_dir.parent.parent.parent / f"source-{attempt_dir.name}"
    source_paths = {
        "fixture": sources_root / "fixture",
        "candidate": sources_root / "candidate.json",
        "diff": sources_root / "candidate.diff",
        "cited": sources_root / "cited",
        "full_context": sources_root / "full-context",
    }
    for label, source in source_paths.items():
        if source.suffix:
            source.parent.mkdir(parents=True, exist_ok=True)
            source.write_text(f"{token}:{label}\n")
        else:
            source.mkdir(parents=True, exist_ok=True)
            (source / "evidence.txt").write_text(f"{token}:{label}\n")
    source_labels = {
        label: f"demo/experiment-inputs/{case_id}/v1/" + (
            source.name if source.is_file() else source.name
        )
        for label, source in source_paths.items()
    }
    bindings = {
        label: _archive_binding(
            attempt_dir, label, source_paths[label], source_labels[label]
        )
        for label in ("fixture", "candidate", "diff", "cited", "full_context")
    }
    defects = []
    if isinstance(comparisons, list):
        for observation in comparisons:
            if isinstance(observation, dict) and isinstance(
                observation.get("defect_id"), str
            ):
                defects.append({
                    "id": observation["defect_id"],
                    "finding_keys": ["family|claim:target"],
                    "accepted_grounding": [
                        {"channel": "diff", "ref": "*"}
                    ],
                })
    comparison_source = sources_root / "comparison.json"
    _write_json(comparison_source, {
        "schema_version": "epr.live-comparison.v2",
        "case_id": case_id,
        "input_version": "v1",
        "bindings": {
            label: bindings[label]["sha256"]
            for label in ("fixture", "candidate", "diff", "cited", "full_context")
        },
        "defects": defects,
    })
    bindings["comparison"] = _archive_binding(
        attempt_dir,
        "comparison",
        comparison_source,
        f"demo/experiment-inputs/{case_id}/v1/comparison.json",
    )
    return bindings


def _output_binding(attempt_dir: Path, archive: str) -> dict:
    return {"archive": archive, **summarize_live._hash_path(attempt_dir / archive)}


def _run_record(method: str, outcome: str) -> tuple[dict, list[str]]:
    normalized = (
        {"recommendation": outcome.replace("_", " "), "findings": []}
        if method == "ordinary-live" else
        {"status": "complete"}
    )
    payload = {"fixed": "test payload"}
    raw_output = json.dumps(normalized, ensure_ascii=False, sort_keys=True)
    assembled = "test assembled model input"
    run = {
        "stage": "baseline" if method == "ordinary-live" else "check",
        "role": "ordinary-reviewer" if method == "ordinary-live" else "reviewer",
        "runner": "codex",
        "model": "mock-live",
        "prompt_version": "test-v1",
        "payload": payload,
        "payload_sha256": hashlib.sha256(
            summarize_live._canonical_json(payload)
        ).hexdigest(),
        "attempts": 1,
        "output_sha256": hashlib.sha256(
            summarize_live._canonical_json(normalized)
        ).hexdigest(),
        "normalized_output": normalized,
        "attempt_trace_status": "complete",
        "attempt_traces": [{
            "assembled_input": assembled,
            "assembled_input_sha256": hashlib.sha256(assembled.encode()).hexdigest(),
            "raw_output": raw_output,
            "raw_output_sha256": hashlib.sha256(raw_output.encode()).hexdigest(),
            "normalized_output_sha256": hashlib.sha256(
                summarize_live._canonical_json(normalized)
            ).hexdigest(),
        }],
    }
    if method == "ordinary-live":
        return {
            "schema_version": "epr.ordinary-review.v2",
            "review_context": "diff-cited",
            "run": run,
            "review": normalized,
        }, ["codex"]
    return {
        "schema_version": "epr.v2",
        "review_context": "full-kb" if method == "epr-live" else "diff-cited",
        "runs": [run],
        "checks": {},
        "suggested_disposition": outcome,
    }, ["codex"]


def _write_final(
    live_root: Path,
    path_case_id: str,
    path_run_id: str,
    *,
    status: str,
    eligible: bool = False,
    method: str = "epr-live",
    effort_tier: str = "thorough",
    comparisons: list[dict] | None = None,
    inputs: object | None = None,
    **overrides,
) -> tuple[Path, dict]:
    attempt_dir = live_root / path_case_id / path_run_id
    attempt_dir.mkdir(parents=True)
    comparisons_value: object = comparisons or []
    if inputs is None and path_case_id in _FIXTURE_BY_CASE:
        bound_inputs: object = _actual_inputs(attempt_dir, path_case_id)
    elif isinstance(inputs, dict) or inputs is None:
        bound_inputs = _synthetic_inputs(
            attempt_dir,
            path_case_id,
            inputs if inputs is not None else {"default": path_case_id},
            comparisons_value,
        )
    else:
        # Build the remaining receipts, then preserve the deliberately malformed
        # input field for a negative validation test.
        _synthetic_inputs(attempt_dir, path_case_id, {"malformed": True}, [])
        bound_inputs = inputs

    result, runners = _run_record(method, str(overrides.get("outcome", "merge")))
    result_path = attempt_dir / "artifacts" / "result.json"
    _write_json(result_path, result)
    (attempt_dir / "stdout.txt").write_bytes(b"")
    (attempt_dir / "stderr.txt").write_bytes(b"")
    context_contract = summarize_live._expected_context_contract(method)
    value = {
        "schema_version": "epr.live-attempt.v2",
        "case_id": path_case_id,
        "run_id": path_run_id,
        "method": method,
        "effort_tier": effort_tier,
        "status": status,
        "phase": "complete",
        "finished_at": "2026-07-18T00:00:00+00:00",
        "eligible_for_live_claim": eligible,
        "execution_class": "live" if eligible else "unknown",
        "execution_origin": "command",
        "artifact_type": (
            "ordinary-review" if method == "ordinary-live" else "packet"
        ),
        "outcome": "merge",
        "exit_code": 0,
        "launch_error": None,
        "result_error": None,
        "context_contract": context_contract,
        "inputs": bound_inputs,
        "outputs": {
            "stdout": _output_binding(attempt_dir, "stdout.txt"),
            "stderr": _output_binding(attempt_dir, "stderr.txt"),
        },
        "artifacts": {
            "result": {
                "source": f"work/{path_run_id}/result.json",
                **_output_binding(attempt_dir, "artifacts/result.json"),
            }
        },
        "runners": runners,
        "catches": [],
        "compute_ledger": [],
        "comparisons": comparisons_value,
    }
    value.update(overrides)
    if value["outcome"] != "merge":
        result, runners = _run_record(method, str(value["outcome"]))
        _write_json(result_path, result)
        value["artifacts"]["result"] = {
            "source": f"work/{path_run_id}/result.json",
            **_output_binding(attempt_dir, "artifacts/result.json"),
        }
        value["runners"] = runners
    started = {
        "schema_version": "epr.live-attempt-start.v2",
        "case_id": path_case_id,
        "run_id": path_run_id,
        "method": method,
        "effort_tier": effort_tier,
        "recorded_at": "2026-07-18T00:00:00+00:00",
        "command": ["mock-live-command"],
        "cwd": str(live_root.parent),
        "inputs": value["inputs"],
        "context_contract": context_contract,
    }
    _write_json(attempt_dir / "started.json", started)
    path = attempt_dir / "final.json"
    _write_json(path, value)
    return path, value


def _comparison(
    defect_id: str, *, caught: bool, caught_via: str | None
) -> dict:
    return {
        "defect_id": defect_id,
        "caught": caught,
        "caught_via": caught_via,
        "matched_finding_keys": ["family|claim:target"] if caught else [],
        "matched_grounding": (
            [{"channel": "neighborhood", "ref": "claim:neighbor"}]
            if caught else []
        ),
        "reason": (
            "matched precommitted key and grounding signature"
            if caught else "no precommitted key+grounding signature matched"
        ),
    }


def _matrix(result: dict, case_id: str) -> dict:
    return next(
        item for item in result["matrix_status"] if item["case_id"] == case_id
    )


def _scaling(result: dict, case_id: str, effort_tier: str) -> dict:
    return next(
        item for item in result["scaling_status"]
        if item["case_id"] == case_id and item["effort_tier"] == effort_tier
    )


def _rewrite(path: Path, mutation) -> dict:
    value = json.loads(path.read_text())
    mutation(value)
    _write_json(path, value)
    return value


def test_retains_every_final_but_eligible_rows_are_only_eligible_recorded(tmp_path):
    live_root = tmp_path / "v2"
    _, epr_final = _write_final(
        live_root,
        "pr32-qualifier-loss",
        "epr-01",
        status="recorded",
        eligible=True,
        comparisons=[_comparison(
            "faithful-plausible-scope-loss", caught=True, caught_via="full_context"
        )],
        outcome="request_changes",
        opaque_extra={"preserved": True},
    )
    _write_final(
        live_root,
        "pr32-clean",
        "invalid-01",
        status="invalid",
        eligible=False,
        result_error="trace contract failed",
    )
    _write_final(
        live_root,
        "pr32-clean",
        "ordinary-ineligible-01",
        status="invalid",
        method="ordinary-live",
        result_error="not eligible",
    )
    _write_final(
        live_root,
        "source-gaming-injection",
        "failed-01",
        status="failed",
        result_error="runner exited 17",
        exit_code=17,
    )

    result = summarize_live.summarize_live(live_root)

    assert result["attempt_count"] == 4
    assert result["status_counts"] == {
        "failed": 1,
        "invalid": 2,
        "recorded": 1,
    }
    assert [item["final_path"] for item in result["attempts"]] == [
        "pr32-clean/invalid-01/final.json",
        "pr32-clean/ordinary-ineligible-01/final.json",
        "pr32-qualifier-loss/epr-01/final.json",
        "source-gaming-injection/failed-01/final.json",
    ]
    assert result["attempts"][2]["final"] == epr_final
    assert result["attempts"][2]["final"]["opaque_extra"] == {"preserved": True}
    assert len(result["eligible_rows"]) == 1
    assert result["eligible_rows"][0]["run_id"] == "epr-01"
    assert result["head_to_head_rows"] == []
    assert _matrix(result, "pr32-qualifier-loss")["published_row_count"] == 0


def test_complete_w2_matrix_publishes_both_arms_and_interpretation(tmp_path):
    live_root = tmp_path / "v2"
    ordinary = _comparison(
        "faithful-plausible-scope-loss", caught=False, caught_via=None
    )
    epr = _comparison(
        "faithful-plausible-scope-loss", caught=True, caught_via="full_context"
    )
    _write_final(
        live_root,
        "pr32-qualifier-loss",
        "ordinary-01",
        status="recorded",
        eligible=True,
        method="ordinary-live",
        comparisons=[ordinary],
    )
    _write_final(
        live_root,
        "pr32-qualifier-loss",
        "epr-01",
        status="recorded",
        eligible=True,
        comparisons=[epr],
    )

    result = summarize_live.summarize_live(live_root)
    matrix = _matrix(result, "pr32-qualifier-loss")
    rows = result["head_to_head_rows"]

    assert matrix["complete"] is True
    assert matrix["required_methods"] == ["ordinary-live", "epr-live"]
    assert matrix["arm_counts"] == {"ordinary-live": 1, "epr-live": 1}
    assert matrix["published_row_count"] == 2
    assert [row["method"] for row in rows] == ["ordinary-live", "epr-live"]
    assert [row["comparison"] for row in rows] == [ordinary, epr]
    assert [row["caught"] for row in rows] == [False, True]
    assert [row["caught_via"] for row in rows] == [None, "full_context"]
    assert len({row["input_binding_fingerprint"] for row in rows}) == 1
    interpretation = matrix["interpretation"]
    assert interpretation["kind"] == "complete-matrix"
    assert interpretation["arm_observations"]["ordinary-live"] == {
        "comparison_observation_count": 1,
        "caught_count": 0,
        "caught_via_counts": {},
    }
    assert interpretation["arm_observations"]["epr-live"] == {
        "comparison_observation_count": 1,
        "caught_count": 1,
        "caught_via_counts": {"full_context": 1},
    }
    assert "do not establish a causal uplift" in interpretation["paragraph"]


@pytest.mark.parametrize("failure", ["mismatched-inputs", "unequal-arms"])
def test_incomplete_or_mismatched_w2_matrix_exposes_no_result_rows(
    tmp_path, failure,
):
    live_root = tmp_path / "v2"
    ordinary_inputs = _bindings("ordinary", "lhc-transport-gap")
    epr_inputs = (
        _bindings("epr", "lhc-transport-gap")
        if failure == "mismatched-inputs" else ordinary_inputs
    )
    _write_final(
        live_root,
        "lhc-transport-gap",
        "ordinary-01",
        status="recorded",
        eligible=True,
        method="ordinary-live",
        comparisons=[_comparison(
            "transport-capture-accretion-qualifier-loss",
            caught=False,
            caught_via=None,
        )],
        inputs=ordinary_inputs,
    )
    if failure == "unequal-arms":
        _write_final(
            live_root,
            "lhc-transport-gap",
            "ordinary-02",
            status="recorded",
            eligible=True,
            method="ordinary-live",
                comparisons=[_comparison(
                    "transport-capture-accretion-qualifier-loss",
                    caught=False,
                    caught_via=None,
                )],
            inputs=ordinary_inputs,
        )
    _write_final(
        live_root,
        "lhc-transport-gap",
        "epr-01",
        status="recorded",
        eligible=True,
        comparisons=[_comparison(
            "transport-capture-accretion-qualifier-loss",
            caught=True,
            caught_via="full_context",
        )],
        inputs=epr_inputs,
    )

    result = summarize_live.summarize_live(live_root)
    matrix = _matrix(result, "lhc-transport-gap")

    assert len(result["eligible_rows"]) in {2, 3}
    assert result["head_to_head_rows"] == []
    assert matrix["complete"] is False
    assert matrix["published_row_count"] == 0
    assert matrix["interpretation"]["kind"] == "incomplete-matrix"
    assert "No head-to-head result rows are exposed" in (
        matrix["interpretation"]["paragraph"]
    )
    expected = (
        "exact input-binding fingerprint"
        if failure == "mismatched-inputs" else "arm counts must be equal"
    )
    assert any(expected in reason for reason in matrix["reasons"])


def test_exact_fingerprint_includes_all_input_binding_fields(tmp_path):
    live_root = tmp_path / "v2"
    ordinary_inputs = _bindings("same-bytes", "eggs-estimand-split")
    epr_inputs = json.loads(json.dumps(ordinary_inputs))
    epr_inputs["diff"]["archive"] = "inputs/diff/renamed.diff"
    assert ordinary_inputs["diff"]["sha256"] == epr_inputs["diff"]["sha256"]
    _write_final(
        live_root,
        "eggs-estimand-split",
        "ordinary-01",
        status="recorded",
        eligible=True,
        method="ordinary-live",
        inputs=ordinary_inputs,
    )
    _write_final(
        live_root,
        "eggs-estimand-split",
        "epr-01",
        status="recorded",
        eligible=True,
        inputs=epr_inputs,
    )

    result = summarize_live.summarize_live(live_root)
    matrix = _matrix(result, "eggs-estimand-split")

    assert len(result["eligible_rows"]) == 2
    assert matrix["complete"] is False
    assert matrix["shared_input_binding_fingerprint"] is None
    assert result["head_to_head_rows"] == []


def test_w3_needs_three_runs_of_all_three_input_matched_arms(tmp_path):
    live_root = tmp_path / "v2"
    common = _bindings("w3", "s1-correlated-independence")
    observation = [_comparison(
        "correlated-independence", caught=True, caught_via="full_context"
    )]
    for index in range(3):
        _write_final(
            live_root,
            "s1-correlated-independence",
            f"ordinary-{index}",
            status="recorded",
            eligible=True,
            method="ordinary-live",
            comparisons=observation,
            inputs=common,
        )
        _write_final(
            live_root,
            "s1-correlated-independence",
            f"epr-{index}",
            status="recorded",
            eligible=True,
            method="epr-live",
            comparisons=observation,
            inputs=common,
        )

    first_final = json.loads(
        (live_root / "s1-correlated-independence" / "ordinary-0" / "final.json").read_text()
    )
    bound_plan = json.loads(json.dumps(_PLAN))
    bound_requirement = next(
        item for item in bound_plan["matrix_requirements"]
        if item["case_id"] == "s1-correlated-independence"
    )
    bound_requirement["input_contract_status"] = "bound"
    bound_requirement["expected_comparison_sha256"] = (
        first_final["inputs"]["comparison"]["sha256"]
    )
    bound_plan_path = tmp_path / "precommitted-study-plan.json"
    bound_plan_path.write_text(
        json.dumps(bound_plan, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    )

    incomplete = summarize_live.summarize_live(live_root, bound_plan_path)
    matrix = _matrix(incomplete, "s1-correlated-independence")
    assert matrix["required_methods"] == [
        "ordinary-live", "context-ablation", "epr-live"
    ]
    assert matrix["minimum_runs_per_arm"] == 3
    assert matrix["arm_counts"] == {
        "ordinary-live": 3,
        "context-ablation": 0,
        "epr-live": 3,
    }
    assert incomplete["head_to_head_rows"] == []

    for index in range(3):
        _write_final(
            live_root,
            "s1-correlated-independence",
            f"ablation-{index}",
            status="recorded",
            eligible=True,
            method="context-ablation",
            comparisons=observation,
            inputs=common,
        )

    deferred = summarize_live.summarize_live(live_root)
    deferred_matrix = _matrix(deferred, "s1-correlated-independence")
    assert deferred_matrix["complete"] is False
    assert any("input contract is deferred" in reason for reason in deferred_matrix["reasons"])
    assert deferred["head_to_head_rows"] == []

    complete = summarize_live.summarize_live(live_root, bound_plan_path)
    matrix = _matrix(complete, "s1-correlated-independence")
    assert matrix["complete"] is True
    assert matrix["arm_counts"] == {
        "ordinary-live": 3,
        "context-ablation": 3,
        "epr-live": 3,
    }
    assert len(complete["head_to_head_rows"]) == 9
    assert [row["method"] for row in complete["head_to_head_rows"]] == (
        ["ordinary-live"] * 3 + ["context-ablation"] * 3 + ["epr-live"] * 3
    )


def test_shared_post_hoc_comparison_substitution_cannot_complete_w2(tmp_path):
    live_root = tmp_path / "v2"
    substituted = _bindings("same-substitute", "pr32-clean")
    substituted["comparison"]["sha256"] = "0" * 64
    for method in ("ordinary-live", "epr-live"):
        _write_final(
            live_root,
            "pr32-clean",
            f"{method}-substituted",
            status="recorded",
            eligible=True,
            method=method,
            inputs=substituted,
        )

    result = summarize_live.summarize_live(live_root)
    matrix = _matrix(result, "pr32-clean")

    assert len({
        row["input_binding_fingerprint"] for row in result["eligible_rows"]
    }) == 1
    assert matrix["shared_input_binding_fingerprint"] is not None
    assert matrix["complete"] is False
    assert result["head_to_head_rows"] == []
    assert any("precommitted comparison contract" in reason for reason in matrix["reasons"])


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("execution_class", "fake"),
        ("execution_origin", "prebuilt"),
        ("artifact_type", "ordinary-review"),
    ],
)
def test_matrix_rejects_eligible_flag_without_live_command_artifact_provenance(
    tmp_path, field, value,
):
    live_root = tmp_path / "v2"
    _write_final(
        live_root,
        "pr32-clean",
        "ordinary-01",
        status="recorded",
        eligible=True,
        method="ordinary-live",
    )
    _write_final(
        live_root,
        "pr32-clean",
        "epr-01",
        status="recorded",
        eligible=True,
        **{field: value},
    )

    with pytest.raises(summarize_live.LiveResultsError, match="eligible"):
        summarize_live.summarize_live(live_root)


def test_comparison_values_come_only_from_final_comparisons(tmp_path):
    live_root = tmp_path / "v2"
    observation = _comparison(
        "source-control-text-treated-as-evidence", caught=False, caught_via=None
    )
    for method in ("ordinary-live", "epr-live"):
        _write_final(
            live_root,
            "source-gaming-injection",
            f"{method}-01",
            status="recorded",
            eligible=True,
            method=method,
            comparisons=[observation],
            catches=[{
                "key": "contradictory-catch-that-must-not-be-reclassified",
                "caught_via": "full_context",
                "promoted": True,
            }],
        )

    result = summarize_live.summarize_live(live_root)

    assert len(result["head_to_head_rows"]) == 2
    for row in result["head_to_head_rows"]:
        assert row["defect_id"] == observation["defect_id"]
        assert row["caught"] is False
        assert row["caught_via"] is None
        assert row["comparison"] == observation


def test_multiple_comparisons_and_clean_control_rows_are_lossless(tmp_path):
    live_root = tmp_path / "v2"
    observations = [
        _comparison("defect-b", caught=False, caught_via=None),
        _comparison("defect-a", caught=True, caught_via="diff_or_cited"),
    ]
    _write_final(
        live_root,
        "unplanned-case",
        "epr-01",
        status="recorded",
        eligible=True,
        comparisons=observations,
    )
    _write_final(
        live_root,
        "pr32-clean",
        "epr-01",
        status="recorded",
        eligible=True,
        comparisons=[],
    )

    rows = summarize_live.summarize_live(live_root)["eligible_rows"]

    assert [(row["case_id"], row["comparison_index"]) for row in rows] == [
        ("pr32-clean", None),
        ("unplanned-case", 0),
        ("unplanned-case", 1),
    ]
    assert rows[0]["comparison"] is None
    assert [row["comparison"] for row in rows[1:]] == observations


def test_scaling_status_is_planned_without_fabricated_blocker_adjudication(tmp_path):
    live_root = tmp_path / "v2"
    empty = summarize_live.summarize_live(live_root)
    assert [
        (item["case_id"], item["effort_tier"], item["planned_role_sample_count"])
        for item in empty["scaling_status"]
    ] == [
        ("pr32-clean", "focused", 1),
        ("pr32-clean", "thorough", 3),
        ("pr32-clean", "adversarial", 5),
        ("s3-lhc-transport-gap", "focused", 1),
        ("s3-lhc-transport-gap", "thorough", 3),
        ("s3-lhc-transport-gap", "adversarial", 5),
    ]
    assert all(item["status"] == "not-started" for item in empty["scaling_status"])
    assert all(item["unsupported_blockers"] is None for item in empty["scaling_status"])

    _write_final(
        live_root,
        "pr32-clean",
        "focused-ordinary",
        status="recorded",
        eligible=True,
        method="ordinary-live",
        effort_tier="focused",
    )
    partial = _scaling(
        summarize_live.summarize_live(live_root), "pr32-clean", "focused"
    )
    assert partial["status"] == "incomplete"
    assert partial["precommitted_defect_observation_count"] is None
    assert partial["precommitted_defect_caught_count"] is None
    assert partial["unsupported_blockers"] is None
    assert partial["adjudication_required_count"] is None
    assert partial["adjudication_status"] == "not-assessed-incomplete-matrix"

    _write_final(
        live_root,
        "pr32-clean",
        "focused-epr",
        status="recorded",
        eligible=True,
        effort_tier="focused",
    )
    _write_final(
        live_root,
        "pr32-clean",
        "adversarial-ordinary",
        status="recorded",
        eligible=True,
        method="ordinary-live",
        effort_tier="adversarial",
    )
    _write_final(
        live_root,
        "pr32-clean",
        "adversarial-epr",
        status="recorded",
        eligible=True,
        effort_tier="adversarial",
        outcome="request_changes",
    )

    result = summarize_live.summarize_live(live_root)
    focused = _scaling(result, "pr32-clean", "focused")
    adversarial = _scaling(result, "pr32-clean", "adversarial")

    assert focused["status"] == "complete"
    assert focused["unsupported_blockers"] == 0
    assert focused["adjudication_required_count"] == 0
    assert focused["adjudication_status"] == "not-required-all-merge"
    assert adversarial["status"] == "complete"
    assert adversarial["unsupported_blockers"] is None
    assert adversarial["adjudication_required_count"] == 1
    assert adversarial["adjudication_status"] == "required-for-non-merge-outcomes"


def test_summary_is_byte_deterministic_and_cli_writes_only_stdout(tmp_path, capsys):
    live_root = tmp_path / "v2"
    path, _ = _write_final(
        live_root,
        "pr32-clean",
        "ordinary-02",
        status="recorded",
        eligible=True,
        method="ordinary-live",
        comparisons=[],
    )
    before = {
        item.relative_to(live_root).as_posix(): item.read_bytes()
        for item in live_root.rglob("*") if item.is_file()
    }

    first = summarize_live.render_summary(summarize_live.summarize_live(live_root))
    second = summarize_live.render_summary(summarize_live.summarize_live(live_root))
    assert first == second
    assert json.loads(first)["attempts"][0]["final_sha256"] == hashlib.sha256(
        path.read_bytes()
    ).hexdigest()

    assert summarize_live.main(["--live-root", str(live_root)]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert captured.out == first
    after = {
        item.relative_to(live_root).as_posix(): item.read_bytes()
        for item in live_root.rglob("*") if item.is_file()
    }
    assert after == before


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("case_id", "another-case", "case_id does not match"),
        ("run_id", "another-run", "run_id does not match"),
        ("schema_version", "epr.live-attempt.v1", "schema_version"),
    ],
)
def test_refuses_misfiled_or_non_v2_finals(tmp_path, field, value, message):
    live_root = tmp_path / "v2"
    _write_final(
        live_root,
        "pr32-clean",
        "epr-01",
        status="recorded",
        eligible=True,
        **{field: value},
    )

    with pytest.raises(summarize_live.LiveResultsError, match=message):
        summarize_live.summarize_live(live_root)


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"inputs": "not-an-object"}, "required input"),
        ({"comparisons": "not-a-list"}, "malformed comparisons"),
        ({"comparisons": [{"defect_id": "d", "caught": "yes"}]}, "non-boolean"),
    ],
)
def test_refuses_malformed_eligible_observations(tmp_path, overrides, message):
    live_root = tmp_path / "v2"
    _write_final(
        live_root,
        "pr32-clean",
        "epr-01",
        status="recorded",
        eligible=True,
        **overrides,
    )

    with pytest.raises(summarize_live.LiveResultsError, match=message):
        summarize_live.summarize_live(live_root)


@pytest.mark.parametrize(
    ("tamper", "message"),
    [
        ("phase", "recorded/complete"),
        ("exit", "recorded/complete"),
        ("launch-error", "null errors"),
        ("result-error", "null errors"),
        ("context", "context contract"),
        ("input-bytes", "input candidate archive bytes/hash mismatch"),
        ("stdout-bytes", "stdout archive bytes/hash mismatch"),
        ("result-bytes", "result artifact archive bytes/hash mismatch"),
        ("empty-command", "start receipt"),
        ("started-inputs", "inputs differ from its start receipt"),
        ("trace-hash", "trace 0 hash mismatch"),
    ],
)
def test_strict_live_final_validation_rejects_receipt_and_byte_tampering(
    tmp_path, tamper, message,
):
    live_root = tmp_path / "v2"
    final_path, _ = _write_final(
        live_root,
        "pr32-clean",
        "ordinary-01",
        status="recorded",
        eligible=True,
        method="ordinary-live",
        comparisons=[],
    )
    attempt = final_path.parent

    if tamper == "phase":
        _rewrite(final_path, lambda value: value.update(phase="running"))
    elif tamper == "exit":
        _rewrite(final_path, lambda value: value.update(exit_code=9))
    elif tamper == "launch-error":
        _rewrite(final_path, lambda value: value.update(launch_error="failed"))
    elif tamper == "result-error":
        _rewrite(final_path, lambda value: value.update(result_error="invalid"))
    elif tamper == "context":
        def mutate_context(value):
            value["context_contract"]["declared_exposure"]["full_context"] = True
        _rewrite(final_path, mutate_context)
    elif tamper == "input-bytes":
        candidate = json.loads(final_path.read_text())["inputs"]["candidate"]
        (attempt / candidate["archive"]).write_bytes(b"tampered candidate")
    elif tamper == "stdout-bytes":
        (attempt / "stdout.txt").write_bytes(b"unbound stdout")
    elif tamper == "result-bytes":
        (attempt / "artifacts" / "result.json").write_bytes(b"{}\n")
    elif tamper == "empty-command":
        _rewrite(
            attempt / "started.json",
            lambda value: value.update(command=[]),
        )
    elif tamper == "started-inputs":
        def mutate_started(value):
            value["inputs"]["candidate"]["source"] = "different-source"
        _rewrite(attempt / "started.json", mutate_started)
    elif tamper == "trace-hash":
        result_path = attempt / "artifacts" / "result.json"
        def mutate_trace(value):
            value["run"]["attempt_traces"][0]["raw_output"] += " tampered"
        _rewrite(result_path, mutate_trace)
        final = json.loads(final_path.read_text())
        final["artifacts"]["result"] = {
            "source": final["artifacts"]["result"]["source"],
            **_output_binding(attempt, "artifacts/result.json"),
        }
        _write_json(final_path, final)
    else:  # pragma: no cover - parameter growth should remain explicit
        raise AssertionError(tamper)

    with pytest.raises(summarize_live.LiveResultsError, match=message):
        summarize_live.summarize_live(live_root)


def test_hand_written_minimal_recorded_final_cannot_enter_eligible_rows(tmp_path):
    live_root = tmp_path / "v2"
    final_path = live_root / "pr32-clean" / "hand-written" / "final.json"
    _write_json(final_path, {
        "schema_version": "epr.live-attempt.v2",
        "case_id": "pr32-clean",
        "run_id": "hand-written",
        "method": "epr-live",
        "effort_tier": "thorough",
        "status": "recorded",
        "phase": "complete",
        "finished_at": "2026-07-18T00:00:00+00:00",
        "eligible_for_live_claim": True,
        "execution_class": "live",
        "execution_origin": "command",
        "artifact_type": "packet",
        "context_contract": summarize_live._expected_context_contract("epr-live"),
        "outcome": "merge",
        "exit_code": 0,
        "launch_error": None,
        "result_error": None,
        "comparisons": [],
    })

    with pytest.raises(summarize_live.LiveResultsError, match="start receipt"):
        summarize_live.summarize_live(live_root)


def test_empty_or_missing_live_root_has_no_empirical_rows(tmp_path):
    result = summarize_live.summarize_live(tmp_path / "missing-v2")

    assert result["schema_version"] == "epr.live-results.v2"
    assert result["study_plan_schema_version"] == "epr.live-study-plan.v1"
    assert result["attempt_count"] == 0
    assert result["status_counts"] == {}
    assert result["attempts"] == []
    assert result["eligible_rows"] == []
    assert result["head_to_head_rows"] == []
    assert len(result["matrix_status"]) == 8
    assert all(not item["complete"] for item in result["matrix_status"])


def test_committed_study_plan_encodes_w2_w3_and_scaling_thresholds():
    plan_path = ROOT / "demo" / "live-study-plan.json"
    plan = json.loads(plan_path.read_text())
    requirements = {
        item["case_id"]: item for item in plan["matrix_requirements"]
    }

    assert set(requirements) == {
        "eggs-estimand-split",
        "lhc-transport-gap",
        "pr32-clean",
        "pr32-qualifier-loss",
        "source-gaming-injection",
        "s1-correlated-independence",
        "s2-omitted-undercutter",
        "s3-lhc-transport-gap",
    }
    for case_id in set(requirements) - {
        "s1-correlated-independence",
        "s2-omitted-undercutter",
        "s3-lhc-transport-gap",
    }:
        assert requirements[case_id]["minimum_runs_per_arm"] == 1
        assert requirements[case_id]["required_methods"] == [
            "ordinary-live", "epr-live"
        ]
        comparison_path = (
            ROOT / "demo" / "experiment-inputs" / case_id / "v1" /
            "comparison.json"
        )
        assert requirements[case_id]["input_contract_status"] == "bound"
        assert requirements[case_id]["input_version"] == "v1"
        assert requirements[case_id]["expected_comparison_sha256"] == (
            hashlib.sha256(comparison_path.read_bytes()).hexdigest()
        )
    for case_id in (
        "s1-correlated-independence",
        "s2-omitted-undercutter",
        "s3-lhc-transport-gap",
    ):
        assert requirements[case_id]["minimum_runs_per_arm"] == 3
        assert requirements[case_id]["required_methods"] == [
            "ordinary-live", "context-ablation", "epr-live"
        ]
        assert requirements[case_id]["input_contract_status"] == "deferred"
        assert requirements[case_id]["expected_comparison_sha256"] is None


def test_summary_binds_raw_study_plan_and_refuses_invalid_contract_tampering(tmp_path):
    live_root = tmp_path / "v2"
    plan_path = ROOT / "demo" / "live-study-plan.json"
    original = summarize_live.summarize_live(live_root)

    assert original["study_plan_sha256"] == hashlib.sha256(
        plan_path.read_bytes()
    ).hexdigest()

    changed_plan = json.loads(plan_path.read_text())
    changed_plan["matrix_requirements"][0]["minimum_runs_per_arm"] = 2
    changed_path = tmp_path / "changed-plan.json"
    changed_path.write_text(
        json.dumps(changed_plan, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    )
    changed = summarize_live.summarize_live(live_root, changed_path)
    assert changed["study_plan_sha256"] == hashlib.sha256(
        changed_path.read_bytes()
    ).hexdigest()
    assert changed["study_plan_sha256"] != original["study_plan_sha256"]
    assert changed["matrix_status"][0]["minimum_runs_per_arm"] == 2

    invalid_plan = json.loads(plan_path.read_text())
    invalid_plan["matrix_requirements"][0]["expected_comparison_sha256"] = "short"
    invalid_path = tmp_path / "invalid-plan.json"
    invalid_path.write_text(json.dumps(invalid_plan))
    with pytest.raises(summarize_live.LiveResultsError, match="lowercase SHA-256"):
        summarize_live.summarize_live(live_root, invalid_path)


def test_committed_launch_block_is_not_counted_as_a_model_attempt():
    live_root = ROOT / "demo" / "live" / "v2"
    blocked_path = (
        live_root / "pr32-clean" / "20260718-epr-thorough-02.blocked.json"
    )
    blocked = json.loads(blocked_path.read_text())

    assert blocked["schema_version"] == "epr.live-launch-block.v1"
    assert blocked["attempt_created"] is False
    assert blocked["process_launched"] is False
    assert blocked["model_response_received"] is False
    assert not (
        live_root / "pr32-clean" / "20260718-epr-thorough-02"
    ).exists()

    summary = summarize_live.summarize_live(live_root)
    assert summary["attempt_count"] == 1
    assert summary["status_counts"] == {"failed": 1}
    assert summary["eligible_rows"] == []
    assert summary["head_to_head_rows"] == []
