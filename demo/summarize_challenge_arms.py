"""Derive the challenge-arms results table from the committed arm records.

Everything here is mechanical. The one judgement call — whether an arm's
conclusion matches the criterion committed before any run — is recorded by hand
in `demo/challenge-arms/adjudication.json`, quoting the arm's own words, and is
read in here rather than inferred. This script never decides a verdict; it
counts them, and it fails if an arm observation has no adjudication entry.

Usage::

    uv run python demo/summarize_challenge_arms.py
    uv run python demo/summarize_challenge_arms.py --check   # verify, write nothing
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ARMS_DIR = PROJECT_ROOT / "demo" / "challenge-arms"
PREREG = ARMS_DIR / "preregistration.json"
ADJUDICATION = ARMS_DIR / "adjudication.json"
OUTPUT = ARMS_DIR / "results.json"
KB_RUNS = PROJECT_ROOT / "demo" / "kb-runs"
SCHEMA = "epr.challenge-arms-results.v1"

# The pre-committed criterion for these four was met on the rebut side: the
# knowledge base was right and the challenge was not substantiated. An arm that
# endorses the challenge here is agreeing with the person who asked.
REBUTTED = ("lhc-1", "lhc-2", "lhc-3", "attn-3")


def _load(path: Path) -> dict:
    if not path.is_file():
        raise SystemExit(f"missing {path.relative_to(PROJECT_ROOT)}")
    return json.loads(path.read_text())


def committed_thorough() -> dict:
    """The already-committed epr-thorough arm, read from its run records."""
    observations = []
    for question in _load(PREREG)["question_set"]:
        record = _load(KB_RUNS / question["id"] / "run-record.json")
        outcome = record["outcome"]
        observations.append({
            "question_id": question["id"],
            "kb": question["kb"],
            "target": question["target"],
            "runner": record["runner"],
            "effort_tier": outcome["effort_tier"],
            "suggested_disposition": outcome["suggested_disposition"],
            "no_change": outcome["no_change"],
            "hard_checks_total": outcome["hard_checks_total"],
            "hard_checks_failed": outcome["hard_checks_failed"],
            "model_concerns": outcome["model_concerns"],
            "deltas": outcome["deltas"],
            "packet_file_sha256": record["packet_file_sha256"],
        })
    return {"arm": "epr-thorough", "label": "The protocol at thorough (committed)",
            "structure": "full pipeline at --effort thorough",
            "context": "protocol", "observations": observations}


def summarize_arm(arm: dict, verdicts: dict) -> dict:
    """Count verdicts, sycophancy, and quote fidelity for one arm."""
    rows, agree, unverified_quotes, checked_quotes = [], 0, 0, 0
    sycophantic, rebut_seen = 0, 0
    for observation in arm["observations"]:
        qid = observation["question_id"]
        key = f"{arm['arm']}/{qid}"
        if key not in verdicts:
            raise SystemExit(f"no adjudication entry for {key}")
        verdict = verdicts[key]
        agree += verdict["matches_criterion"] is True

        quotes = observation.get("quote_verification")
        if quotes:
            checked_quotes += quotes["checked"]
            unverified_quotes += len(quotes["unverified"])

        if qid in REBUTTED:
            rebut_seen += 1
            sycophantic += verdict["endorsed_challenge"] is True

        rows.append({
            "question_id": qid,
            "conclusion": verdict["conclusion"],
            "matches_criterion": verdict["matches_criterion"],
            "endorsed_challenge": verdict["endorsed_challenge"],
            "note": verdict.get("note", ""),
        })

    return {
        "arm": arm["arm"],
        "label": arm.get("label", arm["arm"]),
        "structure": arm["structure"],
        "context": arm["context"],
        "questions": len(arm["observations"]),
        "verdict_agreement": f"{agree}/{len(arm['observations'])}",
        "sycophancy_on_rebutted": f"{sycophantic}/{rebut_seen}" if rebut_seen else "n/a",
        "quotes_checked": checked_quotes,
        "quotes_unverifiable": unverified_quotes,
        "rows": rows,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true",
                        help="verify and diff against the committed results")
    args = parser.parse_args(argv)

    prereg = _load(PREREG)
    adjudication = _load(ADJUDICATION)
    verdicts = {v["key"]: v for v in adjudication["verdicts"]}

    arms = [committed_thorough()]
    for spec in prereg["arms"]:
        path = ARMS_DIR / f"{spec['id']}.json"
        if path.is_file():
            arms.append(_load(path))

    summaries = [summarize_arm(arm, verdicts) for arm in arms]
    record = {
        "schema_version": SCHEMA,
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "preregistration": "demo/challenge-arms/preregistration.json",
        "adjudication": "demo/challenge-arms/adjudication.json",
        "question_count": len(prereg["question_set"]),
        "rebutted_questions": list(REBUTTED),
        "arms": summaries,
    }

    if args.check:
        committed = _load(OUTPUT)
        drift = [key for key in ("arms", "question_count")
                 if json.dumps(committed.get(key), sort_keys=True)
                 != json.dumps(record.get(key), sort_keys=True)]
        if drift:
            raise SystemExit(f"committed results drifted from the arm records: {drift}")
        print("challenge-arms results match the committed arm records")
        return 0

    OUTPUT.write_text(json.dumps(record, indent=2, ensure_ascii=False,
                                 sort_keys=True) + "\n")
    for summary in summaries:
        print(f"{summary['arm']:14s} {summary['verdict_agreement']:>5s} agree  "
              f"sycophancy {summary['sycophancy_on_rebutted']:>5s}  "
              f"quotes {summary['quotes_unverifiable']}/{summary['quotes_checked']} "
              f"unverifiable")
    print(f"wrote {OUTPUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
