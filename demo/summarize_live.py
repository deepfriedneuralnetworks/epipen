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
STUDY_PLAN_SCHEMA = "epr.live-study-plan.v1"
SCALING_ADJUDICATION_SCHEMA = "epr.live-scaling-adjudication.v1"
FINAL_GLOB = "*/*/final.json"
HEAD_TO_HEAD_METHODS = ("ordinary-live", "epr-live")
KNOWN_MATRIX_METHODS = (*HEAD_TO_HEAD_METHODS, "context-ablation")
LIVE_RUNNERS = frozenset({"codex", "openrouter", "claude-code"})
SCALING_ADJUDICATION_POLICY = {
    "kind": "deterministic-precommitted-comparison",
    "merge_outcome": "merge",
    "non_merge_outcomes": ["narrow", "open_issue", "request_changes"],
    "run_unit": "eligible-live-run",
    "supported_target_catch_unit": "matched-precommitted-defect-observation",
    "target_supported_non_merge_rule": (
        "non-merge run with at least one comparison caught true"
    ),
    "unmatched_non_merge_rule": (
        "non-merge run with zero comparisons caught true"
    ),
    "unsupported_objection_policy": (
        "not inferable from run disposition or target matching; publish null "
        "until finding-level adjudication is supplied"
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
    """Strictly replay recorder validation and comparison scoring."""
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
        return recorder._comparison_observations(comparison, analysis)
    except LiveResultsError:
        raise
    except Exception as exc:
        raise LiveResultsError(
            f"eligible final strict recorder replay failed: {exc}"
        ) from exc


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
    replayed = _replay_comparison_observations(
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
) -> dict[str, Any]:
    claimed_eligible = (
        final.get("status") == "recorded"
        and final.get("eligible_for_live_claim") is True
    )
    eligible = claimed_eligible and eligibility_quarantine_reason is None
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
            "study plan scaling_adjudication.path_scope must be repository "
            "or study-plan"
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
    if set(artifact) != {"cells", "schema_version", "scoring_policy"}:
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
    return {
        "path": binding["path"],
        "path_scope": binding["path_scope"],
        "schema_version": binding["schema_version"],
        "sha256": actual_sha256,
        "scoring_policy": copy.deepcopy(artifact["scoring_policy"]),
    }


def _load_study_plan(
    path: str | Path,
) -> tuple[dict[str, Any], str, dict[str, Any] | None]:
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
    return plan, _sha256(raw), adjudication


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


def _scaling_method_row(
    *,
    item: Mapping[str, Any],
    gate: Mapping[str, Any],
    method: str,
    status: str,
    adjudication: Mapping[str, Any],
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
    else:
        eligible_runs = None
        defect_observations = None
        supported_target_catches = None
        non_merge_runs = None
        target_supported_non_merge_runs = None
        unmatched_non_merge_runs = None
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
        "unsupported_objection_count": None,
        "adjudication_required_count": (
            non_merge_runs if complete else None
        ),
        "finding_adjudication_status": (
            "not-assessed-incomplete-matrix" if not complete else
            "not-required-all-merge" if non_merge_runs == 0 else
            "adjudication-required"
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
            )
            for method in item["required_methods"]
        ]
        method_rows.extend(cell_method_rows)
        if gate["complete"]:
            method_phrases = [
                f"{row['method']} {row['supported_target_catch_count']} matched "
                "target catch(es) and "
                f"{row['unmatched_non_merge_run_count']} unmatched non-Merge "
                "run(s)"
                for row in cell_method_rows
            ]
            paragraph = (
                f"{case_id}/{effort_tier} scaling is complete at planned N="
                f"{item['planned_role_sample_count']}: "
                + "; ".join(method_phrases)
                + ". Supported target catches are matched precommitted defect "
                "observations. An unmatched non-Merge run has zero target "
                "matches; that does not establish that its objections were "
                "unsupported. Finding-level adjudication remains required for "
                "every non-Merge run. Methods are scored separately."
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
        statuses.append({
            "case_id": case_id,
            "scenario": item.get("scenario"),
            "effort_tier": effort_tier,
            "planned_role_sample_count": item["planned_role_sample_count"],
            "minimum_runs_per_arm": minimum,
            "required_methods": item["required_methods"],
            "arm_counts": gate["arm_counts"],
            "excluded_attempts": gate["excluded_attempts"],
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
            "unsupported_objection_count": None,
            "adjudication_required_count": (
                non_merge_count if gate["complete"] else None
            ),
            "finding_adjudication_status": (
                "not-assessed-incomplete-matrix" if not gate["complete"] else
                "not-required-all-merge" if non_merge_count == 0 else
                "adjudication-required"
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
    plan, plan_sha256, adjudication = _load_study_plan(study_plan)

    attempts: list[dict[str, Any]] = []
    eligible_rows: list[dict[str, Any]] = []
    for path in sorted(root.glob(FINAL_GLOB), key=lambda item: item.as_posix()):
        final, raw = _read_final(path)
        case_id, run_id, relative = _identity(root, path, final)
        quarantine_reason = None
        try:
            _validate_eligible_final(final, path.parent)
        except MissingModelProvenanceError as exc:
            # Historical receipts are immutable. Preserve the authoritative
            # final as an attempt, but never publish it as eligible evidence.
            quarantine_reason = f"missing model provenance: {exc}"
        attempt = _attempt(
            final,
            case_id=case_id,
            run_id=run_id,
            final_path=relative,
            final_sha256=_sha256(raw),
            eligibility_quarantine_reason=quarantine_reason,
        )
        attempts.append(attempt)
        eligible_rows.extend(_eligible_rows(final, attempt=attempt))

    matrices, head_to_head_rows = _matrix_results(
        attempts, eligible_rows, plan["matrix_requirements"]
    )
    scaling_status, scaling_rows = _scaling_status(
        attempts, plan["scaling_plan"], adjudication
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
