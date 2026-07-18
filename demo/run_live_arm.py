"""Run one recorder-bound, tool-less live-review arm.

The recorder is the authority for input archiving.  This harness accepts only
paths inside that immutable attempt directory, gives workers structured data
through :class:`~epr.runner.CodexRunner`, and creates exactly one fresh result
artifact.  It never consumes the hidden comparison contract.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import shutil
import tempfile
from pathlib import Path
from typing import Any, Mapping


_RECORDER_SPEC = importlib.util.spec_from_file_location(
    "epr_live_arm_recorder", Path(__file__).with_name("record_live.py")
)
if not _RECORDER_SPEC or not _RECORDER_SPEC.loader:  # pragma: no cover
    raise RuntimeError("cannot load the live recorder contract")
record_live = importlib.util.module_from_spec(_RECORDER_SPEC)
_RECORDER_SPEC.loader.exec_module(record_live)

from epr import gitops
from epr.model import RunRecord, Trigger
from epr.pipeline import EFFORT, PRContext, run_project_candidate, run_review
from epr.runner import CodexRunner, RunnerResult
from epr.stages import BaselineReview, ProposeOutput, prompt_text, prompt_version


METHOD_CONTEXT = {
    "ordinary-live": "diff-cited",
    "epr-live": "full-kb",
    "context-ablation": "diff-cited",
}
CODEX_REASONING_EFFORT = "high"
REVIEW_CONTEXT = {
    "epr-live": "full-kb",
    "context-ablation": "diff-cited",
}


class LiveArmError(RuntimeError):
    """The live arm cannot proceed without weakening its input contract."""


def _required(environment: Mapping[str, str], name: str) -> str:
    try:
        value = environment[name]
    except KeyError as exc:
        raise LiveArmError(f"missing recorder environment variable {name}") from exc
    if not value:
        raise LiveArmError(f"recorder environment variable {name} is empty")
    return value


def _codex_runner(environment: Mapping[str, str]) -> CodexRunner:
    """Create a live runner whose model identity can be published honestly."""
    model = _required(environment, "EPR_CODEX_MODEL")
    if model != model.strip():
        raise LiveArmError("EPR_CODEX_MODEL cannot contain surrounding whitespace")
    return CodexRunner(
        model=model,
        reasoning_effort=CODEX_REASONING_EFFORT,
    )


def _attempt_dir(environment: Mapping[str, str]) -> Path:
    raw = Path(_required(environment, "EPR_LIVE_ATTEMPT_DIR"))
    if not raw.is_absolute():
        raise LiveArmError("EPR_LIVE_ATTEMPT_DIR must be absolute")
    if raw.is_symlink() or not raw.is_dir():
        raise LiveArmError("EPR_LIVE_ATTEMPT_DIR must be a real directory")
    return raw.resolve()


def _within_attempt(path: Path, attempt_dir: Path, label: str) -> Path:
    if not path.is_absolute():
        raise LiveArmError(f"{label} must be an absolute archived path")
    if path.is_symlink():
        raise LiveArmError(f"{label} cannot be a symlink")
    try:
        resolved = path.resolve(strict=True)
    except FileNotFoundError as exc:
        raise LiveArmError(f"{label} is missing: {path}") from exc
    try:
        resolved.relative_to(attempt_dir)
    except ValueError as exc:
        raise LiveArmError(f"{label} must be inside the archived attempt") from exc
    return resolved


def _input_path(
    environment: Mapping[str, str], attempt_dir: Path, name: str, *, directory: bool,
) -> Path:
    path = _within_attempt(Path(_required(environment, name)), attempt_dir, name)
    if directory != path.is_dir():
        kind = "directory" if directory else "file"
        raise LiveArmError(f"{name} must identify an archived {kind}")
    _reject_symlinks(path)
    return path


def _result_path(environment: Mapping[str, str], attempt_dir: Path) -> Path:
    raw = Path(_required(environment, "EPR_LIVE_RESULT"))
    if not raw.is_absolute():
        raise LiveArmError("EPR_LIVE_RESULT must be absolute")
    try:
        parent = raw.parent.resolve(strict=True)
    except FileNotFoundError as exc:
        raise LiveArmError("EPR_LIVE_RESULT parent directory is missing") from exc
    result = parent / raw.name
    try:
        result.relative_to(attempt_dir)
    except ValueError as exc:
        raise LiveArmError("EPR_LIVE_RESULT must stay inside the attempt directory") from exc
    if os.path.lexists(result):
        raise LiveArmError(f"EPR_LIVE_RESULT already exists: {result}")
    return result


def _reject_symlinks(root: Path) -> None:
    if root.is_symlink():
        raise LiveArmError(f"archived input contains a symlink: {root}")
    if root.is_dir():
        for member in root.rglob("*"):
            if member.is_symlink():
                raise LiveArmError(f"archived input contains a symlink: {member}")


def _json_hash(value: object) -> str:
    encoded = json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode()
    return hashlib.sha256(encoded).hexdigest()


def _ordinary_run_record(
    result: RunnerResult, review: BaselineReview, payload: dict[str, Any],
) -> RunRecord:
    normalized = review.model_dump(mode="json")
    traces = list(result.attempt_traces)
    if not traces:
        raise LiveArmError("ordinary live runner did not preserve its attempt trace")
    return RunRecord(
        stage="baseline",
        role="ordinary-reviewer",
        runner="codex",
        model=result.model,
        prompt_version=prompt_version("baseline_review"),
        usage=result.usage,
        payload=payload,
        payload_sha256=_json_hash(payload),
        attempts=result.attempts,
        output_sha256=_json_hash(normalized),
        normalized_output=normalized,
        attempt_trace_status="complete",
        attempt_traces=traces,
    )


def _write_result(path: Path, value: Mapping[str, Any]) -> None:
    try:
        with path.open("x", encoding="utf-8") as handle:
            json.dump(value, handle, ensure_ascii=False, indent=2, sort_keys=True)
            handle.write("\n")
    except FileExistsError as exc:
        raise LiveArmError(f"EPR_LIVE_RESULT already exists: {path}") from exc


def _ordinary_payload_bindings(
    attempt_dir: Path, diff: Path, cited: Path,
) -> dict[str, dict[str, str]]:
    return {
        "diff": {"archive": diff.relative_to(attempt_dir).as_posix()},
        "cited": {"archive": cited.relative_to(attempt_dir).as_posix()},
    }


def _run_ordinary(
    environment: Mapping[str, str], attempt_dir: Path, result_path: Path,
) -> None:
    # Deliberately do not resolve fixture, candidate, full-context, or any
    # comparison variable in this arm.  They are outside the worker contract.
    diff = _input_path(
        environment, attempt_dir, "EPR_LIVE_DIFF", directory=False
    )
    cited = _input_path(
        environment, attempt_dir, "EPR_LIVE_CITED", directory=True
    )
    payload = record_live.ordinary_payload(
        attempt_dir, _ordinary_payload_bindings(attempt_dir, diff, cited)
    )
    runner = _codex_runner(environment)
    if runner.kind != "codex":
        raise LiveArmError("ordinary live arm requires the tool-less Codex runner")
    result = runner.run(
        "baseline",
        "ordinary-reviewer",
        prompt_text("baseline_review"),
        payload,
        BaselineReview,
    )
    review = BaselineReview.model_validate(result.output)
    run = _ordinary_run_record(result, review, payload)
    _write_result(result_path, {
        "schema_version": record_live.ORDINARY_SCHEMA,
        "review_context": "diff-cited",
        "run": run.model_dump(mode="json"),
        "review": review.model_dump(mode="json"),
    })


def _copy_missing_raw(full_context: Path, work_kb: Path) -> None:
    source_root = full_context / "sources" / "raw"
    if not source_root.exists():
        return
    if not source_root.is_dir():
        raise LiveArmError("archived full-context sources/raw is not a directory")
    _reject_symlinks(source_root)
    target_root = work_kb / "sources" / "raw"
    for source in sorted(source_root.rglob("*")):
        relative = source.relative_to(source_root)
        target = target_root / relative
        if source.is_dir():
            target.mkdir(parents=True, exist_ok=True)
            continue
        if not source.is_file():
            raise LiveArmError(f"unsupported archived raw member: {source}")
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            if not target.is_file() or target.read_bytes() != source.read_bytes():
                raise LiveArmError(
                    f"fixture raw bytes disagree with full-context: {relative}"
                )
            continue
        shutil.copyfile(source, target)


def _tree_projection(
    root: Path, *, omit_top_level: frozenset[str] = frozenset(),
) -> dict[str, tuple[str, bytes]]:
    if not root.is_dir():
        raise LiveArmError(f"KB projection root is not a directory: {root}")
    _reject_symlinks(root)
    projection: dict[str, tuple[str, bytes]] = {}
    for member in sorted(root.rglob("*")):
        relative = member.relative_to(root)
        if relative.parts and relative.parts[0] in omit_top_level:
            continue
        key = relative.as_posix()
        if member.is_dir():
            projection[key] = ("directory", b"")
        elif member.is_file():
            projection[key] = ("file", member.read_bytes())
        else:
            raise LiveArmError(f"unsupported KB projection member: {member}")
    return projection


def _assert_candidate_projection(
    work_kb: Path, base_commit: str, archived_diff: Path, full_context: Path,
) -> None:
    actual_diff = gitops.unified_diff(work_kb, base_commit).encode()
    if actual_diff != archived_diff.read_bytes():
        raise LiveArmError("live-projected candidate diff does not byte-match archive")
    actual_tree = _tree_projection(
        work_kb, omit_top_level=frozenset({".git", ".epistemic"})
    )
    expected_tree = _tree_projection(full_context)
    if actual_tree != expected_tree:
        raise LiveArmError("live-projected KB does not byte-match full-context archive")


def _run_epistemic(
    method: str,
    environment: Mapping[str, str],
    attempt_dir: Path,
    result_path: Path,
) -> None:
    # The cited bundle is not opened separately here: review payloads are
    # reconstructed canonically from the projected KB and its pinned raw files.
    fixture = _input_path(
        environment, attempt_dir, "EPR_LIVE_FIXTURE", directory=True
    )
    candidate_path = _input_path(
        environment, attempt_dir, "EPR_LIVE_CANDIDATE", directory=False
    )
    archived_diff = _input_path(
        environment, attempt_dir, "EPR_LIVE_DIFF", directory=False
    )
    full_context = _input_path(
        environment, attempt_dir, "EPR_LIVE_FULL_CONTEXT", directory=True
    )
    try:
        candidate = ProposeOutput.model_validate_json(candidate_path.read_text())
    except (ValueError, UnicodeDecodeError) as exc:
        raise LiveArmError(f"archived candidate is not a ProposeOutput: {exc}") from exc

    with tempfile.TemporaryDirectory(prefix="epr-live-arm-") as temporary:
        temp_root = Path(temporary)
        work_kb = temp_root / "kb"
        gitops.init_kb(fixture, work_kb)
        pr_id = "live-review"
        base_commit = gitops.start_pr(work_kb, pr_id)
        _copy_missing_raw(full_context, work_kb)

        effort_tier = _required(environment, "EPR_LIVE_EFFORT")
        if effort_tier not in EFFORT:
            raise LiveArmError(f"unsupported EPR_LIVE_EFFORT: {effort_tier!r}")
        runner = _codex_runner(environment)
        if runner.kind != "codex":
            raise LiveArmError("EPR live arm requires the tool-less Codex runner")
        context = PRContext(
            work_kb=work_kb,
            run_dir=temp_root / "runs",
            pr_id=pr_id,
            title="Review a proposed knowledge-base update",
            trigger=Trigger(
                kind="audit", note="Review the supplied fixed candidate."
            ),
            effort=EFFORT[effort_tier],
            base_commit=base_commit,
        )
        projected = run_project_candidate(context, runner, candidate)
        _assert_candidate_projection(
            work_kb, base_commit, archived_diff, full_context
        )
        packet = run_review(
            context,
            runner,
            projected,
            raw_dir=work_kb / "sources" / "raw",
            review_context=REVIEW_CONTEXT[method],
        )
        artifact = packet.artifact_dict()

    _write_result(result_path, artifact)


def run_from_environment(environment: Mapping[str, str] | None = None) -> Path:
    """Execute one arm using only the recorder's environment contract."""
    env = os.environ if environment is None else environment
    method = _required(env, "EPR_LIVE_METHOD")
    if method not in METHOD_CONTEXT:
        raise LiveArmError(f"unsupported EPR_LIVE_METHOD: {method!r}")
    declared_context = _required(env, "EPR_LIVE_REVIEW_CONTEXT")
    if declared_context != METHOD_CONTEXT[method]:
        raise LiveArmError(
            f"{method} requires EPR_LIVE_REVIEW_CONTEXT "
            f"{METHOD_CONTEXT[method]!r}"
        )
    attempt_dir = _attempt_dir(env)
    result_path = _result_path(env, attempt_dir)
    journal_path = attempt_dir / "model-attempts.jsonl"
    previous_journal = os.environ.get("EPR_RUN_JOURNAL")
    previous_attempt = os.environ.get("EPR_LIVE_ATTEMPT_DIR")
    os.environ["EPR_RUN_JOURNAL"] = str(journal_path)
    os.environ["EPR_LIVE_ATTEMPT_DIR"] = str(attempt_dir)
    try:
        if method == "ordinary-live":
            _run_ordinary(env, attempt_dir, result_path)
        else:
            _run_epistemic(method, env, attempt_dir, result_path)
    finally:
        if previous_journal is None:
            os.environ.pop("EPR_RUN_JOURNAL", None)
        else:
            os.environ["EPR_RUN_JOURNAL"] = previous_journal
        if previous_attempt is None:
            os.environ.pop("EPR_LIVE_ATTEMPT_DIR", None)
        else:
            os.environ["EPR_LIVE_ATTEMPT_DIR"] = previous_attempt
    return result_path


def main() -> int:
    result = run_from_environment()
    print(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
