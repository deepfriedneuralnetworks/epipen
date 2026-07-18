"""Summarize immutable v2 live attempts without rewriting their evidence.

The recorder's ``final.json`` is the sole empirical input.  This command writes
nothing: it emits a deterministic JSON summary to stdout so a later, explicit
publication step can decide whether and how to update ``demo/results.json``.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Mapping, Sequence


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_LIVE_ROOT = ROOT / "demo" / "live" / "v2"
SUMMARY_SCHEMA = "epr.live-results.v2"
FINAL_SCHEMA = "epr.live-attempt.v2"
FINAL_GLOB = "*/*/final.json"


class LiveResultsError(RuntimeError):
    """A recorded final cannot be summarized without weakening provenance."""


def _sha256(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _read_final(path: Path) -> tuple[dict[str, Any], bytes]:
    if path.is_symlink():
        raise LiveResultsError(f"refusing symlinked live final: {path}")
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise LiveResultsError(f"cannot read live final {path}: {exc}") from exc
    try:
        value = json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise LiveResultsError(f"live final is not valid UTF-8 JSON: {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise LiveResultsError(f"live final must be a JSON object: {path}")
    return value, raw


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


def _attempt(
    final: Mapping[str, Any], *, case_id: str, run_id: str,
    final_path: str, final_sha256: str,
) -> dict[str, Any]:
    eligible = final.get("eligible_for_live_claim") is True
    return {
        "case_id": case_id,
        "run_id": run_id,
        "method": final.get("method"),
        "effort_tier": final.get("effort_tier"),
        "status": final.get("status"),
        "phase": final.get("phase"),
        "eligible_for_live_claim": eligible,
        "execution_class": final.get("execution_class"),
        "execution_origin": final.get("execution_origin"),
        "artifact_type": final.get("artifact_type"),
        "outcome": final.get("outcome"),
        "exit_code": final.get("exit_code"),
        "launch_error": final.get("launch_error"),
        "result_error": final.get("result_error"),
        "error": final.get("error"),
        "comparisons": _comparisons(final, eligible=eligible),
        "final_path": final_path,
        "final_sha256": final_sha256,
    }


def _head_to_head_rows(
    final: Mapping[str, Any], *, attempt: Mapping[str, Any]
) -> list[dict[str, Any]]:
    if not (
        final.get("status") == "recorded"
        and final.get("eligible_for_live_claim") is True
    ):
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
            "defect_id": defect_id,
            "caught": caught,
            "caught_via": caught_via,
            "comparison_index": index if comparison is not None else None,
            "comparison": copy.deepcopy(comparison),
            "final_path": attempt["final_path"],
            "final_sha256": attempt["final_sha256"],
        })
    return rows


def summarize_live(live_root: str | Path = DEFAULT_LIVE_ROOT) -> dict[str, Any]:
    """Return a deterministic ledger and eligible head-to-head rows."""
    root = Path(live_root)
    if root.exists() and not root.is_dir():
        raise LiveResultsError(f"live root is not a directory: {root}")

    attempts: list[dict[str, Any]] = []
    rows: list[dict[str, Any]] = []
    for path in sorted(root.glob(FINAL_GLOB), key=lambda item: item.as_posix()):
        final, raw = _read_final(path)
        case_id, run_id, relative = _identity(root, path, final)
        attempt = _attempt(
            final,
            case_id=case_id,
            run_id=run_id,
            final_path=relative,
            final_sha256=_sha256(raw),
        )
        attempts.append(attempt)
        rows.extend(_head_to_head_rows(final, attempt=attempt))

    status_counts = Counter(str(item["status"]) for item in attempts)
    return {
        "schema_version": SUMMARY_SCHEMA,
        "source_glob": FINAL_GLOB,
        "attempt_count": len(attempts),
        "status_counts": dict(sorted(status_counts.items())),
        "attempts": attempts,
        "head_to_head_rows": rows,
    }


def render_summary(value: Mapping[str, Any]) -> str:
    return json.dumps(
        value, ensure_ascii=False, indent=2, sort_keys=True
    ) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live-root", default=str(DEFAULT_LIVE_ROOT))
    args = parser.parse_args(argv)
    try:
        value = summarize_live(args.live_root)
    except LiveResultsError as exc:
        print(f"live summary refused: {exc}", file=sys.stderr)
        return 2
    sys.stdout.write(render_summary(value))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
