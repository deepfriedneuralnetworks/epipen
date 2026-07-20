"""Recompute quote verification for committed baseline arm records.

Verification is post hoc and deterministic — it re-derives each arm's payload
from the pinned knowledge base and re-checks the stored review's quotes — so it
can be corrected without re-running a single model call. The reviews themselves
are never touched.

Usage::

    uv run python demo/reverify_quotes.py            # rewrite the arm records
    uv run python demo/reverify_quotes.py --check    # verify, write nothing
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "demo"))

from run_challenge_arms import ARMS_DIR, kb_payload, verify_quotes  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)

    changed = []
    for path in sorted(ARMS_DIR.glob("b-*.json")):
        record = json.loads(path.read_text())
        for observation in record["observations"]:
            payload = kb_payload(observation["kb"], observation["target"])
            payload["challenge"] = observation["challenge_message"]
            fresh = verify_quotes(observation["review"], payload)
            if fresh != observation.get("quote_verification"):
                changed.append(f"{record['arm']}/{observation['question_id']}: "
                               f"{observation['quote_verification']['verbatim']}"
                               f"/{observation['quote_verification']['checked']}"
                               f" -> {fresh['verbatim']}/{fresh['checked']}")
                observation["quote_verification"] = fresh
        if not args.check:
            path.write_text(json.dumps(record, indent=2, ensure_ascii=False,
                                       sort_keys=True) + "\n")

    if args.check:
        if changed:
            raise SystemExit("committed quote verification is stale:\n  "
                             + "\n  ".join(changed))
        print("committed quote verification matches a fresh re-derivation")
        return 0

    print("\n".join(changed) if changed else "no change")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
