"""Publish deterministic live-study status without rewriting recorded evidence.

Every immutable v2 ``final.json`` remains visible in ``attempts`` and every
eligible recorded observation remains visible in ``eligible_rows``.  A row is
promoted to ``head_to_head_rows`` only when the committed study plan has a
complete, balanced ordinary/EPR matrix whose input bindings match exactly.

This command writes nothing.  It emits a deterministic JSON document to stdout.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
import sys
from collections import Counter
from pathlib import Path, PurePosixPath
from typing import Any, Mapping, Sequence


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_LIVE_ROOT = ROOT / "demo" / "live" / "v2"
DEFAULT_STUDY_PLAN = ROOT / "demo" / "live-study-plan.json"
SUMMARY_SCHEMA = "epr.live-results.v2"
FINAL_SCHEMA = "epr.live-attempt.v2"
STUDY_PLAN_SCHEMA = "epr.live-study-plan.v2"
SCALING_ADJUDICATION_SCHEMA = "epr.live-scaling-adjudication.v2"
PUBLICATION_QUARANTINE_SCHEMA = "epr.live-publication-quarantine.v1"
FINAL_GLOB = "*/*/final.json"
HEAD_TO_HEAD_METHODS = ("ordinary-live", "epr-live")
KNOWN_MATRIX_METHODS = (*HEAD_TO_HEAD_METHODS, "context-ablation")
LIVE_RUNNERS = frozenset({"codex", "openrouter", "claude-code"})
SCALING_ADJUDICATION_POLICY = {
    "finding_classifications": [
        "supported_non_target", "unsupported", "indeterminate",
    ],
    "finding_unit": "promoted-final-catch",
    "indeterminate_finding_rule": (
        "exact hash-bound adjudication classified indeterminate"
    ),
    "kind": (
        "deterministic-target-scoring-plus-hash-bound-finding-adjudication"
    ),
    "merge_outcome": "merge",
    "non_merge_outcomes": ["narrow", "open_issue", "request_changes"],
    "run_unit": "eligible-live-run",
    "supported_target_catch_unit": "matched-precommitted-defect-observation",
    "supported_non_target_finding_rule": (
        "exact hash-bound adjudication classified supported_non_target"
    ),
    "target_supported_non_merge_rule": (
        "non-merge run with at least one comparison caught true"
    ),
    "unmatched_non_merge_rule": (
        "non-merge run with zero comparisons caught true"
    ),
    "unsupported_objection_policy": (
        "exact hash-bound adjudication classified unsupported; never inferred "
        "from run disposition or target matching"
    ),
}
SCALING_ADJUDICATION_CELL_FIELDS = (
    "case_id",
    "effort_tier",
    "expected_comparison_sha256",
    "input_contract_status",
    "input_version",
    "minimum_runs_per_arm",
    "planned_role_sample_count",
    "required_methods",
    "scenario",
)
SCALING_FINDING_ADJUDICATION_FIELDS = frozenset({
    "case_id",
    "classification",
    "effort_tier",
    "evidence_refs",
    "final_path",
    "final_sha256",
    "finding_key",
    "finding_sha256",
    "method",
    "run_id",
})
SCALING_FINDING_EVIDENCE_REF_FIELDS = frozenset({
    "archive_path", "sha256",
})
PUBLICATION_QUARANTINE_DETECTOR = {
    "artifact_type": "packet",
    "catch_key": "quote-verbatim",
    "catch_kind": "hard-failure",
    "detail_required_fragments": [
        "grounding locator/source mismatch",
        "sources/raw/",
        "expected one of",
    ],
    "method": "epr-live",
}
PUBLICATION_QUARANTINE_CHECK_HASH_RULE = (
    "sha256(json.dumps(check, ensure_ascii=False, allow_nan=False, "
    "sort_keys=True, separators=(',', ':')).encode('utf-8'))"
)
PUBLICATION_QUARANTINE_ENTRY_FIELDS = frozenset({
    "final_path",
    "final_sha256",
    "result_sha256",
    "quote_verbatim_check_sha256",
    "replacement_run_id",
})
HOUSEKEEPING_NAMES = frozenset({
    ".DS_Store", ".epistemic", ".git", ".pytest_cache", "__pycache__",
})
HOUSEKEEPING_SUFFIXES = frozenset({".pyc", ".pyo"})
REQUIRED_INPUTS = (
    "fixture", "candidate", "diff", "cited", "full_context", "comparison",
)
_RECORDER_MODULE: Any | None = None


class LiveResultsError(RuntimeError):
    """A final or study plan cannot be summarized without weakening provenance."""


class MissingModelProvenanceError(LiveResultsError):
    """A recorded live result cannot identify the model that produced it."""


def _recorder_module() -> Any:
    """Load the recorder once so publication can replay its scoring rules."""
    global _RECORDER_MODULE
    if _RECORDER_MODULE is None:
        path = ROOT / "demo" / "record_live.py"
        spec = importlib.util.spec_from_file_location(
            "epr_live_recorder_for_summary", path
        )
        if spec is None or spec.loader is None:
            raise LiveResultsError(f"cannot load live recorder: {path}")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _RECORDER_MODULE = module
    return _RECORDER_MODULE


def _sha256(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _canonical_json(value: Any) -> bytes:
    try:
        rendered = json.dumps(
            value,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
            sort_keys=True,
        )
    except (TypeError, ValueError) as exc:
        raise LiveResultsError(f"value is not canonical JSON: {exc}") from exc
    return rendered.encode("utf-8")


def _read_json_object(path: Path, label: str) -> tuple[dict[str, Any], bytes]:
    if path.is_symlink():
        raise LiveResultsError(f"refusing symlinked {label}: {path}")
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise LiveResultsError(f"cannot read {label} {path}: {exc}") from exc
    try:
        value = json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise LiveResultsError(f"{label} is not valid UTF-8 JSON: {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise LiveResultsError(f"{label} must be a JSON object: {path}")
    return value, raw


def _read_final(path: Path) -> tuple[dict[str, Any], bytes]:
    return _read_json_object(path, "live final")


def _tree_members(path: Path) -> list[Path]:
    if path.is_symlink():
        raise LiveResultsError(f"refusing symlinked archived evidence: {path}")
    if path.is_file():
        return [path]
    if not path.is_dir():
        raise LiveResultsError(f"archived evidence is missing: {path}")
    members: list[Path] = []
    for item in sorted(
        path.rglob("*"), key=lambda value: value.relative_to(path).as_posix()
    ):
        relative = item.relative_to(path)
        if (
            any(part in HOUSEKEEPING_NAMES for part in relative.parts)
            or item.suffix in HOUSEKEEPING_SUFFIXES
        ):
            continue
        if item.is_symlink():
            raise LiveResultsError(f"refusing symlinked archived evidence: {item}")
        if item.is_file():
            members.append(item)
    return members


def _hash_path(path: Path) -> dict[str, Any]:
    """Replay the v2 recorder's deterministic file/tree binding."""
    members = _tree_members(path)
    if path.is_file():
        content = path.read_bytes()
        return {
            "kind": "file",
            "algorithm": "sha256",
            "sha256": _sha256(content),
            "files": 1,
            "bytes": len(content),
        }
    digest = hashlib.sha256()
    files = 0
    byte_count = 0
    for member in members:
        relative = member.relative_to(path).as_posix()
        content = member.read_bytes()
        digest.update(b"f\0" + relative.encode("utf-8") + b"\0")
        digest.update(str(len(content)).encode("ascii") + b"\0" + content)
        files += 1
        byte_count += len(content)
    return {
        "kind": "directory",
        "algorithm": "sha256-tree-v2",
        "sha256": digest.hexdigest(),
        "files": files,
        "bytes": byte_count,
    }


def _archive_path(attempt_dir: Path, raw: Any, label: str) -> Path:
    if not isinstance(raw, str) or not raw:
        raise LiveResultsError(f"eligible final {label} archive must be a path")
    relative = PurePosixPath(raw)
    if relative.is_absolute() or ".." in relative.parts or "." in relative.parts:
        raise LiveResultsError(f"eligible final {label} archive is unsafe: {raw!r}")
    path = attempt_dir.joinpath(*relative.parts)
    try:
        path.resolve().relative_to(attempt_dir.resolve())
    except ValueError as exc:
        raise LiveResultsError(
            f"eligible final {label} archive escapes its attempt: {raw!r}"
        ) from exc
    return path


def _validate_archive_binding(
    attempt_dir: Path, binding: Any, label: str, *, expected_archive: str | None = None,
) -> Path:
    if not isinstance(binding, dict):
        raise LiveResultsError(f"eligible final {label} binding must be an object")
    archive = binding.get("archive")
    if expected_archive is not None and archive != expected_archive:
        raise LiveResultsError(
            f"eligible final {label} archive must be {expected_archive!r}"
        )
    path = _archive_path(attempt_dir, archive, label)
    actual = _hash_path(path)
    expected = {
        key: binding.get(key)
        for key in ("kind", "algorithm", "sha256", "files", "bytes")
    }
    if actual != expected:
        raise LiveResultsError(
            f"eligible final {label} archive bytes/hash mismatch"
        )
    return path


def _expected_context_contract(method: str) -> dict[str, Any]:
    return {
        "declared_exposure": {
            "fixture": False,
            "candidate": method != "ordinary-live",
            "diff": True,
            "cited": True,
            "full_context": method == "epr-live",
            "comparison": False,
        },
        "enforced_by_recorder": True,
        "note": (
            "The recorder validates the exact traced worker payload against "
            "this method before granting live eligibility."
        ),
    }


def _read_archived_object(path: Path, label: str) -> dict[str, Any]:
    value, _ = _read_json_object(path, label)
    return value


def _validate_run_trace(run: Any, label: str) -> str:
    if not isinstance(run, dict):
        raise LiveResultsError(f"eligible result {label} must be an object")
    runner = run.get("runner")
    if runner not in LIVE_RUNNERS:
        raise LiveResultsError(f"eligible result {label} has no live runner")
    model = run.get("model")
    if not isinstance(model, str) or not model.strip():
        raise MissingModelProvenanceError(
            f"eligible result {label} has no model identity"
        )
    payload = run.get("payload")
    normalized = run.get("normalized_output")
    if not isinstance(payload, dict) or run.get("payload_sha256") != _sha256(
        _canonical_json(payload)
    ):
        raise LiveResultsError(f"eligible result {label} payload binding is invalid")
    if not isinstance(normalized, dict) or run.get("output_sha256") != _sha256(
        _canonical_json(normalized)
    ):
        raise LiveResultsError(f"eligible result {label} output binding is invalid")
    traces = run.get("attempt_traces")
    attempts = run.get("attempts")
    if (
        run.get("attempt_trace_status") != "complete"
        or not isinstance(traces, list)
        or not traces
        or not isinstance(attempts, int)
        or isinstance(attempts, bool)
        or attempts != len(traces)
    ):
        raise LiveResultsError(
            f"eligible result {label} does not preserve every model attempt"
        )
    for index, trace in enumerate(traces):
        if not isinstance(trace, dict):
            raise LiveResultsError(
                f"eligible result {label} trace {index} must be an object"
            )
        assembled = trace.get("assembled_input")
        raw_output = trace.get("raw_output")
        if (
            not isinstance(assembled, str)
            or trace.get("assembled_input_sha256") != _sha256(assembled.encode())
            or not isinstance(raw_output, str)
            or trace.get("raw_output_sha256") != _sha256(raw_output.encode())
        ):
            raise LiveResultsError(
                f"eligible result {label} trace {index} hash mismatch"
            )
        normalized_sha = trace.get("normalized_output_sha256")
        if normalized_sha is not None and normalized_sha != run["output_sha256"]:
            raise LiveResultsError(
                f"eligible result {label} trace {index} normalized hash mismatch"
            )
    return runner


def _normalized_outcome(value: Any) -> str | None:
    if not isinstance(value, str) or not value.strip():
        return None
    return value.strip().lower().replace(" ", "_").replace("-", "_")


def _validate_result(
    value: Mapping[str, Any], *, method: str, artifact_type: str,
) -> tuple[list[str], str | None]:
    if method == "ordinary-live":
        if artifact_type != "ordinary-review":
            raise LiveResultsError(
                "eligible ordinary-live final must classify an ordinary-review"
            )
        if set(value) != {"schema_version", "review_context", "run", "review"}:
            raise LiveResultsError("eligible ordinary result fields are not current")
        if (
            value.get("schema_version") != "epr.ordinary-review.v2"
            or value.get("review_context") != "diff-cited"
            or not isinstance(value.get("review"), dict)
        ):
            raise LiveResultsError("eligible ordinary result contract is invalid")
        runner = _validate_run_trace(value.get("run"), "ordinary run")
        run = value["run"]
        if (
            run.get("stage") != "baseline"
            or run.get("role") != "ordinary-reviewer"
            or run.get("normalized_output") != value["review"]
        ):
            raise LiveResultsError("eligible ordinary result run is inconsistent")
        return [runner], _normalized_outcome(value["review"].get("recommendation"))

    if method not in {"epr-live", "context-ablation"} or artifact_type != "packet":
        raise LiveResultsError("eligible packet method/artifact classification is invalid")
    expected_context = "full-kb" if method == "epr-live" else "diff-cited"
    runs = value.get("runs")
    if (
        value.get("schema_version") != "epr.v2"
        or value.get("review_context") != expected_context
        or not isinstance(runs, list)
        or not runs
        or not isinstance(value.get("checks"), dict)
    ):
        raise LiveResultsError("eligible packet result contract is invalid")
    runners = [
        _validate_run_trace(run, f"packet run {index}")
        for index, run in enumerate(runs)
    ]
    return sorted(set(runners)), _normalized_outcome(
        value.get("suggested_disposition")
    )


def _validate_comparison_contract(
    comparison: Mapping[str, Any], *, case_id: str,
    inputs: Mapping[str, Mapping[str, Any]], observations: Any,
) -> None:
    if (
        comparison.get("schema_version") != "epr.live-comparison.v2"
        or comparison.get("case_id") != case_id
    ):
        raise LiveResultsError("eligible final comparison contract identity is invalid")
    bindings = comparison.get("bindings")
    if not isinstance(bindings, dict):
        raise LiveResultsError("eligible final comparison bindings are missing")
    for label in ("fixture", "candidate", "diff", "cited", "full_context"):
        expected = bindings.get(label)
        if isinstance(expected, dict):
            expected = expected.get("sha256")
        if expected != inputs[label].get("sha256"):
            raise LiveResultsError(
                f"eligible final comparison {label} binding mismatch"
            )
    defects = comparison.get("defects")
    if not isinstance(defects, list) or not all(
        isinstance(defect, dict) and isinstance(defect.get("id"), str)
        for defect in defects
    ):
        raise LiveResultsError("eligible final comparison defects are malformed")
    for defect in defects:
        finding_keys = defect.get("finding_keys")
        grounding = defect.get("accepted_grounding")
        if (
            not isinstance(finding_keys, list)
            or not all(isinstance(key, str) and key for key in finding_keys)
            or not isinstance(grounding, list)
            or not grounding
            or not all(
                isinstance(receipt, dict)
                and set(receipt) == {"channel", "ref"}
                and all(
                    isinstance(receipt.get(field), str) and receipt[field]
                    for field in ("channel", "ref")
                )
                for receipt in grounding
            )
        ):
            raise LiveResultsError(
                f"eligible final comparison defect {defect['id']!r} is malformed"
            )
    if not isinstance(observations, list) or [
        observation.get("defect_id") if isinstance(observation, dict) else None
        for observation in observations
    ] != [defect["id"] for defect in defects]:
        raise LiveResultsError(
            "eligible final observations do not match the comparison contract"
        )


def _replay_result_receipts(
    *,
    result: Mapping[str, Any],
    comparison: Mapping[str, Any],
    attempt_dir: Path,
    inputs: Mapping[str, Mapping[str, Any]],
    method: str,
    effort_tier: str,
    context_contract: Mapping[str, Any],
    expected_classification: Mapping[str, Any] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Strictly replay recorder validation, catches, and comparison scoring."""
    recorder = _recorder_module()
    try:
        analysis = recorder.assess_current_result(
            dict(result), method, attempt_dir, inputs, effort_tier
        )
        if expected_classification is not None:
            replayed_classification = {
                key: analysis.get(key)
                for key in (
                    "artifact_type", "execution_class",
                    "eligible_for_live_claim", "runners", "outcome",
                )
            }
            if replayed_classification != dict(expected_classification):
                raise LiveResultsError(
                    "eligible final classification differs from strict "
                    "recorder replay"
                )
        grounded = recorder._apply_context_contract(
            recorder._ground_catches(
                analysis.get("catches", []), attempt_dir, inputs
            ),
            context_contract,
        )
        if any(
            catch.get("caught_via") == "unbound"
            or catch.get("exposure_consistent") is False
            for catch in grounded
        ):
            raise LiveResultsError(
                "eligible final comparison replay produced an unbound or "
                "unexposed catch"
            )
        analysis = {**analysis, "catches": grounded}
        return recorder._comparison_observations(comparison, analysis), grounded
    except LiveResultsError:
        raise
    except Exception as exc:
        raise LiveResultsError(
            f"eligible final strict recorder replay failed: {exc}"
        ) from exc


def _replay_comparison_observations(
    *,
    result: Mapping[str, Any],
    comparison: Mapping[str, Any],
    attempt_dir: Path,
    inputs: Mapping[str, Mapping[str, Any]],
    method: str,
    effort_tier: str,
    context_contract: Mapping[str, Any],
    expected_classification: Mapping[str, Any] | None = None,
) -> list[dict[str, Any]]:
    observations, _ = _replay_result_receipts(
        result=result,
        comparison=comparison,
        attempt_dir=attempt_dir,
        inputs=inputs,
        method=method,
        effort_tier=effort_tier,
        context_contract=context_contract,
        expected_classification=expected_classification,
    )
    return observations


def _validate_eligible_final(final: Mapping[str, Any], attempt_dir: Path) -> None:
    """Reject live-claim signals that cannot replay the recorder's receipts."""
    if not (
        final.get("status") == "recorded"
        or final.get("eligible_for_live_claim") is True
    ):
        return
    if not (
        final.get("status") == "recorded"
        and final.get("eligible_for_live_claim") is True
        and final.get("phase") == "complete"
        and isinstance(final.get("exit_code"), int)
        and not isinstance(final.get("exit_code"), bool)
        and final.get("exit_code") == 0
        and final.get("launch_error") is None
        and final.get("result_error") is None
        and final.get("error") is None
    ):
        raise LiveResultsError(
            "eligible final must be recorded/complete with exit 0 and null errors"
        )
    case_id = final.get("case_id")
    run_id = final.get("run_id")
    method = final.get("method")
    effort_tier = final.get("effort_tier")
    if not all(isinstance(value, str) and value for value in (
        case_id, run_id, method, effort_tier, final.get("finished_at"),
    )):
        raise LiveResultsError("eligible final identity/timing fields are incomplete")
    observations = _comparisons(final, eligible=True)
    for observation in observations:
        defect_id = observation.get("defect_id")
        if not isinstance(defect_id, str) or not defect_id:
            raise LiveResultsError("eligible comparison has no defect_id")
        if not isinstance(observation.get("caught"), bool):
            raise LiveResultsError(
                f"eligible comparison {defect_id!r} has non-boolean caught"
            )
        caught_via = observation.get("caught_via")
        if caught_via is not None and not isinstance(caught_via, str):
            raise LiveResultsError(
                f"eligible comparison {defect_id!r} has malformed caught_via"
            )
        if (
            observation["caught"] is False and caught_via is not None
        ) or (
            observation["caught"] is True
            and caught_via not in {"deterministic", "diff_or_cited", "full_context"}
        ):
            raise LiveResultsError(
                f"eligible comparison {defect_id!r} has inconsistent caught_via"
            )
    expected_context = _expected_context_contract(method)
    if final.get("context_contract") != expected_context:
        raise LiveResultsError("eligible final context contract is inconsistent")
    if (
        final.get("execution_origin") != "command"
        or final.get("execution_class") != "live"
    ):
        raise LiveResultsError("eligible final lacks command/live execution evidence")

    started_path = attempt_dir / "started.json"
    started = _read_archived_object(started_path, "eligible attempt start receipt")
    command = started.get("command")
    if not (
        started.get("schema_version") == "epr.live-attempt-start.v2"
        and started.get("case_id") == case_id
        and started.get("run_id") == run_id
        and started.get("method") == method
        and started.get("effort_tier") == effort_tier
        and started.get("context_contract") == expected_context
        and isinstance(started.get("recorded_at"), str)
        and started["recorded_at"]
        and isinstance(started.get("cwd"), str)
        and started["cwd"]
        and isinstance(command, list)
        and command
        and all(isinstance(part, str) and part for part in command)
    ):
        raise LiveResultsError("eligible final start receipt is inconsistent")

    inputs = final.get("inputs")
    if not isinstance(inputs, dict) or set(inputs) != set(REQUIRED_INPUTS):
        raise LiveResultsError("eligible final must bind every required input")
    if started.get("inputs") != inputs:
        raise LiveResultsError("eligible final inputs differ from its start receipt")
    input_paths: dict[str, Path] = {}
    for label in REQUIRED_INPUTS:
        binding = inputs[label]
        if (
            not isinstance(binding, dict)
            or binding.get("label") != label
            or not isinstance(binding.get("source"), str)
            or not binding["source"]
        ):
            raise LiveResultsError(f"eligible final {label} input binding is invalid")
        archive = binding.get("archive")
        if (
            not isinstance(archive, str)
            or PurePosixPath(archive).parts[:2] != ("inputs", label)
        ):
            raise LiveResultsError(f"eligible final {label} archive is misplaced")
        input_paths[label] = _validate_archive_binding(
            attempt_dir, binding, f"input {label}"
        )

    outputs = final.get("outputs")
    if not isinstance(outputs, dict) or not {"stdout", "stderr"} <= set(outputs):
        raise LiveResultsError("eligible final stdout/stderr bindings are missing")
    if not set(outputs) <= {"stdout", "stderr", "model_attempts"}:
        raise LiveResultsError("eligible final outputs contain an unknown binding")
    _validate_archive_binding(
        attempt_dir, outputs["stdout"], "stdout", expected_archive="stdout.txt"
    )
    _validate_archive_binding(
        attempt_dir, outputs["stderr"], "stderr", expected_archive="stderr.txt"
    )
    if "model_attempts" in outputs:
        _validate_archive_binding(
            attempt_dir,
            outputs["model_attempts"],
            "model attempts",
            expected_archive="model-attempts.jsonl",
        )

    artifacts = final.get("artifacts")
    if not isinstance(artifacts, dict) or not isinstance(artifacts.get("result"), dict):
        raise LiveResultsError("eligible final result artifact binding is missing")
    result_path = _validate_archive_binding(
        attempt_dir,
        artifacts["result"],
        "result artifact",
        expected_archive="artifacts/result.json",
    )
    if (
        not isinstance(artifacts["result"].get("source"), str)
        or not artifacts["result"]["source"]
    ):
        raise LiveResultsError("eligible final result artifact source is missing")
    result = _read_archived_object(result_path, "eligible result artifact")
    artifact_type = final.get("artifact_type")
    runners, outcome = _validate_result(
        result, method=method, artifact_type=artifact_type
    )
    if final.get("runners") != runners or final.get("outcome") != outcome:
        raise LiveResultsError("eligible final classification differs from its result")
    comparison = _read_archived_object(
        input_paths["comparison"], "eligible comparison contract"
    )
    _validate_comparison_contract(
        comparison,
        case_id=case_id,
        inputs=inputs,
        observations=observations,
    )
    replayed, replayed_catches = _replay_result_receipts(
        result=result,
        comparison=comparison,
        attempt_dir=attempt_dir,
        inputs=inputs,
        method=method,
        effort_tier=effort_tier,
        context_contract=expected_context,
        expected_classification={
            "artifact_type": artifact_type,
            "execution_class": final.get("execution_class"),
            "eligible_for_live_claim": final.get("eligible_for_live_claim"),
            "runners": final.get("runners"),
            "outcome": final.get("outcome"),
        },
    )
    if observations != replayed:
        raise LiveResultsError(
            "eligible final comparisons differ from independent recorder replay"
        )
    if final.get("catches") != replayed_catches:
        raise LiveResultsError(
            "eligible final catches differ from independent recorder replay"
        )


def _publication_incident_matches(
    final: Mapping[str, Any],
    attempt_dir: Path,
    detector: Mapping[str, Any],
) -> list[dict[str, Any]]:
    if not (
        final.get("status") == "recorded"
        and final.get("eligible_for_live_claim") is True
        and final.get("method") == detector["method"]
        and final.get("artifact_type") == detector["artifact_type"]
    ):
        return []
    artifacts = final.get("artifacts")
    result_binding = artifacts.get("result") if isinstance(artifacts, dict) else None
    result_path = _validate_archive_binding(
        attempt_dir,
        result_binding,
        "publication contamination detector result artifact",
        expected_archive="artifacts/result.json",
    )
    result, _ = _read_json_object(
        result_path, "publication contamination detector result artifact"
    )
    checks = result.get("checks")
    hard = checks.get("hard") if isinstance(checks, dict) else None
    if not isinstance(hard, list):
        return []
    matches: list[dict[str, Any]] = []
    for check in hard:
        detail = check.get("detail") if isinstance(check, dict) else None
        if (
            isinstance(check, dict)
            and check.get("check") == detector["catch_key"]
            and detector["catch_kind"] == "hard-failure"
            and check.get("status") == "fail"
            and check.get("family") == "evidence_fidelity"
            and isinstance(detail, str)
            and all(
                fragment in detail
                for fragment in detector["detail_required_fragments"]
            )
        ):
            matches.append(copy.deepcopy(check))
    return matches


def _validate_publication_exclusion(
    *,
    final: Mapping[str, Any],
    attempt_dir: Path,
    final_path: str,
    final_sha256: str,
    entry: Mapping[str, Any],
    quarantine: Mapping[str, Any],
) -> dict[str, Any]:
    """Validate one exact incident entry without mutating its final."""
    if final_sha256 != entry["final_sha256"]:
        raise LiveResultsError(
            f"publication quarantine final hash mismatch: {final_path}"
        )
    detector = quarantine["detector"]
    if not (
        final.get("status") == "recorded"
        and final.get("eligible_for_live_claim") is True
        and final.get("method") == detector["method"]
        and final.get("artifact_type") == detector["artifact_type"]
        and final.get("outcome") == "request_changes"
    ):
        raise LiveResultsError(
            f"publication quarantine final does not match the incident detector: "
            f"{final_path}"
        )
    artifacts = final.get("artifacts")
    result_binding = artifacts.get("result") if isinstance(artifacts, dict) else None
    if not isinstance(result_binding, dict):
        raise LiveResultsError(
            f"publication quarantine result binding is missing: {final_path}"
        )
    if result_binding.get("sha256") != entry["result_sha256"]:
        raise LiveResultsError(
            f"publication quarantine result binding hash mismatch: {final_path}"
        )
    result_path = _validate_archive_binding(
        attempt_dir,
        result_binding,
        "publication quarantine result artifact",
        expected_archive="artifacts/result.json",
    )
    result, result_raw = _read_json_object(
        result_path, "publication quarantine result artifact"
    )
    if _sha256(result_raw) != entry["result_sha256"]:
        raise LiveResultsError(
            f"publication quarantine result bytes hash mismatch: {final_path}"
        )
    matches = _publication_incident_matches(final, attempt_dir, detector)
    if len(matches) != 1:
        raise LiveResultsError(
            f"publication quarantine requires exactly one quote-verbatim hard "
            f"check: {final_path}"
        )
    check = matches[0]
    check_sha256 = _sha256(_canonical_json(check))
    if check_sha256 != entry["quote_verbatim_check_sha256"]:
        raise LiveResultsError(
            f"publication quarantine canonical quote-check hash mismatch: "
            f"{final_path}"
        )
    return {
        "artifact_path": quarantine["path"],
        "artifact_schema_version": quarantine["schema_version"],
        "artifact_sha256": quarantine["sha256"],
        "evidence_head": quarantine["evidence_head"],
        "reason_code": quarantine["reason_code"],
        "reason": quarantine["reason"],
        "final_path": final_path,
        "final_sha256": final_sha256,
        "result_sha256": entry["result_sha256"],
        "quote_verbatim_check_sha256": check_sha256,
        "replacement_run_id": entry["replacement_run_id"],
    }


def _identity(
    live_root: Path, path: Path, final: Mapping[str, Any]
) -> tuple[str, str, str]:
    relative = path.relative_to(live_root)
    if len(relative.parts) != 3 or relative.name != "final.json":
        raise LiveResultsError(f"unexpected live final path: {relative.as_posix()}")
    path_case, path_run, _ = relative.parts
    if final.get("schema_version") != FINAL_SCHEMA:
        raise LiveResultsError(
            f"{relative.as_posix()} must declare schema_version {FINAL_SCHEMA!r}"
        )
    if final.get("case_id") != path_case:
        raise LiveResultsError(
            f"{relative.as_posix()} case_id does not match its directory"
        )
    if final.get("run_id") != path_run:
        raise LiveResultsError(
            f"{relative.as_posix()} run_id does not match its directory"
        )
    return path_case, path_run, relative.as_posix()


def _comparisons(final: Mapping[str, Any], *, eligible: bool) -> list[dict[str, Any]]:
    raw = final.get("comparisons", [])
    if not isinstance(raw, list):
        if eligible:
            raise LiveResultsError("eligible recorded final has malformed comparisons")
        return []
    if not all(isinstance(item, dict) for item in raw):
        if eligible:
            raise LiveResultsError("eligible recorded final has a non-object comparison")
        return []
    return copy.deepcopy(raw)


def _input_binding_fingerprint(
    final: Mapping[str, Any], *, eligible: bool
) -> str | None:
    inputs = final.get("inputs")
    if not isinstance(inputs, dict):
        if eligible:
            raise LiveResultsError("eligible recorded final has malformed inputs")
        return None
    return _sha256(_canonical_json(inputs))


def _attempt(
    final: Mapping[str, Any], *, case_id: str, run_id: str,
    final_path: str, final_sha256: str,
    eligibility_quarantine_reason: str | None = None,
    publication_exclusion: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    claimed_eligible = (
        final.get("status") == "recorded"
        and final.get("eligible_for_live_claim") is True
    )
    eligible = (
        claimed_eligible
        and eligibility_quarantine_reason is None
        and publication_exclusion is None
    )
    return {
        "case_id": case_id,
        "run_id": run_id,
        "method": final.get("method"),
        "effort_tier": final.get("effort_tier"),
        "status": final.get("status"),
        "phase": final.get("phase"),
        "eligible_for_live_claim": final.get("eligible_for_live_claim") is True,
        "eligible_recorded_observation": eligible,
        "eligibility_quarantine_reason": eligibility_quarantine_reason,
        "publication_exclusion": (
            copy.deepcopy(publication_exclusion)
            if publication_exclusion is not None else None
        ),
        "execution_class": final.get("execution_class"),
        "execution_origin": final.get("execution_origin"),
        "artifact_type": final.get("artifact_type"),
        "outcome": final.get("outcome"),
        "exit_code": final.get("exit_code"),
        "launch_error": final.get("launch_error"),
        "result_error": final.get("result_error"),
        "error": final.get("error"),
        "comparisons": _comparisons(final, eligible=eligible),
        "input_binding_fingerprint": _input_binding_fingerprint(
            final, eligible=eligible
        ),
        "final_path": final_path,
        "final_sha256": final_sha256,
        # Preserve every parsed final losslessly.  The convenience fields above
        # are an index, not a replacement for the authoritative record.
        "final": copy.deepcopy(final),
    }


def _eligible_rows(
    final: Mapping[str, Any], *, attempt: Mapping[str, Any]
) -> list[dict[str, Any]]:
    if not attempt["eligible_recorded_observation"]:
        return []

    comparisons = _comparisons(final, eligible=True)
    observations: list[dict[str, Any] | None] = comparisons or [None]
    rows: list[dict[str, Any]] = []
    for index, comparison in enumerate(observations):
        if comparison is None:
            defect_id = None
            caught = None
            caught_via = None
        else:
            defect_id = comparison.get("defect_id")
            caught = comparison.get("caught")
            caught_via = comparison.get("caught_via")
            if not isinstance(defect_id, str) or not defect_id:
                raise LiveResultsError("eligible comparison has no defect_id")
            if not isinstance(caught, bool):
                raise LiveResultsError(
                    f"eligible comparison {defect_id!r} has non-boolean caught"
                )
            if caught_via is not None and not isinstance(caught_via, str):
                raise LiveResultsError(
                    f"eligible comparison {defect_id!r} has malformed caught_via"
                )

        rows.append({
            "case_id": attempt["case_id"],
            "run_id": attempt["run_id"],
            "method": attempt["method"],
            "effort_tier": attempt["effort_tier"],
            "outcome": attempt["outcome"],
            "artifact_type": attempt["artifact_type"],
            "execution_class": attempt["execution_class"],
            "eligible_for_live_claim": True,
            "input_binding_fingerprint": attempt["input_binding_fingerprint"],
            # These three values are copied only from final.comparisons above.
            "defect_id": defect_id,
            "caught": caught,
            "caught_via": caught_via,
            "comparison_index": index if comparison is not None else None,
            "comparison": copy.deepcopy(comparison),
            "final_path": attempt["final_path"],
            "final_sha256": attempt["final_sha256"],
        })
    return rows


def _require_plan_string(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value:
        raise LiveResultsError(f"study plan {label} must be a non-empty string")
    return value


def _require_plan_count(value: Any, label: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value < 1:
        raise LiveResultsError(f"study plan {label} must be a positive integer")
    return value


def _is_sha256(value: Any) -> bool:
    return (
        isinstance(value, str)
        and len(value) == 64
        and all(character in "0123456789abcdef" for character in value)
    )


def _validate_input_contract(item: Mapping[str, Any], label: str) -> None:
    _require_plan_string(item.get("input_version"), f"{label}.input_version")
    status = item.get("input_contract_status")
    expected = item.get("expected_comparison_sha256")
    if status == "bound":
        if not _is_sha256(expected):
            raise LiveResultsError(
                f"study plan {label}.expected_comparison_sha256 must be a "
                "lowercase SHA-256 when input_contract_status is bound"
            )
    elif status == "deferred":
        if expected is not None:
            raise LiveResultsError(
                f"study plan {label}.expected_comparison_sha256 must be null "
                "when input_contract_status is deferred"
            )
    else:
        raise LiveResultsError(
            f"study plan {label}.input_contract_status must be bound or deferred"
        )


def _artifact_path(
    value: Any, label: str, plan_path: Path, path_scope: Any,
) -> Path:
    if not isinstance(value, str) or not value:
        raise LiveResultsError(f"study plan {label} must be a non-empty path")
    relative = PurePosixPath(value)
    if (
        relative.is_absolute()
        or str(relative) != value
        or not relative.parts
        or any(part in {"", ".", ".."} for part in relative.parts)
    ):
        raise LiveResultsError(
            f"study plan {label} must be a normalized relative path"
        )
    if path_scope == "repository":
        base = ROOT
    elif path_scope == "study-plan":
        base = plan_path.parent
    else:
        raise LiveResultsError(
            f"study plan {label.rsplit('.', 1)[0]}.path_scope must be "
            "repository or study-plan"
        )
    path = base.joinpath(*relative.parts)
    cursor = base
    for part in relative.parts:
        cursor = cursor / part
        if cursor.is_symlink():
            raise LiveResultsError(
                f"refusing symlinked study plan {label}: {value}"
            )
    return path


def _scaling_cell_contract(item: Mapping[str, Any]) -> dict[str, Any]:
    return {
        field: copy.deepcopy(item.get(field))
        for field in SCALING_ADJUDICATION_CELL_FIELDS
    }


def _load_scaling_adjudication(
    plan: Mapping[str, Any], plan_path: Path,
) -> dict[str, Any] | None:
    scaling = plan.get("scaling_plan")
    if not isinstance(scaling, list):
        raise LiveResultsError("study plan scaling_plan must be a list")
    binding = plan.get("scaling_adjudication")
    if not scaling and binding is None:
        return None
    if not isinstance(binding, dict) or set(binding) != {
        "algorithm", "path", "path_scope", "schema_version", "sha256",
    }:
        raise LiveResultsError(
            "study plan scaling_adjudication must be an exact provenance binding"
        )
    if binding.get("algorithm") != "sha256" or not _is_sha256(
        binding.get("sha256")
    ):
        raise LiveResultsError(
            "study plan scaling_adjudication must declare a lowercase SHA-256"
        )
    if binding.get("schema_version") != SCALING_ADJUDICATION_SCHEMA:
        raise LiveResultsError(
            "study plan scaling_adjudication must declare schema_version "
            f"{SCALING_ADJUDICATION_SCHEMA!r}"
        )
    artifact_path = _artifact_path(
        binding.get("path"), "scaling_adjudication.path", plan_path,
        binding.get("path_scope"),
    )
    artifact, raw = _read_json_object(
        artifact_path, "live scaling adjudication"
    )
    actual_sha256 = _sha256(raw)
    if actual_sha256 != binding["sha256"]:
        raise LiveResultsError(
            "live scaling adjudication bytes do not match the study plan SHA-256"
        )
    if set(artifact) != {
        "cells", "finding_adjudications", "schema_version", "scoring_policy",
    }:
        raise LiveResultsError(
            "live scaling adjudication fields are not current"
        )
    if artifact.get("schema_version") != binding["schema_version"]:
        raise LiveResultsError(
            "live scaling adjudication schema differs from its study plan binding"
        )
    if artifact.get("scoring_policy") != SCALING_ADJUDICATION_POLICY:
        raise LiveResultsError(
            "live scaling adjudication scoring policy is not the deterministic "
            "precommitted policy"
        )
    expected_cells = [_scaling_cell_contract(item) for item in scaling]
    if artifact.get("cells") != expected_cells:
        raise LiveResultsError(
            "live scaling adjudication cells differ from the study plan"
        )
    cell_methods = {
        (str(item["case_id"]), str(item["effort_tier"]), str(method))
        for item in scaling
        for method in item["required_methods"]
    }
    raw_findings = artifact.get("finding_adjudications")
    if not isinstance(raw_findings, list):
        raise LiveResultsError(
            "live scaling finding_adjudications must be a list"
        )
    finding_adjudications: list[dict[str, Any]] = []
    seen_findings: set[tuple[str, str, str]] = set()
    classifications = set(
        SCALING_ADJUDICATION_POLICY["finding_classifications"]
    )
    for index, record in enumerate(raw_findings):
        if not isinstance(record, dict) or set(record) != \
                SCALING_FINDING_ADJUDICATION_FIELDS:
            raise LiveResultsError(
                f"live scaling finding adjudication {index} fields are not current"
            )
        case_id = record.get("case_id")
        effort_tier = record.get("effort_tier")
        method = record.get("method")
        run_id = record.get("run_id")
        finding_key = record.get("finding_key")
        if not all(
            isinstance(value, str) and value
            for value in (case_id, effort_tier, method, run_id, finding_key)
        ):
            raise LiveResultsError(
                f"live scaling finding adjudication {index} identity is invalid"
            )
        if (case_id, effort_tier, method) not in cell_methods:
            raise LiveResultsError(
                f"live scaling finding adjudication {index} is outside the plan"
            )
        if record.get("classification") not in classifications:
            raise LiveResultsError(
                f"live scaling finding adjudication {index} classification is invalid"
            )
        final_path = record.get("final_path")
        relative_final = (
            PurePosixPath(final_path) if isinstance(final_path, str) else None
        )
        if (
            relative_final is None
            or relative_final.is_absolute()
            or str(relative_final) != final_path
            or len(relative_final.parts) != 3
            or relative_final.parts != (case_id, run_id, "final.json")
        ):
            raise LiveResultsError(
                f"live scaling finding adjudication {index} final_path is invalid"
            )
        if not _is_sha256(record.get("final_sha256")) or not _is_sha256(
            record.get("finding_sha256")
        ):
            raise LiveResultsError(
                f"live scaling finding adjudication {index} hashes are invalid"
            )
        evidence_refs = record.get("evidence_refs")
        if not isinstance(evidence_refs, list) or not evidence_refs:
            raise LiveResultsError(
                f"live scaling finding adjudication {index} evidence_refs are empty"
            )
        seen_evidence: set[str] = set()
        for evidence_index, evidence_ref in enumerate(evidence_refs):
            if not isinstance(evidence_ref, dict) or set(evidence_ref) != \
                    SCALING_FINDING_EVIDENCE_REF_FIELDS:
                raise LiveResultsError(
                    "live scaling finding adjudication evidence fields are not "
                    f"current: {index}/{evidence_index}"
                )
            archive_path = evidence_ref.get("archive_path")
            relative_archive = (
                PurePosixPath(archive_path)
                if isinstance(archive_path, str) else None
            )
            if (
                relative_archive is None
                or relative_archive.is_absolute()
                or str(relative_archive) != archive_path
                or len(relative_archive.parts) < 3
                or relative_archive.parts[0] != "inputs"
                or any(part in {"", ".", ".."} for part in relative_archive.parts)
                or archive_path in seen_evidence
                or not _is_sha256(evidence_ref.get("sha256"))
            ):
                raise LiveResultsError(
                    "live scaling finding adjudication evidence ref is invalid: "
                    f"{index}/{evidence_index}"
                )
            seen_evidence.add(archive_path)
        identity = (final_path, finding_key, record["finding_sha256"])
        if identity in seen_findings:
            raise LiveResultsError(
                "live scaling finding adjudications contain a duplicate finding"
            )
        seen_findings.add(identity)
        finding_adjudications.append(copy.deepcopy(record))
    return {
        "path": binding["path"],
        "path_scope": binding["path_scope"],
        "schema_version": binding["schema_version"],
        "sha256": actual_sha256,
        "scoring_policy": copy.deepcopy(artifact["scoring_policy"]),
        "finding_adjudications": finding_adjudications,
    }


def _load_publication_quarantine(
    plan: Mapping[str, Any], plan_path: Path,
) -> dict[str, Any]:
    """Load the exact, hash-bound post-hoc protocol quarantine."""
    binding = plan.get("publication_quarantine")
    if not isinstance(binding, dict) or set(binding) != {
        "algorithm", "path", "path_scope", "schema_version", "sha256",
    }:
        raise LiveResultsError(
            "study plan publication_quarantine must be an exact provenance binding"
        )
    if binding.get("algorithm") != "sha256" or not _is_sha256(
        binding.get("sha256")
    ):
        raise LiveResultsError(
            "study plan publication_quarantine must declare a lowercase SHA-256"
        )
    if binding.get("schema_version") != PUBLICATION_QUARANTINE_SCHEMA:
        raise LiveResultsError(
            "study plan publication_quarantine must declare schema_version "
            f"{PUBLICATION_QUARANTINE_SCHEMA!r}"
        )
    artifact_path = _artifact_path(
        binding.get("path"), "publication_quarantine.path", plan_path,
        binding.get("path_scope"),
    )
    artifact, raw = _read_json_object(
        artifact_path, "live publication quarantine"
    )
    actual_sha256 = _sha256(raw)
    if actual_sha256 != binding["sha256"]:
        raise LiveResultsError(
            "live publication quarantine bytes do not match the study plan SHA-256"
        )
    if set(artifact) != {
        "canonical_check_hash",
        "detector",
        "entries",
        "evidence_head",
        "reason",
        "reason_code",
        "recovery_rule",
        "schema_version",
        "status",
    }:
        raise LiveResultsError("live publication quarantine fields are not current")
    if artifact.get("schema_version") != binding["schema_version"]:
        raise LiveResultsError(
            "live publication quarantine schema differs from its study plan binding"
        )
    if artifact.get("status") != "precommitted-before-retries":
        raise LiveResultsError(
            "live publication quarantine is not precommitted-before-retries"
        )
    evidence_head = artifact.get("evidence_head")
    if not (
        isinstance(evidence_head, str)
        and len(evidence_head) == 40
        and all(character in "0123456789abcdef" for character in evidence_head)
    ):
        raise LiveResultsError(
            "live publication quarantine evidence_head must be a lowercase git SHA"
        )
    if artifact.get("reason_code") != "epr-runner-raw-dir-omission":
        raise LiveResultsError(
            "live publication quarantine reason_code is not the audited incident"
        )
    if not all(
        isinstance(artifact.get(field), str) and artifact[field]
        for field in ("reason", "recovery_rule")
    ):
        raise LiveResultsError(
            "live publication quarantine reason/recovery rule must be non-empty"
        )
    if artifact.get("detector") != PUBLICATION_QUARANTINE_DETECTOR:
        raise LiveResultsError(
            "live publication quarantine detector is not the audited signature"
        )
    if (
        artifact.get("canonical_check_hash")
        != PUBLICATION_QUARANTINE_CHECK_HASH_RULE
    ):
        raise LiveResultsError(
            "live publication quarantine canonical check hash rule is not current"
        )

    entries = artifact.get("entries")
    if not isinstance(entries, list) or not entries:
        raise LiveResultsError(
            "live publication quarantine entries must be a non-empty list"
        )
    paths: list[str] = []
    replacement_slots: set[tuple[str, str]] = set()
    normalized_entries: list[dict[str, Any]] = []
    for index, entry in enumerate(entries):
        if not isinstance(entry, dict) or set(entry) != \
                PUBLICATION_QUARANTINE_ENTRY_FIELDS:
            raise LiveResultsError(
                f"live publication quarantine entry {index} fields are not current"
            )
        final_path = entry.get("final_path")
        relative = PurePosixPath(final_path) if isinstance(final_path, str) else None
        if (
            relative is None
            or relative.is_absolute()
            or str(relative) != final_path
            or len(relative.parts) != 3
            or relative.name != "final.json"
            or any(part in {"", ".", ".."} for part in relative.parts)
        ):
            raise LiveResultsError(
                f"live publication quarantine entry {index} final_path is unsafe"
            )
        for field in (
            "final_sha256", "result_sha256", "quote_verbatim_check_sha256",
        ):
            if not _is_sha256(entry.get(field)):
                raise LiveResultsError(
                    f"live publication quarantine entry {index} {field} must be "
                    "a lowercase SHA-256"
                )
        replacement = entry.get("replacement_run_id")
        if (
            not isinstance(replacement, str)
            or not replacement
            or "/" in replacement
            or replacement == relative.parts[1]
        ):
            raise LiveResultsError(
                f"live publication quarantine entry {index} replacement_run_id "
                "is invalid"
            )
        replacement_slot = (relative.parts[0], replacement)
        if replacement_slot in replacement_slots:
            raise LiveResultsError(
                "live publication quarantine has a duplicate replacement slot"
            )
        replacement_slots.add(replacement_slot)
        paths.append(final_path)
        normalized_entries.append(copy.deepcopy(entry))
    if paths != sorted(paths) or len(set(paths)) != len(paths):
        raise LiveResultsError(
            "live publication quarantine entries must have unique sorted final paths"
        )
    return {
        "path": binding["path"],
        "path_scope": binding["path_scope"],
        "schema_version": binding["schema_version"],
        "sha256": actual_sha256,
        "status": artifact["status"],
        "evidence_head": evidence_head,
        "reason_code": artifact["reason_code"],
        "reason": artifact["reason"],
        "recovery_rule": artifact["recovery_rule"],
        "detector": copy.deepcopy(artifact["detector"]),
        "entries": normalized_entries,
    }


def _load_study_plan(
    path: str | Path,
) -> tuple[dict[str, Any], str, dict[str, Any] | None, dict[str, Any]]:
    plan_path = Path(path)
    plan, raw = _read_json_object(plan_path, "live study plan")
    if plan.get("schema_version") != STUDY_PLAN_SCHEMA:
        raise LiveResultsError(
            "live study plan must declare schema_version "
            f"{STUDY_PLAN_SCHEMA!r}"
        )
    if plan.get("head_to_head_methods") != list(HEAD_TO_HEAD_METHODS):
        raise LiveResultsError(
            "live study plan head_to_head_methods must be "
            f"{list(HEAD_TO_HEAD_METHODS)!r}"
        )

    requirements = plan.get("matrix_requirements")
    if not isinstance(requirements, list):
        raise LiveResultsError("study plan matrix_requirements must be a list")
    seen_requirements: set[tuple[str, str]] = set()
    for index, item in enumerate(requirements):
        if not isinstance(item, dict):
            raise LiveResultsError(
                f"study plan matrix_requirements[{index}] must be an object"
            )
        case_id = _require_plan_string(item.get("case_id"), f"matrix[{index}].case_id")
        tier = _require_plan_string(
            item.get("effort_tier"), f"matrix[{index}].effort_tier"
        )
        _require_plan_string(item.get("study"), f"matrix[{index}].study")
        _require_plan_count(
            item.get("minimum_runs_per_arm"),
            f"matrix[{index}].minimum_runs_per_arm",
        )
        _validate_input_contract(item, f"matrix[{index}]")
        methods = item.get("required_methods")
        if (
            not isinstance(methods, list)
            or not methods
            or not all(method in KNOWN_MATRIX_METHODS for method in methods)
            or len(set(methods)) != len(methods)
        ):
            raise LiveResultsError(
                f"study plan matrix[{index}].required_methods must be a unique "
                f"non-empty subset of {list(KNOWN_MATRIX_METHODS)!r}"
            )
        key = (case_id, tier)
        if key in seen_requirements:
            raise LiveResultsError(
                f"duplicate study plan matrix requirement for {case_id}/{tier}"
            )
        seen_requirements.add(key)

    scaling = plan.get("scaling_plan")
    if not isinstance(scaling, list):
        raise LiveResultsError("study plan scaling_plan must be a list")
    seen_scaling: set[tuple[str, str]] = set()
    for index, item in enumerate(scaling):
        if not isinstance(item, dict):
            raise LiveResultsError(
                f"study plan scaling_plan[{index}] must be an object"
            )
        case_id = _require_plan_string(item.get("case_id"), f"scaling[{index}].case_id")
        tier = _require_plan_string(
            item.get("effort_tier"), f"scaling[{index}].effort_tier"
        )
        _require_plan_string(item.get("scenario"), f"scaling[{index}].scenario")
        _require_plan_count(
            item.get("planned_role_sample_count"),
            f"scaling[{index}].planned_role_sample_count",
        )
        _validate_input_contract(item, f"scaling[{index}]")
        _require_plan_count(
            item.get("minimum_runs_per_arm"),
            f"scaling[{index}].minimum_runs_per_arm",
        )
        methods = item.get("required_methods")
        if methods != list(HEAD_TO_HEAD_METHODS):
            raise LiveResultsError(
                f"study plan scaling[{index}].required_methods must be "
                f"{list(HEAD_TO_HEAD_METHODS)!r}"
            )
        key = (case_id, tier)
        if key in seen_scaling:
            raise LiveResultsError(
                f"duplicate study plan scaling entry for {case_id}/{tier}"
            )
        seen_scaling.add(key)
    adjudication = _load_scaling_adjudication(plan, plan_path)
    quarantine = _load_publication_quarantine(plan, plan_path)
    return plan, _sha256(raw), adjudication, quarantine


def _matrix_attempts(
    attempts: Sequence[Mapping[str, Any]], *, case_id: str, effort_tier: str,
    required_methods: Sequence[str],
) -> dict[str, list[Mapping[str, Any]]]:
    expected_artifacts = {
        "ordinary-live": "ordinary-review",
        "epr-live": "packet",
        "context-ablation": "packet",
    }
    return {
        method: [
            attempt for attempt in attempts
            if (
                attempt["case_id"] == case_id
                and attempt["effort_tier"] == effort_tier
                and attempt["method"] == method
                and attempt["eligible_recorded_observation"] is True
                and attempt["execution_class"] == "live"
                and attempt["execution_origin"] == "command"
                and attempt["artifact_type"] == expected_artifacts[method]
            )
        ]
        for method in required_methods
    }


def _matrix_candidates(
    attempts: Sequence[Mapping[str, Any]], *, case_id: str, effort_tier: str,
    required_methods: Sequence[str],
) -> dict[str, list[Mapping[str, Any]]]:
    return {
        method: [
            attempt for attempt in attempts
            if (
                attempt["case_id"] == case_id
                and attempt["effort_tier"] == effort_tier
                and attempt["method"] == method
                and attempt["eligible_recorded_observation"] is True
            )
        ]
        for method in required_methods
    }


def _comparison_binding(attempt: Mapping[str, Any]) -> tuple[Any, Any]:
    inputs = attempt["final"].get("inputs")
    if not isinstance(inputs, dict):
        return None, None
    comparison = inputs.get("comparison")
    if not isinstance(comparison, dict):
        return None, None
    return comparison.get("sha256"), comparison.get("source")


def _fingerprints(
    arm_attempts: Mapping[str, Sequence[Mapping[str, Any]]],
    required_methods: Sequence[str],
) -> dict[str, list[str]]:
    return {
        method: sorted({
            str(attempt["input_binding_fingerprint"])
            for attempt in arm_attempts[method]
            if attempt["input_binding_fingerprint"] is not None
        })
        for method in required_methods
    }


def _matrix_gate(
    attempts: Sequence[Mapping[str, Any]], *, case_id: str,
    effort_tier: str, minimum_runs_per_arm: int,
    required_methods: Sequence[str],
    input_version: str,
    input_contract_status: str,
    expected_comparison_sha256: str | None,
) -> dict[str, Any]:
    arm_attempts = _matrix_attempts(
        attempts,
        case_id=case_id,
        effort_tier=effort_tier,
        required_methods=required_methods,
    )
    arm_counts = {
        method: len(arm_attempts[method]) for method in required_methods
    }
    candidates = _matrix_candidates(
        attempts,
        case_id=case_id,
        effort_tier=effort_tier,
        required_methods=required_methods,
    )
    publication_excluded_attempts = {
        method: [
            copy.deepcopy(attempt["publication_exclusion"])
            for attempt in attempts
            if (
                attempt["case_id"] == case_id
                and attempt["effort_tier"] == effort_tier
                and attempt["method"] == method
                and attempt.get("publication_exclusion") is not None
            )
        ]
        for method in required_methods
    }
    selected_paths = {
        str(attempt["final_path"])
        for method in required_methods
        for attempt in arm_attempts[method]
    }
    excluded_attempts = {
        method: [
            str(attempt["final_path"])
            for attempt in candidates[method]
            if str(attempt["final_path"]) not in selected_paths
        ]
        for method in required_methods
    }
    fingerprints = _fingerprints(arm_attempts, required_methods)
    reasons: list[str] = []
    excluded_paths = [
        path for method in required_methods for path in excluded_attempts[method]
    ]
    if excluded_paths:
        reasons.append(
            "eligible recorded attempt(s) fail command/live/method-artifact "
            "provenance: " + ", ".join(excluded_paths)
        )
    for method in required_methods:
        if arm_counts[method] < minimum_runs_per_arm:
            reasons.append(
                f"{method} requires at least {minimum_runs_per_arm} eligible live "
                f"recorded run(s); found {arm_counts[method]}"
            )
    if len(set(arm_counts.values())) != 1:
        reasons.append(
            "arm counts must be equal; found "
            + ", ".join(
                f"{method}={arm_counts[method]}" for method in required_methods
            )
        )
    shared = sorted({
        fingerprint
        for values in fingerprints.values()
        for fingerprint in values
    })
    if (
        any(len(fingerprints[method]) != 1 for method in required_methods)
        or len(shared) != 1
    ):
        reasons.append(
            "all eligible arm runs must share one exact input-binding fingerprint; "
            + ", ".join(
                f"{method}={fingerprints[method]}" for method in required_methods
            )
        )
    expected_source = (
        f"demo/experiment-inputs/{case_id}/{input_version}/comparison.json"
    )
    comparison_contract_observations = {
        method: [
            {
                "final_path": attempt["final_path"],
                "sha256": _comparison_binding(attempt)[0],
                "source": _comparison_binding(attempt)[1],
            }
            for attempt in arm_attempts[method]
        ]
        for method in required_methods
    }
    if input_contract_status == "deferred":
        reasons.append(
            "comparison input contract is deferred; commit its SHA-256 before "
            "executing this matrix"
        )
    else:
        mismatches = [
            observation["final_path"]
            for method in required_methods
            for observation in comparison_contract_observations[method]
            if (
                observation["sha256"] != expected_comparison_sha256
                or observation["source"] != expected_source
            )
        ]
        if mismatches:
            reasons.append(
                "eligible arm inputs do not match the precommitted comparison "
                "contract: " + ", ".join(mismatches)
            )
    return {
        "arm_attempts": arm_attempts,
        "arm_counts": arm_counts,
        "excluded_attempts": excluded_attempts,
        "publication_excluded_attempts": publication_excluded_attempts,
        "input_binding_fingerprints": fingerprints,
        "shared_input_binding_fingerprint": shared[0] if len(shared) == 1 else None,
        "input_contract_status": input_contract_status,
        "input_version": input_version,
        "expected_comparison_sha256": expected_comparison_sha256,
        "expected_comparison_source": expected_source,
        "comparison_contract_observations": comparison_contract_observations,
        "complete": not reasons,
        "reasons": reasons,
    }


def _interpretation(
    *, case_id: str, effort_tier: str, minimum_runs_per_arm: int,
    gate: Mapping[str, Any], published_rows: Sequence[Mapping[str, Any]],
    required_methods: Sequence[str],
) -> dict[str, Any]:
    publication_excluded_count = sum(
        len(gate["publication_excluded_attempts"][method])
        for method in required_methods
    )
    quarantine_note = (
        f" {publication_excluded_count} immutable protocol-contaminated "
        "attempt(s) are retained but excluded by the hash-bound publication "
        "quarantine."
        if publication_excluded_count else ""
    )
    if not gate["complete"]:
        counts = gate["arm_counts"]
        paragraph = (
            f"{case_id} has no publishable {effort_tier} head-to-head matrix: "
            + ", ".join(
                f"{method} has {counts[method]}" for method in required_methods
            )
            + " eligible live recorded run(s). The committed "
            f"requirement is equal arms with at least {minimum_runs_per_arm} run(s) "
            "per arm and one exact input-binding fingerprint. No head-to-head "
            "result rows are exposed."
            + quarantine_note
        )
        return {
            "kind": "incomplete-matrix",
            "paragraph": paragraph,
            "arm_observations": None,
        }

    by_method: dict[str, dict[str, Any]] = {}
    phrases: list[str] = []
    for method in required_methods:
        comparisons = [
            row for row in published_rows
            if row["method"] == method and row["defect_id"] is not None
        ]
        caught = [row for row in comparisons if row["caught"] is True]
        via = Counter(
            str(row["caught_via"]) if row["caught_via"] is not None else "null"
            for row in caught
        )
        by_method[method] = {
            "comparison_observation_count": len(comparisons),
            "caught_count": len(caught),
            "caught_via_counts": dict(sorted(via.items())),
        }
        phrases.append(f"{method} caught {len(caught)}/{len(comparisons)}")
    paragraph = (
        f"{case_id} has a complete {effort_tier} matrix with "
        f"{gate['arm_counts'][required_methods[0]]} run(s) per arm bound to exact input "
        f"fingerprint {gate['shared_input_binding_fingerprint']}. "
        + "; ".join(phrases)
        + ". Counts describe final.comparisons exactly; they do not establish a "
        "causal uplift by themselves."
        + quarantine_note
    )
    return {
        "kind": "complete-matrix",
        "paragraph": paragraph,
        "arm_observations": by_method,
    }


def _matrix_results(
    attempts: Sequence[Mapping[str, Any]], eligible_rows: Sequence[Mapping[str, Any]],
    requirements: Sequence[Mapping[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    matrices: list[dict[str, Any]] = []
    published: list[dict[str, Any]] = []
    rows_by_path: dict[str, list[Mapping[str, Any]]] = {}
    for row in eligible_rows:
        rows_by_path.setdefault(str(row["final_path"]), []).append(row)

    for requirement in requirements:
        case_id = str(requirement["case_id"])
        effort_tier = str(requirement["effort_tier"])
        minimum = int(requirement["minimum_runs_per_arm"])
        required_methods = list(requirement["required_methods"])
        gate = _matrix_gate(
            attempts,
            case_id=case_id,
            effort_tier=effort_tier,
            minimum_runs_per_arm=minimum,
            required_methods=required_methods,
            input_version=requirement["input_version"],
            input_contract_status=requirement["input_contract_status"],
            expected_comparison_sha256=requirement["expected_comparison_sha256"],
        )
        matrix_rows: list[dict[str, Any]] = []
        if gate["complete"]:
            for method in required_methods:
                for attempt in gate["arm_attempts"][method]:
                    for raw_row in rows_by_path.get(str(attempt["final_path"]), []):
                        row = copy.deepcopy(raw_row)
                        row["matrix_study"] = requirement["study"]
                        row["matrix_minimum_runs_per_arm"] = minimum
                        matrix_rows.append(row)
            published.extend(matrix_rows)
        interpretation = _interpretation(
            case_id=case_id,
            effort_tier=effort_tier,
            minimum_runs_per_arm=minimum,
            gate=gate,
            published_rows=matrix_rows,
            required_methods=required_methods,
        )
        matrices.append({
            "case_id": case_id,
            "study": requirement["study"],
            "effort_tier": effort_tier,
            "minimum_runs_per_arm": minimum,
            "required_methods": required_methods,
            "arm_counts": gate["arm_counts"],
            "excluded_attempts": gate["excluded_attempts"],
            "publication_excluded_attempts": gate[
                "publication_excluded_attempts"
            ],
            "input_binding_fingerprints": gate["input_binding_fingerprints"],
            "shared_input_binding_fingerprint": gate[
                "shared_input_binding_fingerprint"
            ],
            "input_contract_status": gate["input_contract_status"],
            "input_version": gate["input_version"],
            "expected_comparison_sha256": gate[
                "expected_comparison_sha256"
            ],
            "expected_comparison_source": gate["expected_comparison_source"],
            "comparison_contract_observations": gate[
                "comparison_contract_observations"
            ],
            "complete": gate["complete"],
            "status": "complete" if gate["complete"] else "incomplete",
            "reasons": gate["reasons"],
            "published_row_count": len(matrix_rows),
            "interpretation": interpretation,
        })
    return matrices, published


def _validate_scaling_finding_evidence(
    *,
    attempt: Mapping[str, Any],
    record: Mapping[str, Any],
    live_root: Path,
) -> None:
    final = attempt["final"]
    inputs = final.get("inputs")
    if not isinstance(inputs, dict):
        raise LiveResultsError(
            "complete scaling finding adjudication has malformed inputs"
        )
    attempt_dir = live_root.joinpath(
        *PurePosixPath(str(attempt["final_path"])).parent.parts
    )
    for evidence_ref in record["evidence_refs"]:
        archive_path = str(evidence_ref["archive_path"])
        bound = False
        for binding in inputs.values():
            if not isinstance(binding, dict):
                continue
            archive = binding.get("archive")
            if not isinstance(archive, str):
                continue
            if archive_path == archive or archive_path.startswith(archive + "/"):
                bound = True
                break
        if not bound:
            raise LiveResultsError(
                "complete scaling finding adjudication evidence is outside "
                f"the final input bindings: {archive_path}"
            )
        evidence_path = attempt_dir.joinpath(
            *PurePosixPath(archive_path).parts
        )
        cursor = attempt_dir
        for part in PurePosixPath(archive_path).parts:
            cursor = cursor / part
            if cursor.is_symlink():
                raise LiveResultsError(
                    "refusing symlinked scaling finding evidence: "
                    f"{archive_path}"
                )
        try:
            raw = evidence_path.read_bytes()
        except OSError as exc:
            raise LiveResultsError(
                "cannot read scaling finding evidence "
                f"{archive_path}: {exc}"
            ) from exc
        if _sha256(raw) != evidence_ref["sha256"]:
            raise LiveResultsError(
                "complete scaling finding adjudication evidence hash mismatch: "
                f"{archive_path}"
            )


def _scaling_finding_counts(
    *,
    item: Mapping[str, Any],
    method: str,
    attempts: Sequence[Mapping[str, Any]],
    adjudication: Mapping[str, Any],
    live_root: Path,
) -> dict[str, int]:
    selected_paths = {str(attempt["final_path"]) for attempt in attempts}
    records = [
        record for record in adjudication["finding_adjudications"]
        if record["case_id"] == item["case_id"]
        and record["effort_tier"] == item["effort_tier"]
        and record["method"] == method
        and record["final_path"] in selected_paths
    ]
    records_by_identity = {
        (
            record["final_path"], record["finding_key"],
            record["finding_sha256"],
        ): record
        for record in records
    }
    promoted: list[tuple[Mapping[str, Any], Mapping[str, Any], str]] = []
    target_identities: set[tuple[str, str, str]] = set()
    seen_promoted: set[tuple[str, str, str]] = set()
    for attempt in attempts:
        catches = attempt["final"].get("catches")
        if not isinstance(catches, list) or not all(
            isinstance(catch, dict) for catch in catches
        ):
            raise LiveResultsError(
                "complete scaling run has malformed final catches: "
                f"{attempt['final_path']}"
            )
        target_keys: set[str] = set()
        for comparison in attempt["comparisons"]:
            matched_keys = comparison.get("matched_finding_keys")
            if comparison.get("caught") is True and not (
                isinstance(matched_keys, list)
                and all(isinstance(key, str) and key for key in matched_keys)
            ):
                raise LiveResultsError(
                    "complete scaling target comparison has malformed finding "
                    f"keys: {attempt['final_path']}"
                )
            if comparison.get("caught") is True:
                target_keys.update(matched_keys)
        for catch in catches:
            if catch.get("promoted") is not True:
                continue
            finding_key = catch.get("key")
            if not isinstance(finding_key, str) or not finding_key:
                raise LiveResultsError(
                    "complete scaling promoted finding has no key: "
                    f"{attempt['final_path']}"
                )
            catch_keys = catch.get("keys")
            if not isinstance(catch_keys, list) or not all(
                isinstance(key, str) and key for key in catch_keys
            ):
                raise LiveResultsError(
                    "complete scaling promoted finding has malformed keys: "
                    f"{attempt['final_path']}"
                )
            catch_sha256 = _sha256(_canonical_json(catch))
            identity = (
                str(attempt["final_path"]), finding_key, catch_sha256,
            )
            if identity in seen_promoted:
                raise LiveResultsError(
                    "complete scaling run has a duplicate promoted finding: "
                    f"{attempt['final_path']}"
                )
            seen_promoted.add(identity)
            if target_keys.intersection(catch_keys):
                target_identities.add(identity)
            else:
                promoted.append((attempt, catch, catch_sha256))
    promoted_identities = {
        (str(attempt["final_path"]), str(catch["key"]), catch_sha256)
        for attempt, catch, catch_sha256 in promoted
    }
    record_identities = set(records_by_identity)
    if record_identities.intersection(target_identities):
        raise LiveResultsError(
            f"complete scaling finding adjudication includes a target-matched "
            f"finding for {item['case_id']}/{item['effort_tier']}/{method}"
        )
    if record_identities != promoted_identities:
        raise LiveResultsError(
            f"complete scaling finding adjudication is not exhaustive for "
            f"{item['case_id']}/{item['effort_tier']}/{method}"
        )
    counts = Counter()
    for attempt, catch, catch_sha256 in promoted:
        identity = (
            str(attempt["final_path"]), str(catch["key"]), catch_sha256,
        )
        record = records_by_identity[identity]
        if record["run_id"] != attempt["run_id"]:
            raise LiveResultsError(
                "complete scaling finding adjudication run identity mismatch"
            )
        if record["final_sha256"] != attempt["final_sha256"]:
            raise LiveResultsError(
                "complete scaling finding adjudication final hash mismatch: "
                f"{attempt['final_path']}"
            )
        _validate_scaling_finding_evidence(
            attempt=attempt, record=record, live_root=live_root,
        )
        counts[str(record["classification"])] += 1
    return {
        "promoted": len(seen_promoted),
        "adjudication_required": len(promoted),
        "supported_non_target": counts["supported_non_target"],
        "unsupported": counts["unsupported"],
        "indeterminate": counts["indeterminate"],
    }


def _scaling_method_row(
    *,
    item: Mapping[str, Any],
    gate: Mapping[str, Any],
    method: str,
    status: str,
    adjudication: Mapping[str, Any],
    live_root: Path,
) -> dict[str, Any]:
    complete = gate["complete"] is True
    if complete:
        attempts = gate["arm_attempts"][method]
        supported_target_catches: int | None = 0
        non_merge_runs: int | None = 0
        target_supported_non_merge_runs: int | None = 0
        unmatched_non_merge_runs: int | None = 0
        for attempt in attempts:
            outcome = attempt["outcome"]
            allowed_outcomes = {
                adjudication["scoring_policy"]["merge_outcome"],
                *adjudication["scoring_policy"]["non_merge_outcomes"],
            }
            if outcome not in allowed_outcomes:
                raise LiveResultsError(
                    f"complete scaling cell {item['case_id']}/"
                    f"{item['effort_tier']}/{method} has an outcome outside the "
                    "precommitted scoring policy"
                )
            run_catches = sum(
                comparison.get("caught") is True
                for comparison in attempt["comparisons"]
            )
            supported_target_catches += run_catches
            if outcome != adjudication["scoring_policy"]["merge_outcome"]:
                non_merge_runs += 1
                if run_catches:
                    target_supported_non_merge_runs += 1
                else:
                    unmatched_non_merge_runs += 1
        eligible_runs: int | None = len(attempts)
        defect_observations: int | None = sum(
            len(attempt["comparisons"]) for attempt in attempts
        )
        scoring_status = "target-matches-scored-by-precommitted-comparison"
        finding_counts = _scaling_finding_counts(
            item=item,
            method=method,
            attempts=attempts,
            adjudication=adjudication,
            live_root=live_root,
        )
    else:
        eligible_runs = None
        defect_observations = None
        supported_target_catches = None
        non_merge_runs = None
        target_supported_non_merge_runs = None
        unmatched_non_merge_runs = None
        finding_counts = None
        scoring_status = "not-assessed-incomplete-matrix"
    return {
        "case_id": item["case_id"],
        "scenario": item.get("scenario"),
        "effort_tier": item["effort_tier"],
        "planned_role_sample_count": item["planned_role_sample_count"],
        "method": method,
        "status": status,
        "complete": complete,
        "eligible_run_count": eligible_runs,
        "precommitted_target_observation_count": defect_observations,
        "supported_target_catch_count": supported_target_catches,
        "non_merge_run_count": non_merge_runs,
        "target_supported_non_merge_run_count": target_supported_non_merge_runs,
        "unmatched_non_merge_run_count": unmatched_non_merge_runs,
        "promoted_finding_count": (
            finding_counts["promoted"] if finding_counts is not None else None
        ),
        "supported_non_target_finding_count": (
            finding_counts["supported_non_target"]
            if finding_counts is not None else None
        ),
        "unsupported_objection_count": (
            finding_counts["unsupported"] if finding_counts is not None else None
        ),
        "indeterminate_finding_count": (
            finding_counts["indeterminate"] if finding_counts is not None else None
        ),
        "adjudication_required_count": (
            finding_counts["adjudication_required"]
            if finding_counts is not None else None
        ),
        "finding_adjudication_status": (
            "complete" if complete else "not-assessed-incomplete-matrix"
        ),
        "scoring_status": scoring_status,
        "scoring_policy_kind": adjudication["scoring_policy"]["kind"],
        "adjudication_path": adjudication["path"],
        "adjudication_schema_version": adjudication["schema_version"],
        "adjudication_sha256": adjudication["sha256"],
        "expected_comparison_sha256": item["expected_comparison_sha256"],
    }


def _scaling_status(
    attempts: Sequence[Mapping[str, Any]],
    scaling_plan: Sequence[Mapping[str, Any]],
    adjudication: Mapping[str, Any] | None,
    live_root: Path,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    if scaling_plan and adjudication is None:
        raise LiveResultsError(
            "scaling publication requires a precommitted adjudication artifact"
        )
    statuses: list[dict[str, Any]] = []
    method_rows: list[dict[str, Any]] = []
    for item in scaling_plan:
        case_id = str(item["case_id"])
        effort_tier = str(item["effort_tier"])
        minimum = int(item["minimum_runs_per_arm"])
        gate = _matrix_gate(
            attempts,
            case_id=case_id,
            effort_tier=effort_tier,
            minimum_runs_per_arm=minimum,
            required_methods=item["required_methods"],
            input_version=item["input_version"],
            input_contract_status=item["input_contract_status"],
            expected_comparison_sha256=item["expected_comparison_sha256"],
        )
        observed = (
            sum(gate["arm_counts"].values())
            + sum(len(paths) for paths in gate["excluded_attempts"].values())
            + sum(
                len(entries)
                for entries in gate["publication_excluded_attempts"].values()
            )
        )
        status = (
            "complete" if gate["complete"] else
            "not-started" if observed == 0 else
            "incomplete"
        )
        if adjudication is None:  # Defensive if the loop contract changes.
            raise LiveResultsError(
                "scaling publication has no adjudication artifact"
            )
        cell_method_rows = [
            _scaling_method_row(
                item=item,
                gate=gate,
                method=method,
                status=status,
                adjudication=adjudication,
                live_root=live_root,
            )
            for method in item["required_methods"]
        ]
        method_rows.extend(cell_method_rows)
        if gate["complete"]:
            method_phrases = [
                f"{row['method']} {row['supported_target_catch_count']} matched "
                "target catch(es), "
                f"{row['supported_non_target_finding_count']} supported "
                "non-target finding(s), "
                f"{row['unsupported_objection_count']} unsupported objection(s), "
                f"and {row['indeterminate_finding_count']} indeterminate finding(s)"
                for row in cell_method_rows
            ]
            paragraph = (
                f"{case_id}/{effort_tier} scaling is complete at planned N="
                f"{item['planned_role_sample_count']}: "
                + "; ".join(method_phrases)
                + ". Supported target catches are matched precommitted defect "
                "observations. Target-linked promoted findings are covered by "
                "that exact comparison match; every other promoted finding is "
                "covered by an exact final/finding/evidence hash adjudication. "
                "A non-Merge outcome alone never makes an objection unsupported. "
                "Methods are scored separately."
            )
            non_merge_count: int | None = sum(
                int(row["non_merge_run_count"] or 0)
                for row in cell_method_rows
            )
            precommitted_observations: int | None = sum(
                int(row["precommitted_target_observation_count"] or 0)
                for row in cell_method_rows
            )
            precommitted_caught: int | None = sum(
                int(row["supported_target_catch_count"] or 0)
                for row in cell_method_rows
            )
            target_supported_non_merge_count: int | None = sum(
                int(row["target_supported_non_merge_run_count"] or 0)
                for row in cell_method_rows
            )
            unmatched_non_merge_count: int | None = sum(
                int(row["unmatched_non_merge_run_count"] or 0)
                for row in cell_method_rows
            )
            promoted_finding_count: int | None = sum(
                int(row["promoted_finding_count"] or 0)
                for row in cell_method_rows
            )
            supported_non_target_finding_count: int | None = sum(
                int(row["supported_non_target_finding_count"] or 0)
                for row in cell_method_rows
            )
            unsupported_objection_count: int | None = sum(
                int(row["unsupported_objection_count"] or 0)
                for row in cell_method_rows
            )
            indeterminate_finding_count: int | None = sum(
                int(row["indeterminate_finding_count"] or 0)
                for row in cell_method_rows
            )
            adjudication_required_count: int | None = sum(
                int(row["adjudication_required_count"] or 0)
                for row in cell_method_rows
            )
        else:
            paragraph = (
                f"{case_id}/{effort_tier} scaling is {status}: planned role sample "
                f"count {item['planned_role_sample_count']}, ordinary-live runs "
                f"{gate['arm_counts']['ordinary-live']}, epr-live runs "
                f"{gate['arm_counts']['epr-live']}. This is plan/status metadata, "
                "not a scaling result."
            )
            non_merge_count = None
            precommitted_observations = None
            precommitted_caught = None
            target_supported_non_merge_count = None
            unmatched_non_merge_count = None
            promoted_finding_count = None
            supported_non_target_finding_count = None
            unsupported_objection_count = None
            indeterminate_finding_count = None
            adjudication_required_count = None
        statuses.append({
            "case_id": case_id,
            "scenario": item.get("scenario"),
            "effort_tier": effort_tier,
            "planned_role_sample_count": item["planned_role_sample_count"],
            "minimum_runs_per_arm": minimum,
            "required_methods": item["required_methods"],
            "arm_counts": gate["arm_counts"],
            "excluded_attempts": gate["excluded_attempts"],
            "publication_excluded_attempts": gate[
                "publication_excluded_attempts"
            ],
            "input_binding_fingerprints": gate["input_binding_fingerprints"],
            "shared_input_binding_fingerprint": gate[
                "shared_input_binding_fingerprint"
            ],
            "input_contract_status": gate["input_contract_status"],
            "input_version": gate["input_version"],
            "expected_comparison_sha256": gate[
                "expected_comparison_sha256"
            ],
            "expected_comparison_source": gate["expected_comparison_source"],
            "comparison_contract_observations": gate[
                "comparison_contract_observations"
            ],
            "complete": gate["complete"],
            "status": status,
            "reasons": gate["reasons"],
            "precommitted_target_observation_count": precommitted_observations,
            "supported_target_catch_count": precommitted_caught,
            "non_merge_run_count": non_merge_count,
            "target_supported_non_merge_run_count": (
                target_supported_non_merge_count
            ),
            "unmatched_non_merge_run_count": unmatched_non_merge_count,
            "promoted_finding_count": promoted_finding_count,
            "supported_non_target_finding_count": (
                supported_non_target_finding_count
            ),
            "unsupported_objection_count": unsupported_objection_count,
            "indeterminate_finding_count": indeterminate_finding_count,
            "adjudication_required_count": (
                adjudication_required_count if gate["complete"] else None
            ),
            "finding_adjudication_status": (
                "complete" if gate["complete"] else
                "not-assessed-incomplete-matrix"
            ),
            "adjudication_path": adjudication["path"],
            "adjudication_schema_version": adjudication["schema_version"],
            "adjudication_sha256": adjudication["sha256"],
            "interpretation": paragraph,
        })
    return statuses, method_rows


def summarize_live(
    live_root: str | Path = DEFAULT_LIVE_ROOT,
    study_plan: str | Path = DEFAULT_STUDY_PLAN,
) -> dict[str, Any]:
    """Return a deterministic attempt ledger and complete-matrix publication."""
    root = Path(live_root)
    if root.exists() and not root.is_dir():
        raise LiveResultsError(f"live root is not a directory: {root}")
    plan, plan_sha256, adjudication, quarantine = _load_study_plan(study_plan)
    quarantine_entries = {
        entry["final_path"]: entry for entry in quarantine["entries"]
    }
    strict_quarantine_inventory = (
        root.resolve() == DEFAULT_LIVE_ROOT.resolve()
    )

    attempts: list[dict[str, Any]] = []
    eligible_rows: list[dict[str, Any]] = []
    matched_quarantine_paths: set[str] = set()
    publication_exclusions: list[dict[str, Any]] = []
    for path in sorted(root.glob(FINAL_GLOB), key=lambda item: item.as_posix()):
        final, raw = _read_final(path)
        case_id, run_id, relative = _identity(root, path, final)
        final_sha256 = _sha256(raw)
        quarantine_entry = quarantine_entries.get(relative)
        if (
            quarantine_entry is not None
            and final_sha256 != quarantine_entry["final_sha256"]
        ):
            raise LiveResultsError(
                f"publication quarantine final hash mismatch: {relative}"
            )
        quarantine_reason = None
        publication_exclusion = None
        try:
            _validate_eligible_final(final, path.parent)
        except MissingModelProvenanceError as exc:
            # Historical receipts are immutable. Preserve the authoritative
            # final as an attempt, but never publish it as eligible evidence.
            quarantine_reason = f"missing model provenance: {exc}"
        if quarantine_reason is None and quarantine_entry is None:
            incident_matches = _publication_incident_matches(
                final, path.parent, quarantine["detector"]
            )
            if incident_matches:
                raise LiveResultsError(
                    "eligible EPR final matches the known raw-source "
                    "contamination detector but lacks an exact publication "
                    f"quarantine entry: {relative}"
                )
        if quarantine_entry is not None:
            if quarantine_reason is not None:
                raise LiveResultsError(
                    "publication quarantine entry also has an independent "
                    f"eligibility quarantine: {relative}"
                )
            publication_exclusion = _validate_publication_exclusion(
                final=final,
                attempt_dir=path.parent,
                final_path=relative,
                final_sha256=final_sha256,
                entry=quarantine_entry,
                quarantine=quarantine,
            )
            quarantine_reason = (
                f"publication quarantine {quarantine['reason_code']}: exact "
                "final/result/quote-check hashes matched"
            )
            matched_quarantine_paths.add(relative)
            publication_exclusions.append(copy.deepcopy(publication_exclusion))
        attempt = _attempt(
            final,
            case_id=case_id,
            run_id=run_id,
            final_path=relative,
            final_sha256=final_sha256,
            eligibility_quarantine_reason=quarantine_reason,
            publication_exclusion=publication_exclusion,
        )
        attempts.append(attempt)
        eligible_rows.extend(_eligible_rows(final, attempt=attempt))

    unmatched_quarantine_paths = sorted(
        set(quarantine_entries) - matched_quarantine_paths
    )
    if strict_quarantine_inventory and unmatched_quarantine_paths:
        raise LiveResultsError(
            "production live root is missing declared publication quarantine "
            "final(s): " + ", ".join(unmatched_quarantine_paths)
        )

    matrices, head_to_head_rows = _matrix_results(
        attempts, eligible_rows, plan["matrix_requirements"]
    )
    scaling_status, scaling_rows = _scaling_status(
        attempts, plan["scaling_plan"], adjudication, root
    )
    status_counts = Counter(str(item["status"]) for item in attempts)
    return {
        "schema_version": SUMMARY_SCHEMA,
        "study_plan_schema_version": plan["schema_version"],
        "study_plan_sha256": plan_sha256,
        "study_plan_path": (
            Path(study_plan).relative_to(ROOT).as_posix()
            if Path(study_plan).is_relative_to(ROOT)
            else str(Path(study_plan))
        ),
        "source_glob": FINAL_GLOB,
        "publication_quarantine_path": quarantine["path"],
        "publication_quarantine_path_scope": quarantine["path_scope"],
        "publication_quarantine_schema_version": quarantine["schema_version"],
        "publication_quarantine_sha256": quarantine["sha256"],
        "publication_quarantine_reason_code": quarantine["reason_code"],
        "publication_quarantine_strict_inventory": strict_quarantine_inventory,
        "publication_quarantine_declared_entry_count": len(quarantine_entries),
        "publication_quarantine_matched_entry_count": len(
            matched_quarantine_paths
        ),
        "publication_quarantine_unmatched_final_paths": (
            unmatched_quarantine_paths
        ),
        "publication_excluded_attempt_count": len(publication_exclusions),
        "publication_exclusions": publication_exclusions,
        "scaling_adjudication_path": (
            adjudication["path"] if adjudication is not None else None
        ),
        "scaling_adjudication_path_scope": (
            adjudication["path_scope"] if adjudication is not None else None
        ),
        "scaling_adjudication_schema_version": (
            adjudication["schema_version"] if adjudication is not None else None
        ),
        "scaling_adjudication_sha256": (
            adjudication["sha256"] if adjudication is not None else None
        ),
        "attempt_count": len(attempts),
        "status_counts": dict(sorted(status_counts.items())),
        "attempts": attempts,
        "eligible_rows": eligible_rows,
        "matrix_status": matrices,
        "head_to_head_rows": head_to_head_rows,
        "interpretation_summaries": [
            matrix["interpretation"]["paragraph"] for matrix in matrices
        ],
        "scaling_status": scaling_status,
        "scaling_rows": scaling_rows,
    }


def render_summary(value: Mapping[str, Any]) -> str:
    return json.dumps(
        value, ensure_ascii=False, indent=2, sort_keys=True
    ) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live-root", default=str(DEFAULT_LIVE_ROOT))
    parser.add_argument("--study-plan", default=str(DEFAULT_STUDY_PLAN))
    args = parser.parse_args(argv)
    try:
        value = summarize_live(args.live_root, args.study_plan)
    except LiveResultsError as exc:
        print(f"live summary refused: {exc}", file=sys.stderr)
        return 2
    sys.stdout.write(render_summary(value))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
