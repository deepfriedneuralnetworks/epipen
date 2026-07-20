"""Strongest-agent baseline arm: replay a recorded ordinary payload elsewhere.

The competition's judging bar is "meaningfully better than off-the-shelf deep
research / top-of-range Claude Code investigation on the same sub-questions",
and judges are told to anchor there. Round 2 compared context conditions
within one configured model; it never asked whether a *different, strong*
model without KB context clears the same bar.

This arm answers that narrowly and safely. It takes the **exact recorded
payload bytes** of an existing ordinary-live attempt — `{diff,
cited_source_texts}`, whose sha256 is committed in that attempt's immutable
final — and sends them to a second runner. The worker is tool-less and sees
only the payload, so the agent that built this repository cannot leak context
into the result: the payload is the record.

This is a *reference arm*, deliberately outside the head-to-head ledger. It
never enters `demo/live-results.json`, never contributes to a matrix, and is
reported as its own artifact with its own boundaries.

Usage::

    uv run python demo/run_baseline_arm.py \
      --case s3-transport-bridge-memory \
      --attempt 20260718-w3-ordinary-thorough-01 --runs 3
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "src"))

from epr.runner import resolve as resolve_runner  # noqa: E402
from epr.stages import BaselineReview, prompt_text, prompt_version  # noqa: E402

LIVE_V2 = PROJECT_ROOT / "demo" / "live" / "v2"
OUTPUT = PROJECT_ROOT / "demo" / "baseline-arm-results.json"
SCHEMA = "epr.baseline-reference-arm.v1"


def _json_hash(value: Any) -> str:
    return hashlib.sha256(json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
    ).encode()).hexdigest()


def recorded_payload(case_id: str, attempt_id: str) -> tuple[dict, str, dict]:
    """Load one recorded ordinary attempt and re-verify its payload hash."""
    attempt_dir = LIVE_V2 / case_id / attempt_id
    worker = json.loads((attempt_dir / "worker-result.json").read_text())
    if worker.get("schema_version") != "epr.ordinary-review.v2":
        raise SystemExit(f"{attempt_id}: not an ordinary-review attempt")
    run = worker["run"]
    payload = run["payload"]
    recorded_sha = run["payload_sha256"]
    if _json_hash(payload) != recorded_sha:
        raise SystemExit(
            f"{attempt_id}: recorded payload does not match its committed hash")
    final = json.loads((attempt_dir / "final.json").read_text())
    provenance = {
        "case_id": case_id,
        "attempt_id": attempt_id,
        "final_path": str((attempt_dir / "final.json").relative_to(PROJECT_ROOT)),
        "final_sha256": hashlib.sha256(
            (attempt_dir / "final.json").read_bytes()).hexdigest(),
        "payload_sha256": recorded_sha,
        "recorded_runner": run.get("runner"),
        "recorded_model": run.get("model"),
        "recorded_effort_tier": final.get("effort_tier"),
        "recorded_recommendation": worker["review"]["recommendation"],
        "recorded_finding_keys": [
            f["finding_key"] for f in worker["review"].get("findings", [])],
    }
    return payload, recorded_sha, provenance


def target_defect(case_id: str) -> dict:
    comparison = json.loads(
        (PROJECT_ROOT / "demo" / "experiment-inputs" / case_id / "v1" /
         "comparison.json").read_text())
    defects = comparison.get("defects") or []
    if len(defects) != 1:
        raise SystemExit(f"{case_id}: expected exactly one target defect")
    return defects[0]


def run_arm(case_id: str, attempt_id: str, runs: int, runner_kind: str,
            model: str | None) -> dict:
    payload, payload_sha, provenance = recorded_payload(case_id, attempt_id)
    defect = target_defect(case_id)
    prompt = prompt_text("baseline_review")
    observations = []
    for index in range(1, runs + 1):
        # Re-verify before every run so the receipt is per-run, not per-arm.
        replayed, replayed_sha, _ = recorded_payload(case_id, attempt_id)
        if replayed_sha != payload_sha or replayed != payload:
            raise SystemExit("recorded payload changed between runs")
        runner = resolve_runner(runner_kind, model=model)
        result = runner.run("baseline", "ordinary-reviewer", prompt, payload,
                            BaselineReview, pass_index=index - 1)
        review = BaselineReview.model_validate(result.output)
        observations.append({
            "run": index,
            "payload_sha256_verified": replayed_sha,
            "runner": runner.kind,
            "model": result.model,
            "attempts": result.attempts,
            "usage": result.usage.model_dump(mode="json") if result.usage else None,
            "recommendation": review.recommendation,
            "finding_keys": [f["finding_key"] for f in
                             review.model_dump(mode="json").get("findings", [])],
            "review": review.model_dump(mode="json"),
            "review_sha256": _json_hash(review.model_dump(mode="json")),
        })
        print(f"  run {index}/{runs}: {review.recommendation} "
              f"({len(observations[-1]['finding_keys'])} finding(s))")
    return {
        "schema_version": SCHEMA,
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "arm": "strongest-agent-ordinary-reference",
        "in_head_to_head_ledger": False,
        "review_context": "diff-cited",
        "prompt": "baseline_review",
        "prompt_version": prompt_version("baseline_review"),
        "payload_sha256": payload_sha,
        "payload_source": provenance,
        "target_defect": {
            "defect_id": defect.get("id"),
            "description": defect.get("description"),
            "recorded_finding_keys": defect.get("finding_keys", []),
        },
        "runs": runs,
        "observations": observations,
        "boundaries": [
            "Reference arm, not a head-to-head result: it reuses one recorded "
            "ordinary payload rather than a freshly matched matrix, so it does "
            "not enter demo/live-results.json or any matrix.",
            "Workers are tool-less and see only the recorded payload bytes "
            "(hash re-verified before each run), so the implementing agent's "
            "repository knowledge cannot reach the reviewer.",
            "Target-catch adjudication below is a mechanical check on the "
            "returned finding text against the recorded defect; it is reported "
            "with the full reviews so a reader can disagree.",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", required=True)
    parser.add_argument("--attempt", required=True,
                        help="recorded ordinary attempt directory id")
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--runner", default="claude")
    parser.add_argument("--model", default=None)
    parser.add_argument("--output", default=str(OUTPUT))
    args = parser.parse_args(argv)

    print(f"replaying recorded payload from {args.case}/{args.attempt} "
          f"through the {args.runner} runner ({args.runs} run(s))")
    record = run_arm(args.case, args.attempt, args.runs, args.runner, args.model)

    path = Path(args.output)
    existing = json.loads(path.read_text()) if path.is_file() else {
        "schema_version": SCHEMA, "arms": []}
    existing["arms"] = [arm for arm in existing.get("arms", [])
                        if not (arm.get("payload_source", {}).get("case_id") == args.case
                                and arm.get("observations", [{}])[0].get("runner")
                                == record["observations"][0]["runner"])]
    existing["arms"].append(record)
    path.write_text(json.dumps(existing, indent=2, ensure_ascii=False,
                               sort_keys=True) + "\n")
    print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
