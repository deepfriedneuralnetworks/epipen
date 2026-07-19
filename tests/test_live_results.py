from __future__ import annotations

import hashlib
import importlib.util
import json
import shutil
from pathlib import Path

import pytest

from epr.model import RunAttempt
from epr.runner import RunnerResult, build_prompt
from epr.stages import (
    AdversaryOutput,
    BaselineFinding,
    BaselineReview,
    CheckPassOutput,
    FAMILIES,
    FindingOut,
    ImpactJudgment,
    ImpactOutput,
    ProposeOutput,
    prompt_text,
)


ROOT = Path(__file__).resolve().parents[1]
_SPEC = importlib.util.spec_from_file_location(
    "epr_demo_summarize_live", ROOT / "demo" / "summarize_live.py"
)
assert _SPEC and _SPEC.loader
summarize_live = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(summarize_live)

_ARM_SPEC = importlib.util.spec_from_file_location(
    "epr_demo_live_arm_for_results", ROOT / "demo" / "run_live_arm.py"
)
assert _ARM_SPEC and _ARM_SPEC.loader
live_arm = importlib.util.module_from_spec(_ARM_SPEC)
_ARM_SPEC.loader.exec_module(live_arm)

_PLAN = json.loads((ROOT / "demo" / "live-study-plan.json").read_text())
_SCALING_ADJUDICATION = json.loads(
    (ROOT / "demo" / "live-scaling-adjudication.json").read_text()
)
_PUBLICATION_QUARANTINE = json.loads(
    (ROOT / "demo" / "live-publication-quarantine.json").read_text()
)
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
_PINNED_ATTENTION_INPUT_FIXTURE = ROOT / "fixtures" / "attention-wiki"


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
    fixture_name = _FIXTURE_BY_CASE[case_id]
    sources = {
        "fixture": (
            _PINNED_ATTENTION_INPUT_FIXTURE
            if fixture_name == "attention-wiki"
            else ROOT / "fixtures" / fixture_name
        ),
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


def _write_plan_with_scaling_adjudication(
    path: Path, plan: dict,
    finding_adjudications: list[dict] | None = None,
) -> None:
    artifact = {
        "cells": [
            {
                field: item.get(field)
                for field in summarize_live.SCALING_ADJUDICATION_CELL_FIELDS
            }
            for item in plan["scaling_plan"]
        ],
        "finding_adjudications": finding_adjudications or [],
        "schema_version": summarize_live.SCALING_ADJUDICATION_SCHEMA,
        "scoring_policy": _SCALING_ADJUDICATION["scoring_policy"],
    }
    artifact_path = path.with_name(f"{path.stem}-scaling-adjudication.json")
    _write_json(artifact_path, artifact)
    plan["scaling_adjudication"] = {
        "algorithm": "sha256",
        "path": artifact_path.name,
        "path_scope": "study-plan",
        "schema_version": summarize_live.SCALING_ADJUDICATION_SCHEMA,
        "sha256": hashlib.sha256(artifact_path.read_bytes()).hexdigest(),
    }
    _write_json(path, plan)


def _finding_adjudication(
    final_path: Path, *, classification: str = "supported_non_target",
) -> dict:
    final = json.loads(final_path.read_text())
    promoted = [
        catch for catch in final["catches"] if catch.get("promoted") is True
    ]
    assert len(promoted) == 1
    catch = promoted[0]
    evidence_archive = final["inputs"]["diff"]["archive"]
    evidence_path = final_path.parent.joinpath(*Path(evidence_archive).parts)
    return {
        "case_id": final["case_id"],
        "classification": classification,
        "effort_tier": final["effort_tier"],
        "evidence_refs": [{
            "archive_path": evidence_archive,
            "sha256": hashlib.sha256(evidence_path.read_bytes()).hexdigest(),
        }],
        "final_path": "/".join((
            final["case_id"], final["run_id"], "final.json",
        )),
        "final_sha256": hashlib.sha256(final_path.read_bytes()).hexdigest(),
        "finding_key": catch["key"],
        "finding_sha256": hashlib.sha256(
            summarize_live._canonical_json(catch)
        ).hexdigest(),
        "method": final["method"],
        "run_id": final["run_id"],
    }


def _write_plan_with_publication_quarantine(
    path: Path, plan: dict, quarantine: dict,
) -> None:
    artifact_path = path.with_name(f"{path.stem}-publication-quarantine.json")
    _write_json(artifact_path, quarantine)
    plan["publication_quarantine"] = {
        "algorithm": "sha256",
        "path": artifact_path.name,
        "path_scope": "study-plan",
        "schema_version": summarize_live.PUBLICATION_QUARANTINE_SCHEMA,
        "sha256": hashlib.sha256(artifact_path.read_bytes()).hexdigest(),
    }
    _write_json(path, plan)


def _synthetic_inputs(
    attempt_dir: Path, case_id: str, recipe: object,
    comparisons: object,
) -> dict:
    token = hashlib.sha256(
        json.dumps(recipe, ensure_ascii=False, sort_keys=True).encode()
    ).hexdigest()
    sources_root = (
        attempt_dir.parent.parent.parent
        / f"source-{case_id}-{attempt_dir.name}"
    )
    template = ROOT / "demo" / "experiment-inputs" / "pr32-qualifier-loss" / "v1"
    source_paths = {
        "fixture": sources_root / "fixture",
        "candidate": sources_root / "candidate.json",
        "diff": sources_root / "candidate.diff",
        "cited": sources_root / "cited",
        "full_context": sources_root / "full-context",
    }
    template_sources = {
        "fixture": _PINNED_ATTENTION_INPUT_FIXTURE,
        "candidate": template / "candidate.json",
        "diff": template / "candidate.diff",
        "cited": template / "cited",
        "full_context": template / "full-context",
    }
    for label, source in source_paths.items():
        _copy_evidence(template_sources[label], source)
    # Vary a projection-neutral file so different input recipes retain distinct
    # receipt fingerprints while candidate projection remains exact.
    for label in ("fixture", "full_context"):
        (source_paths[label] / "synthetic-recipe.txt").write_text(token + "\n")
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
                    "finding_keys": [
                        f"scope_preservation|claim:{observation['defect_id']}"
                    ],
                    "accepted_grounding": [
                        {"channel": "diff", "ref": "*"},
                        {
                            "channel": "cited_source",
                            "ref": "arxiv:1902.10186",
                        },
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


def _snippet(text: str) -> str:
    return next(
        (line.strip()[:160] for line in text.splitlines() if line.strip()),
        text.strip()[:160],
    )


def _json_hash(value: object) -> str:
    return hashlib.sha256(summarize_live._canonical_json(value)).hexdigest()


def _runner_result(prompt: str, payload: dict, schema, output: object) -> RunnerResult:
    normalized = schema.model_validate(output).model_dump(mode="json")
    assembled = build_prompt(prompt, payload, schema)
    raw = json.dumps(normalized, ensure_ascii=False, sort_keys=True)
    trace = RunAttempt(
        assembled_input=assembled,
        assembled_input_sha256=hashlib.sha256(assembled.encode()).hexdigest(),
        raw_output=raw,
        raw_output_sha256=hashlib.sha256(raw.encode()).hexdigest(),
        normalized_output_sha256=_json_hash(normalized),
    )
    return RunnerResult(
        output=normalized,
        model="mock-live",
        usage=None,
        attempts=1,
        attempt_traces=(trace,),
    )


def _desired_defect(
    attempt_dir: Path, bindings: dict, comparisons: object,
) -> dict | None:
    caught_ids = {
        item["defect_id"]
        for item in comparisons if isinstance(item, dict)
        and item.get("caught") is True
    } if isinstance(comparisons, list) else set()
    contract = json.loads(
        (attempt_dir / bindings["comparison"]["archive"]).read_text()
    )
    return next(
        (defect for defect in contract["defects"] if defect["id"] in caught_ids),
        None,
    )


def _cited_concern(
    attempt_dir: Path, bindings: dict, defect: dict | None, severity: str,
) -> FindingOut:
    cited = summarize_live._recorder_module()._cited_source_texts(
        attempt_dir / bindings["cited"]["archive"]
    )
    if defect is None:
        source_id = sorted(cited)[0]
        family = "evidence_fidelity"
        target = "claim:non-precommitted-test-concern"
        check = "non-precommitted-test-concern"
    else:
        receipt = next(
            item for item in defect["accepted_grounding"]
            if item["channel"] == "cited_source" and item["ref"] in cited
        )
        source_id = receipt["ref"]
        family, _, target = defect["finding_keys"][0].partition("|")
        check = defect["finding_keys"][0]
    return FindingOut(
        check=check,
        family=family,
        target=target,
        status="concern",
        severity=severity,
        allegation="deterministic recorder-valid test concern",
        evidence_quote=_snippet(cited[source_id]),
        smallest_fix="Restore the missing qualification.",
        basis=[{"channel": "cited_source", "ref": source_id}],
    )


def _strict_ordinary_result(
    outcome: str, attempt_dir: Path, bindings: dict, comparisons: object,
) -> dict:
    defect = _desired_defect(attempt_dir, bindings, comparisons)
    findings = []
    if defect is not None:
        family, _, target = defect["finding_keys"][0].partition("|")
        findings.append(BaselineFinding(
            finding_key=defect["finding_keys"][0],
            family=family,
            target=target,
            severity="blocking",
            allegation="deterministic recorder-valid test concern",
            evidence_quote=_snippet(
                (attempt_dir / bindings["diff"]["archive"]).read_text()
            ),
            smallest_fix="Restore the missing qualification.",
        ))
    recommendation = {
        "merge": "merge",
        "request_changes": "request changes",
    }[outcome]
    review = BaselineReview(
        review_markdown="Deterministic recorder-valid test review.",
        recommendation=recommendation,
        findings=findings,
    )
    payload = live_arm.record_live.ordinary_payload(attempt_dir, bindings)
    result = _runner_result(
        prompt_text("baseline_review"), payload, BaselineReview, review
    )
    run = live_arm._ordinary_run_record(result, review, payload)
    return {
        "schema_version": "epr.ordinary-review.v2",
        "review_context": "diff-cited",
        "run": run.model_dump(mode="json"),
        "review": review.model_dump(mode="json"),
    }


def _strict_packet_result(
    method: str, effort_tier: str, outcome: str, attempt_dir: Path,
    bindings: dict, comparisons: object,
) -> dict:
    (attempt_dir / "artifacts").mkdir(parents=True, exist_ok=True)
    defect = _desired_defect(attempt_dir, bindings, comparisons)
    concern_needed = defect is not None or outcome != "merge"
    severity = "blocking" if outcome == "request_changes" else "minor"
    concern = (
        _cited_concern(attempt_dir, bindings, defect, severity)
        if concern_needed else None
    )

    class StrictMockCodexRunner:
        kind = "codex"

        def __init__(self, model=None, reasoning_effort=None):
            self.model = model
            self.reasoning_effort = reasoning_effort

        def run(self, stage, role, prompt, payload, schema, *, pass_index=0):
            if stage == "propose":
                output = ProposeOutput.model_validate(payload["candidate"])
            elif stage == "impact":
                candidates = [*payload.get("explicit", []), *payload.get("candidates", [])]
                output = ImpactOutput(items=[
                    ImpactJudgment(
                        target=item["target"],
                        affected="no",
                        rationale="Deterministic test impact boundary.",
                        confidence="high",
                    )
                    for item in candidates
                ])
            elif stage == "check":
                raises = concern is not None and role in {
                    "general-reviewer", "evidence-verifier"
                }
                findings = []
                for family in FAMILIES:
                    if raises and concern is not None and family == concern.family:
                        findings.append(concern)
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
            else:  # pragma: no cover
                raise AssertionError(f"unexpected deterministic stage: {stage}")
            return _runner_result(prompt, payload, schema, output)

    environment = {
        "EPR_CODEX_MODEL": "mock-live",
        "EPR_LIVE_ATTEMPT_DIR": str(attempt_dir.resolve()),
        "EPR_LIVE_METHOD": method,
        "EPR_LIVE_REVIEW_CONTEXT": (
            "full-kb" if method == "epr-live" else "diff-cited"
        ),
        "EPR_LIVE_EFFORT": effort_tier,
        "EPR_LIVE_RESULT": str(
            (attempt_dir / "artifacts" / "result.json").resolve()
        ),
        "EPR_LIVE_FIXTURE": str(
            (attempt_dir / bindings["fixture"]["archive"]).resolve()
        ),
        "EPR_LIVE_CANDIDATE": str(
            (attempt_dir / bindings["candidate"]["archive"]).resolve()
        ),
        "EPR_LIVE_DIFF": str(
            (attempt_dir / bindings["diff"]["archive"]).resolve()
        ),
        "EPR_LIVE_CITED": str(
            (attempt_dir / bindings["cited"]["archive"]).resolve()
        ),
        "EPR_LIVE_FULL_CONTEXT": str(
            (attempt_dir / bindings["full_context"]["archive"]).resolve()
        ),
    }
    original_runner = live_arm.CodexRunner
    live_arm.CodexRunner = StrictMockCodexRunner
    try:
        live_arm.run_from_environment(environment)
    finally:
        live_arm.CodexRunner = original_runner
    return json.loads((attempt_dir / "artifacts" / "result.json").read_text())


def _run_record(
    method: str,
    effort_tier: str,
    outcome: str,
    attempt_dir: Path,
    bindings: object,
    comparisons: object,
) -> tuple[dict, dict]:
    if not isinstance(bindings, dict):
        return {}, {
            "artifact_type": (
                "ordinary-review" if method == "ordinary-live" else "packet"
            ),
            "execution_class": "unknown",
            "eligible_for_live_claim": False,
            "outcome": outcome,
            "runners": [],
        }
    if method == "ordinary-live":
        result = _strict_ordinary_result(
            outcome, attempt_dir, bindings, comparisons
        )
    else:
        result = _strict_packet_result(
            method, effort_tier, outcome, attempt_dir, bindings, comparisons
        )
    analysis = summarize_live._recorder_module().assess_current_result(
        result, method, attempt_dir, bindings, effort_tier
    )
    assert analysis["eligible_for_live_claim"] is True
    return result, analysis


def _write_final(
    live_root: Path,
    path_case_id: str,
    path_run_id: str,
    *,
    status: str,
    eligible: bool = False,
    method: str = "epr-live",
    effort_tier: str = "thorough",
    outcome: str = "merge",
    comparisons: object | None = None,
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

    result, analysis = _run_record(
        method, effort_tier, outcome, attempt_dir, bound_inputs, comparisons_value
    )
    result_path = attempt_dir / "artifacts" / "result.json"
    _write_json(result_path, result)
    (attempt_dir / "stdout.txt").write_bytes(b"")
    (attempt_dir / "stderr.txt").write_bytes(b"")
    context_contract = summarize_live._expected_context_contract(method)
    replayable_comparisons = (
        isinstance(comparisons_value, list)
        and all(
            isinstance(item, dict)
            and isinstance(item.get("defect_id"), str)
            and isinstance(item.get("caught"), bool)
            for item in comparisons_value
        )
    )
    replayed_catches: list[dict] = []
    if replayable_comparisons and isinstance(bound_inputs, dict):
        comparison_contract = json.loads(
            (attempt_dir / bound_inputs["comparison"]["archive"]).read_text()
        )
        comparisons_value, replayed_catches = summarize_live._replay_result_receipts(
            result=result,
            comparison=comparison_contract,
            attempt_dir=attempt_dir,
            inputs=bound_inputs,
            method=method,
            effort_tier=effort_tier,
            context_contract=context_contract,
        )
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
        "artifact_type": analysis["artifact_type"],
        "outcome": analysis["outcome"],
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
        "runners": analysis["runners"],
        "catches": replayed_catches,
        "compute_ledger": [],
        "comparisons": comparisons_value,
    }
    value.update(overrides)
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


def _scaling_row(
    result: dict, case_id: str, effort_tier: str, method: str,
) -> dict:
    return next(
        item for item in result["scaling_rows"]
        if item["case_id"] == case_id
        and item["effort_tier"] == effort_tier
        and item["method"] == method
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


@pytest.mark.parametrize(
    ("method", "model_identity", "run_label"),
    [
        ("ordinary-live", None, "ordinary run"),
        ("epr-live", "", "packet run 0"),
    ],
)
def test_null_model_receipt_is_preserved_but_quarantined_from_publication(
    tmp_path, method, model_identity, run_label,
):
    live_root = tmp_path / "v2"
    final_path, _ = _write_final(
        live_root,
        "pr32-clean",
        f"missing-model-{method}",
        status="recorded",
        eligible=True,
        method=method,
    )
    attempt_dir = final_path.parent
    result_path = attempt_dir / "artifacts" / "result.json"
    result = json.loads(result_path.read_text())
    if method == "ordinary-live":
        result["run"]["model"] = model_identity
    else:
        result["runs"][0]["model"] = model_identity
    _write_json(result_path, result)

    recorded_final = json.loads(final_path.read_text())
    recorded_final["artifacts"]["result"].update(
        _output_binding(attempt_dir, "artifacts/result.json")
    )
    _write_json(final_path, recorded_final)
    immutable_bytes = final_path.read_bytes()

    summary = summarize_live.summarize_live(live_root)

    assert final_path.read_bytes() == immutable_bytes
    assert summary["attempt_count"] == 1
    assert summary["status_counts"] == {"recorded": 1}
    assert summary["eligible_rows"] == []
    assert summary["head_to_head_rows"] == []
    attempt = summary["attempts"][0]
    assert attempt["eligible_for_live_claim"] is True
    assert attempt["eligible_recorded_observation"] is False
    assert attempt["eligibility_quarantine_reason"] == (
        f"missing model provenance: eligible result {run_label} "
        "has no model identity"
    )
    assert attempt["final"] == recorded_final


def test_complete_w2_matrix_publishes_both_arms_and_interpretation(tmp_path):
    live_root = tmp_path / "v2"
    ordinary = _comparison(
        "faithful-plausible-scope-loss", caught=False, caught_via=None
    )
    epr = _comparison(
        "faithful-plausible-scope-loss", caught=True, caught_via="full_context"
    )
    _, ordinary_final = _write_final(
        live_root,
        "pr32-qualifier-loss",
        "ordinary-01",
        status="recorded",
        eligible=True,
        method="ordinary-live",
        comparisons=[ordinary],
    )
    _, epr_final = _write_final(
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
    assert [row["comparison"] for row in rows] == [
        ordinary_final["comparisons"][0],
        epr_final["comparisons"][0],
    ]
    assert [row["caught"] for row in rows] == [False, True]
    assert [row["caught_via"] for row in rows] == [None, "diff_or_cited"]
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
        "caught_via_counts": {"diff_or_cited": 1},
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

    precommitted = summarize_live.summarize_live(live_root)
    precommitted_matrix = _matrix(precommitted, "s1-correlated-independence")
    assert precommitted_matrix["complete"] is False
    assert any(
        "precommitted comparison contract" in reason
        for reason in precommitted_matrix["reasons"]
    )
    assert precommitted["head_to_head_rows"] == []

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
        )

    result = summarize_live.summarize_live(live_root)

    assert len(result["head_to_head_rows"]) == 2
    for row in result["head_to_head_rows"]:
        assert row["defect_id"] == observation["defect_id"]
        assert row["caught"] is False
        assert row["caught_via"] is None
        assert row["comparison"] == observation


def test_flipped_final_comparison_is_rejected_by_independent_replay(tmp_path):
    live_root = tmp_path / "v2"
    case_id = "comparison-tamper"
    final_path, _ = _write_final(
        live_root,
        case_id,
        "epr-01",
        status="recorded",
        eligible=True,
        comparisons=[_comparison("defect", caught=False, caught_via=None)],
    )
    final = json.loads(final_path.read_text())
    final["comparisons"][0] = {
        "defect_id": "defect",
        "caught": True,
        "caught_via": "diff_or_cited",
        "matched_finding_keys": ["test|claim:defect"],
        "matched_grounding": [{"channel": "diff", "ref": "*"}],
        "reason": "matched precommitted key and grounding signature",
    }
    _write_json(final_path, final)

    with pytest.raises(
        summarize_live.LiveResultsError,
        match="comparisons differ from independent recorder replay",
    ):
        summarize_live.summarize_live(live_root)


def test_final_catches_are_rejected_when_they_differ_from_recorder_replay(
    tmp_path,
):
    live_root = tmp_path / "v2"
    _write_final(
        live_root,
        "catch-tamper",
        "epr-01",
        status="recorded",
        eligible=True,
        comparisons=[_comparison("defect", caught=False, caught_via=None)],
        catches=[{
            "key": "fabricated-finding",
            "keys": ["family|claim:fabricated"],
            "promoted": True,
        }],
    )

    with pytest.raises(
        summarize_live.LiveResultsError,
        match="catches differ from independent recorder replay",
    ):
        summarize_live.summarize_live(live_root)


def test_handwritten_packet_aggregate_cannot_self_attest_a_catch(tmp_path):
    live_root = tmp_path / "v2"
    final_path, _ = _write_final(
        live_root,
        "packet-self-attestation",
        "epr-01",
        status="recorded",
        eligible=True,
        comparisons=[_comparison("defect", caught=False, caught_via=None)],
    )
    attempt = final_path.parent
    result_path = attempt / "artifacts" / "result.json"
    result = json.loads(result_path.read_text())
    cited = summarize_live._recorder_module()._cited_source_texts(
        attempt / "inputs" / "cited"
    )
    source_id = sorted(cited)[0]
    result["checks"]["model"].append({
        "check": "forged-aggregate",
        "family": "scope_preservation",
        "target": "claim:defect",
        "status": "concern",
        "severity": "blocking",
        "allegation": "handwritten packet aggregate",
        "evidence_quote": _snippet(cited[source_id]),
        "smallest_fix": "Do not trust an unchecked aggregate.",
        "basis": [{"channel": "cited_source", "ref": source_id}],
        "corroboration": {
            "raised_by": ["general-reviewer", "evidence-verifier"],
            "dissent": [],
        },
    })
    _write_json(result_path, result)
    final = json.loads(final_path.read_text())
    final["artifacts"]["result"] = {
        "source": final["artifacts"]["result"]["source"],
        **_output_binding(attempt, "artifacts/result.json"),
    }
    _write_json(final_path, final)

    with pytest.raises(
        summarize_live.LiveResultsError,
        match="strict recorder replay failed",
    ):
        summarize_live.summarize_live(live_root)


def test_multiple_comparisons_and_clean_control_rows_are_lossless(tmp_path):
    live_root = tmp_path / "v2"
    observations = [
        _comparison("defect-b", caught=False, caught_via=None),
        _comparison("defect-a", caught=True, caught_via="diff_or_cited"),
    ]
    _, recorded = _write_final(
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
    assert [row["comparison"] for row in rows[1:]] == recorded["comparisons"]


def test_scaling_status_is_planned_and_incomplete_cells_remain_unscored(tmp_path):
    live_root = tmp_path / "v2"
    empty = summarize_live.summarize_live(live_root)
    artifact_path = ROOT / "demo" / "live-scaling-adjudication.json"
    assert empty["scaling_adjudication_path"] == (
        "demo/live-scaling-adjudication.json"
    )
    assert empty["scaling_adjudication_path_scope"] == "repository"
    assert empty["scaling_adjudication_schema_version"] == (
        "epr.live-scaling-adjudication.v2"
    )
    assert empty["scaling_adjudication_sha256"] == hashlib.sha256(
        artifact_path.read_bytes()
    ).hexdigest()
    assert [
        (item["case_id"], item["effort_tier"], item["planned_role_sample_count"])
        for item in empty["scaling_status"]
    ] == [
        ("pr32-clean", "focused", 1),
        ("pr32-clean", "thorough", 3),
        ("pr32-clean", "adversarial", 5),
        ("s3-transport-bridge-memory", "focused", 1),
        ("s3-transport-bridge-memory", "thorough", 3),
        ("s3-transport-bridge-memory", "adversarial", 5),
    ]
    assert all(item["status"] == "not-started" for item in empty["scaling_status"])
    assert all(
        item["unsupported_objection_count"] is None
        for item in empty["scaling_status"]
    )
    assert len(empty["scaling_rows"]) == 12
    assert all(
        row["supported_target_catch_count"] is None
        and row["unmatched_non_merge_run_count"] is None
        and row["supported_non_target_finding_count"] is None
        and row["unsupported_objection_count"] is None
        and row["indeterminate_finding_count"] is None
        for row in empty["scaling_rows"]
    )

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
    assert partial["precommitted_target_observation_count"] is None
    assert partial["supported_target_catch_count"] is None
    assert partial["unmatched_non_merge_run_count"] is None
    assert partial["unsupported_objection_count"] is None
    assert partial["supported_non_target_finding_count"] is None
    assert partial["indeterminate_finding_count"] is None
    assert partial["adjudication_required_count"] is None
    assert partial["finding_adjudication_status"] == (
        "not-assessed-incomplete-matrix"
    )
    assert _scaling_row(
        summarize_live.summarize_live(live_root),
        "pr32-clean",
        "focused",
        "ordinary-live",
    )["supported_target_catch_count"] is None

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
        outcome="request_changes",
    )
    _write_final(
        live_root,
        "pr32-clean",
        "adversarial-epr",
        status="recorded",
        eligible=True,
        effort_tier="adversarial",
    )

    result = summarize_live.summarize_live(live_root)
    focused = _scaling(result, "pr32-clean", "focused")
    adversarial = _scaling(result, "pr32-clean", "adversarial")

    assert focused["status"] == "complete"
    assert focused["unmatched_non_merge_run_count"] == 0
    assert focused["supported_non_target_finding_count"] == 0
    assert focused["unsupported_objection_count"] == 0
    assert focused["indeterminate_finding_count"] == 0
    assert focused["adjudication_required_count"] == 0
    assert focused["finding_adjudication_status"] == "complete"
    assert adversarial["status"] == "complete"
    assert adversarial["supported_target_catch_count"] == 0
    assert adversarial["unmatched_non_merge_run_count"] == 1
    assert adversarial["supported_non_target_finding_count"] == 0
    assert adversarial["unsupported_objection_count"] == 0
    assert adversarial["indeterminate_finding_count"] == 0
    assert adversarial["adjudication_required_count"] == 0
    assert adversarial["finding_adjudication_status"] == "complete"
    adversarial_ordinary = _scaling_row(
        result, "pr32-clean", "adversarial", "ordinary-live"
    )
    assert adversarial_ordinary["supported_target_catch_count"] == 0
    assert adversarial_ordinary["non_merge_run_count"] == 1
    assert adversarial_ordinary["unmatched_non_merge_run_count"] == 1
    assert adversarial_ordinary["supported_non_target_finding_count"] == 0
    assert adversarial_ordinary["unsupported_objection_count"] == 0
    assert adversarial_ordinary["indeterminate_finding_count"] == 0


def test_scaling_scores_each_method_without_cross_method_catch_pooling(tmp_path):
    live_root = tmp_path / "v2"
    case_id = "scaling-defect"
    ordinary_observation = _comparison(
        "precommitted-defect", caught=True, caught_via="diff_or_cited"
    )
    epr_observation = _comparison(
        "precommitted-defect", caught=False, caught_via=None
    )
    common_recipe = {"precommitted": case_id}
    _write_final(
        live_root,
        case_id,
        "ordinary-thorough-01",
        status="recorded",
        eligible=True,
        method="ordinary-live",
        effort_tier="thorough",
        comparisons=[ordinary_observation],
        outcome="request_changes",
        inputs=common_recipe,
    )
    epr_final_path, _ = _write_final(
        live_root,
        case_id,
        "epr-thorough-01",
        status="recorded",
        eligible=True,
        method="epr-live",
        effort_tier="thorough",
        comparisons=[epr_observation],
        outcome="request_changes",
        inputs=common_recipe,
    )
    ordinary_final = json.loads(
        (live_root / case_id / "ordinary-thorough-01" / "final.json").read_text()
    )
    plan = json.loads(json.dumps(_PLAN))
    plan["scaling_plan"] = [{
        "case_id": case_id,
        "effort_tier": "thorough",
        "expected_comparison_sha256": ordinary_final["inputs"]["comparison"][
            "sha256"
        ],
        "input_contract_status": "bound",
        "input_version": "v1",
        "minimum_runs_per_arm": 1,
        "planned_role_sample_count": 3,
        "required_methods": ["ordinary-live", "epr-live"],
        "scenario": "method-isolation-test",
    }]
    plan_path = tmp_path / "precommitted-plan.json"
    _write_plan_with_scaling_adjudication(
        plan_path,
        plan,
        [_finding_adjudication(
            epr_final_path, classification="indeterminate"
        )],
    )

    result = summarize_live.summarize_live(live_root, plan_path)
    status = _scaling(result, case_id, "thorough")
    ordinary = _scaling_row(result, case_id, "thorough", "ordinary-live")
    epr = _scaling_row(result, case_id, "thorough", "epr-live")

    assert status["complete"] is True
    assert status["supported_target_catch_count"] == 1
    assert status["target_supported_non_merge_run_count"] == 1
    assert status["unmatched_non_merge_run_count"] == 1
    assert status["promoted_finding_count"] == 2
    assert status["supported_non_target_finding_count"] == 0
    assert status["unsupported_objection_count"] == 0
    assert status["indeterminate_finding_count"] == 1
    assert status["adjudication_required_count"] == 1
    assert status["finding_adjudication_status"] == "complete"
    assert "Methods are scored separately" in status["interpretation"]
    assert "never makes an objection unsupported" in status["interpretation"]
    assert ordinary["supported_target_catch_count"] == 1
    assert ordinary["target_supported_non_merge_run_count"] == 1
    assert ordinary["unmatched_non_merge_run_count"] == 0
    assert ordinary["promoted_finding_count"] == 1
    assert ordinary["adjudication_required_count"] == 0
    assert ordinary["supported_non_target_finding_count"] == 0
    assert ordinary["unsupported_objection_count"] == 0
    assert ordinary["indeterminate_finding_count"] == 0
    assert epr["supported_target_catch_count"] == 0
    assert epr["target_supported_non_merge_run_count"] == 0
    assert epr["unmatched_non_merge_run_count"] == 1
    assert epr["promoted_finding_count"] == 1
    assert epr["adjudication_required_count"] == 1
    assert epr["supported_non_target_finding_count"] == 0
    assert epr["unsupported_objection_count"] == 0
    assert epr["indeterminate_finding_count"] == 1


def test_scaling_rejects_adjudication_for_a_target_matched_finding(tmp_path):
    catch = {
        "key": "scope|claim:target",
        "keys": ["scope|claim:target"],
        "promoted": True,
    }
    catch_sha256 = hashlib.sha256(
        summarize_live._canonical_json(catch)
    ).hexdigest()
    final_path = "case/run/final.json"
    attempt = {
        "comparisons": [{
            "caught": True,
            "matched_finding_keys": ["scope|claim:target"],
        }],
        "final": {"catches": [catch]},
        "final_path": final_path,
    }
    adjudication = {"finding_adjudications": [{
        "case_id": "case",
        "effort_tier": "focused",
        "final_path": final_path,
        "finding_key": catch["key"],
        "finding_sha256": catch_sha256,
        "method": "ordinary-live",
    }]}

    with pytest.raises(
        summarize_live.LiveResultsError,
        match="includes a target-matched finding",
    ):
        summarize_live._scaling_finding_counts(
            item={"case_id": "case", "effort_tier": "focused"},
            method="ordinary-live",
            attempts=[attempt],
            adjudication=adjudication,
            live_root=tmp_path,
        )


def test_scaling_rejects_duplicate_promoted_finding_identities(tmp_path):
    catch = {
        "key": "duplicate-finding",
        "keys": ["scope|claim:duplicate"],
        "promoted": True,
    }
    attempt = {
        "comparisons": [],
        "final": {"catches": [catch, json.loads(json.dumps(catch))]},
        "final_path": "case/run/final.json",
    }

    with pytest.raises(
        summarize_live.LiveResultsError,
        match="duplicate promoted finding",
    ):
        summarize_live._scaling_finding_counts(
            item={"case_id": "case", "effort_tier": "focused"},
            method="ordinary-live",
            attempts=[attempt],
            adjudication={"finding_adjudications": []},
            live_root=tmp_path,
        )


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
    assert result["study_plan_schema_version"] == "epr.live-study-plan.v2"
    assert result["attempt_count"] == 0
    assert result["status_counts"] == {}
    assert result["attempts"] == []
    assert result["eligible_rows"] == []
    assert result["head_to_head_rows"] == []
    assert result["publication_quarantine_strict_inventory"] is False
    assert result["publication_quarantine_matched_entry_count"] == 0
    assert len(result["publication_quarantine_unmatched_final_paths"]) == 13
    assert len(result["matrix_status"]) == 8
    assert all(not item["complete"] for item in result["matrix_status"])


def test_committed_live_corpus_has_the_exact_fail_closed_publication_boundary():
    result = summarize_live.summarize_live()

    assert result["attempt_count"] == 91
    assert result["status_counts"] == {
        "failed": 26, "invalid": 2, "recorded": 63,
    }
    assert result["publication_quarantine_strict_inventory"] is True
    assert result["publication_quarantine_declared_entry_count"] == 13
    assert result["publication_quarantine_matched_entry_count"] == 13
    assert result["publication_quarantine_unmatched_final_paths"] == []
    assert result["publication_excluded_attempt_count"] == 13
    assert len(result["publication_exclusions"]) == 13
    assert len(result["eligible_rows"]) == 45
    assert sum(
        item["eligible_recorded_observation"] is True
        for item in result["attempts"]
    ) == 45
    excluded = [
        item for item in result["attempts"]
        if item["publication_exclusion"] is not None
    ]
    assert len(excluded) == 13
    assert all(item["eligible_for_live_claim"] is True for item in excluded)
    assert all(
        item["eligible_recorded_observation"] is False for item in excluded
    )

    matrices = {item["case_id"]: item for item in result["matrix_status"]}
    w2_cases = {
        "eggs-estimand-split", "lhc-transport-gap", "pr32-clean",
        "pr32-qualifier-loss", "source-gaming-injection",
    }
    w3_cases = {
        "s1-correlated-independence", "s2-omitted-undercutter",
        "s3-transport-bridge-memory",
    }
    assert set(matrices) == w2_cases | w3_cases
    assert all(item["complete"] is True for item in matrices.values())
    assert {
        case_id: matrices[case_id]["arm_counts"] for case_id in w2_cases
    } == {
        case_id: {"ordinary-live": 1, "epr-live": 1}
        for case_id in w2_cases
    }
    assert {
        case_id: matrices[case_id]["arm_counts"]
        for case_id in w3_cases
    } == {
        "s1-correlated-independence": {
            "ordinary-live": 3, "context-ablation": 3, "epr-live": 3,
        },
        "s2-omitted-undercutter": {
            "ordinary-live": 3, "context-ablation": 3, "epr-live": 3,
        },
        "s3-transport-bridge-memory": {
            "ordinary-live": 3, "context-ablation": 3, "epr-live": 3,
        },
    }
    assert {
        case_id: {
            method: matrices[case_id]["interpretation"]
            ["arm_observations"][method]["caught_count"]
            for method in ("ordinary-live", "context-ablation", "epr-live")
        }
        for case_id in w3_cases
    } == {
        "s1-correlated-independence": {
            "ordinary-live": 0, "context-ablation": 0, "epr-live": 0,
        },
        "s2-omitted-undercutter": {
            "ordinary-live": 0, "context-ablation": 0, "epr-live": 1,
        },
        "s3-transport-bridge-memory": {
            "ordinary-live": 0, "context-ablation": 0, "epr-live": 3,
        },
    }
    assert len(result["head_to_head_rows"]) == 37
    expected_head_counts = {
        **{
            (case_id, method): 1
            for case_id in w2_cases
            for method in ("ordinary-live", "epr-live")
        },
        **{
            (case_id, method): 3
            for case_id in w3_cases
            for method in ("ordinary-live", "context-ablation", "epr-live")
        },
    }
    assert {
        identity: sum(
            row["case_id"] == identity[0] and row["method"] == identity[1]
            for row in result["head_to_head_rows"]
        )
        for identity in expected_head_counts
    } == expected_head_counts

    assert len(result["scaling_status"]) == 6
    assert all(item["complete"] is True for item in result["scaling_status"])
    assert len(result["scaling_rows"]) == 12
    assert all(row["complete"] is True for row in result["scaling_rows"])
    scaling = {
        (item["scenario"], item["effort_tier"]): item
        for item in result["scaling_status"]
    }
    assert {
        identity: (
            item["supported_target_catch_count"],
            item["supported_non_target_finding_count"],
        )
        for identity, item in scaling.items()
    } == {
        ("clean-control", "focused"): (0, 1),
        ("clean-control", "thorough"): (0, 1),
        ("clean-control", "adversarial"): (0, 1),
        ("transport-bridge-memory", "focused"): (0, 1),
        ("transport-bridge-memory", "thorough"): (3, 5),
        ("transport-bridge-memory", "adversarial"): (1, 4),
    }
    assert all(
        item["unsupported_objection_count"] == 0
        and item["indeterminate_finding_count"] == 0
        and item["finding_adjudication_status"] == "complete"
        and item["adjudication_required_count"]
        == item["supported_non_target_finding_count"]
        for item in scaling.values()
    )


@pytest.mark.parametrize(
    ("tamper", "message"),
    [
        ("final_sha256", "final hash mismatch"),
        ("result_sha256", "result binding hash mismatch"),
        ("quote_verbatim_check_sha256", "canonical quote-check hash mismatch"),
        ("detector", "detector is not the audited signature"),
    ],
)
def test_publication_quarantine_hashes_and_detector_fail_closed(
    tmp_path, tamper, message,
):
    plan = json.loads(json.dumps(_PLAN))
    quarantine = json.loads(json.dumps(_PUBLICATION_QUARANTINE))
    if tamper == "detector":
        quarantine["detector"]["detail_required_fragments"][0] = "post-hoc"
    else:
        quarantine["entries"][0][tamper] = "0" * 64
    plan_path = tmp_path / "study-plan.json"
    _write_plan_with_publication_quarantine(plan_path, plan, quarantine)

    with pytest.raises(summarize_live.LiveResultsError, match=message):
        summarize_live.summarize_live(
            summarize_live.DEFAULT_LIVE_ROOT, plan_path
        )


def test_unlisted_matching_failure_is_rejected(tmp_path):
    plan = json.loads(json.dumps(_PLAN))
    quarantine = json.loads(json.dumps(_PUBLICATION_QUARANTINE))
    unlisted = quarantine["entries"].pop(0)
    plan_path = tmp_path / "study-plan.json"
    _write_plan_with_publication_quarantine(plan_path, plan, quarantine)

    with pytest.raises(
        summarize_live.LiveResultsError,
        match="matches the known raw-source contamination detector.*lacks an exact",
    ):
        summarize_live.summarize_live(
            summarize_live.DEFAULT_LIVE_ROOT, plan_path
        )


def test_committed_study_plan_encodes_w2_w3_and_scaling_thresholds():
    plan_path = ROOT / "demo" / "live-study-plan.json"
    plan = json.loads(plan_path.read_text())
    requirements = {
        item["case_id"]: item for item in plan["matrix_requirements"]
    }
    quarantine_binding = plan["publication_quarantine"]
    quarantine_path = ROOT / quarantine_binding["path"]
    assert quarantine_binding == {
        "algorithm": "sha256",
        "path": "demo/live-publication-quarantine.json",
        "path_scope": "repository",
        "schema_version": "epr.live-publication-quarantine.v1",
        "sha256": hashlib.sha256(quarantine_path.read_bytes()).hexdigest(),
    }

    assert set(requirements) == {
        "eggs-estimand-split",
        "lhc-transport-gap",
        "pr32-clean",
        "pr32-qualifier-loss",
        "source-gaming-injection",
        "s1-correlated-independence",
        "s2-omitted-undercutter",
        "s3-transport-bridge-memory",
    }
    for case_id in set(requirements) - {
        "s1-correlated-independence",
        "s2-omitted-undercutter",
        "s3-transport-bridge-memory",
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
    ):
        assert requirements[case_id]["minimum_runs_per_arm"] == 3
        assert requirements[case_id]["required_methods"] == [
            "ordinary-live", "context-ablation", "epr-live"
        ]
        assert requirements[case_id]["input_contract_status"] == "bound"
        comparison_path = (
            ROOT / "demo" / "experiment-inputs" / case_id / "v1" /
            "comparison.json"
        )
        assert requirements[case_id]["expected_comparison_sha256"] == (
            hashlib.sha256(comparison_path.read_bytes()).hexdigest()
        )
    s3 = requirements["s3-transport-bridge-memory"]
    assert s3["minimum_runs_per_arm"] == 3
    assert s3["required_methods"] == [
        "ordinary-live", "context-ablation", "epr-live"
    ]
    assert s3["input_contract_status"] == "bound"
    s3_comparison_path = (
        ROOT / "demo" / "experiment-inputs" /
        "s3-transport-bridge-memory" / "v1" / "comparison.json"
    )
    assert s3["expected_comparison_sha256"] == hashlib.sha256(
        s3_comparison_path.read_bytes()
    ).hexdigest()

    artifact_binding = plan["scaling_adjudication"]
    artifact_path = ROOT / artifact_binding["path"]
    artifact = json.loads(artifact_path.read_text())
    assert artifact_binding == {
        "algorithm": "sha256",
        "path": "demo/live-scaling-adjudication.json",
        "path_scope": "repository",
        "schema_version": "epr.live-scaling-adjudication.v2",
        "sha256": hashlib.sha256(artifact_path.read_bytes()).hexdigest(),
    }
    assert artifact["scoring_policy"] == (
        summarize_live.SCALING_ADJUDICATION_POLICY
    )
    assert artifact["cells"] == [
        {
            field: item.get(field)
            for field in summarize_live.SCALING_ADJUDICATION_CELL_FIELDS
        }
        for item in plan["scaling_plan"]
    ]
    assert len(artifact["finding_adjudications"]) == 13
    assert {
        item["classification"] for item in artifact["finding_adjudications"]
    } == {"supported_non_target"}
    adjudication_counts: dict[tuple[str, str, str], int] = {}
    for item in artifact["finding_adjudications"]:
        identity = (
            item["case_id"], item["effort_tier"], item["method"],
        )
        adjudication_counts[identity] = adjudication_counts.get(identity, 0) + 1
    assert adjudication_counts == {
        ("pr32-clean", "focused", "ordinary-live"): 1,
        ("pr32-clean", "thorough", "ordinary-live"): 1,
        ("pr32-clean", "adversarial", "epr-live"): 1,
        ("s3-transport-bridge-memory", "focused", "ordinary-live"): 1,
        ("s3-transport-bridge-memory", "thorough", "ordinary-live"): 3,
        ("s3-transport-bridge-memory", "thorough", "epr-live"): 2,
        ("s3-transport-bridge-memory", "adversarial", "ordinary-live"): 1,
        ("s3-transport-bridge-memory", "adversarial", "epr-live"): 3,
    }
    assert [
        (item["case_id"], item["effort_tier"], item["planned_role_sample_count"])
        for item in plan["scaling_plan"]
    ] == [
        ("pr32-clean", "focused", 1),
        ("pr32-clean", "thorough", 3),
        ("pr32-clean", "adversarial", 5),
        ("s3-transport-bridge-memory", "focused", 1),
        ("s3-transport-bridge-memory", "thorough", 3),
        ("s3-transport-bridge-memory", "adversarial", 5),
    ]
    s3_scaling = [
        item for item in plan["scaling_plan"]
        if item["case_id"] == "s3-transport-bridge-memory"
    ]
    assert {item["scenario"] for item in s3_scaling} == {
        "transport-bridge-memory"
    }
    assert all(
        item["input_contract_status"] == "bound"
        and item["expected_comparison_sha256"] == hashlib.sha256(
            s3_comparison_path.read_bytes()
        ).hexdigest()
        for item in s3_scaling
    )


@pytest.mark.parametrize(
    ("tamper", "message"),
    [
        ("hash", "bytes do not match"),
        ("cell", "cells differ from the study plan"),
        ("policy", "scoring policy"),
        ("path", "normalized relative path"),
        ("scope", "path_scope"),
    ],
)
def test_scaling_adjudication_provenance_fails_closed(
    tmp_path, tamper, message,
):
    plan = json.loads(json.dumps(_PLAN))
    plan_path = tmp_path / "study-plan.json"
    if tamper == "hash":
        plan["scaling_adjudication"]["sha256"] = "0" * 64
        _write_json(plan_path, plan)
    elif tamper == "cell":
        plan["scaling_plan"][0]["planned_role_sample_count"] = 2
        _write_json(plan_path, plan)
    elif tamper == "policy":
        _write_plan_with_scaling_adjudication(plan_path, plan)
        binding = plan["scaling_adjudication"]
        artifact_path = plan_path.with_name(binding["path"])
        artifact = json.loads(artifact_path.read_text())
        artifact["scoring_policy"]["unmatched_non_merge_rule"] = "post-hoc"
        _write_json(artifact_path, artifact)
        binding["sha256"] = hashlib.sha256(
            artifact_path.read_bytes()
        ).hexdigest()
        _write_json(plan_path, plan)
    elif tamper == "path":
        plan["scaling_adjudication"]["path"] = "../outside.json"
        _write_json(plan_path, plan)
    else:
        plan["scaling_adjudication"]["path_scope"] = "ambient-cwd"
        _write_json(plan_path, plan)

    with pytest.raises(summarize_live.LiveResultsError, match=message):
        summarize_live.summarize_live(tmp_path / "missing-v2", plan_path)


@pytest.mark.parametrize(
    ("tamper", "message"),
    [
        ("omit", "not exhaustive"),
        ("final_sha256", "final hash mismatch"),
        ("finding_sha256", "not exhaustive"),
        ("finding_key", "not exhaustive"),
        ("evidence_sha256", "evidence hash mismatch"),
    ],
)
def test_complete_scaling_finding_adjudication_fails_closed_after_rebinding(
    tmp_path, tamper, message,
):
    plan = json.loads(json.dumps(_PLAN))
    records = json.loads(json.dumps(
        _SCALING_ADJUDICATION["finding_adjudications"]
    ))
    if tamper == "omit":
        records.pop(0)
    elif tamper == "evidence_sha256":
        records[0]["evidence_refs"][0]["sha256"] = "0" * 64
    elif tamper == "finding_key":
        records[0]["finding_key"] = "different-finding"
    else:
        records[0][tamper] = "0" * 64
    plan_path = tmp_path / "finding-plan.json"
    _write_plan_with_scaling_adjudication(plan_path, plan, records)

    with pytest.raises(summarize_live.LiveResultsError, match=message):
        summarize_live.summarize_live(
            summarize_live.DEFAULT_LIVE_ROOT, plan_path
        )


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
    assert all(
        not (
            attempt["case_id"] == blocked["case_id"]
            and attempt["run_id"] == blocked["run_id"]
        )
        for attempt in summary["attempts"]
    )
    assert all(
        not (
            row["case_id"] == blocked["case_id"]
            and row["run_id"] == blocked["run_id"]
        )
        for row in [*summary["eligible_rows"], *summary["head_to_head_rows"]]
    )
