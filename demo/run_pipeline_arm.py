"""Pipeline arms for the nine pre-registered challenges.

Runs `epr challenge` on a fresh work copy of a knowledge base, using the exact
challenge message the committed thorough run was given, and files the resulting
packet under demo/challenge-arms/<arm>/<question>/.

Two arms use this driver (see the preregistration):

* `epr-focused` — the protocol at --effort focused on all nine questions. The
  committed thorough packets under demo/kb-runs/ are the matched other cell.
* `epr-claude`  — the protocol at --effort thorough with an Opus worker, on
  three questions, testing whether the protocol carries across workers.

Work copies live under work/challenge-arms/ (gitignored) seeded from kbs/ at
the tree hashes pinned in the preregistration. The tracked kbs/ trees are never
modified by a run.

Usage::

    uv run python demo/run_pipeline_arm.py --arm epr-focused
    uv run python demo/run_pipeline_arm.py --arm epr-claude --only eggs-1
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ARMS_DIR = PROJECT_ROOT / "demo" / "challenge-arms"
PREREG = ARMS_DIR / "preregistration.json"
KB_RUNS = PROJECT_ROOT / "demo" / "kb-runs"
WORK = PROJECT_ROOT / "work" / "challenge-arms"
SCHEMA = "epr.challenge-pipeline-arm-result.v1"


def _git(root: Path, *args: str) -> str:
    proc = subprocess.run(["git", "-C", str(root), *args],
                          capture_output=True, text=True)
    if proc.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {proc.stderr.strip()}")
    return proc.stdout.strip()


def challenge_message(run_id: str) -> str:
    packet = json.loads((KB_RUNS / run_id / "packet.json").read_text())
    trigger = packet["trigger"]
    if trigger["kind"] != "question":
        raise SystemExit(f"{run_id}: not a challenge packet")
    return trigger["note"]


def seed_work_copy(kb_id: str, question_id: str, arm_id: str,
                   expected_tree: str) -> Path:
    """Fresh git KB seeded from kbs/<kb_id>, verified against the pinned tree."""
    tree = _git(PROJECT_ROOT, "rev-parse", f"HEAD:kbs/{kb_id}")
    if tree != expected_tree:
        raise SystemExit(
            f"{kb_id}: tree {tree} does not match the pre-registered "
            f"{expected_tree}; the benchmark input has moved")
    root = WORK / arm_id / question_id
    if root.exists():
        shutil.rmtree(root)
    root.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(PROJECT_ROOT / "kbs" / kb_id, root)
    _git(root, "init", "-q", "-b", "main")
    _git(root, "add", "-A")
    _git(root, "-c", "user.name=epr-bench", "-c", "user.email=bench@local",
         "commit", "-q", "-m", f"seed {kb_id} at {tree[:12]}")
    return root


def run_question(arm: dict, question: dict, tree: str) -> dict:
    message = challenge_message(question["id"])
    root = seed_work_copy(question["kb"], question["id"], arm["id"], tree)
    baseline_commit = _git(root, "rev-parse", "HEAD")

    subprocess.run([sys.executable, "-m", "epr.cli", "init"], cwd=root,
                   check=True, capture_output=True, text=True,
                   env={**__import__("os").environ,
                        "PYTHONPATH": str(PROJECT_ROOT / "src")})

    effort = "focused" if arm["id"] == "epr-focused" else "thorough"
    cmd = [sys.executable, "-m", "epr.cli", "challenge", question["target"],
           "-m", message, "--effort", effort, "--runner", arm["runner"]]
    if arm.get("model"):
        cmd += ["--model", arm["model"]]
    if arm["id"] == "epr-widescan":
        # The context ablation: lift the scan bound so the reviewer sees the
        # whole KB. Recorded as tier `custom`, which is the point.
        cmd += ["--hops", "4", "--candidates", "512"]
    print(f"  {question['id']}: epr challenge --effort {effort} "
          f"--runner {arm['runner']}")
    proc = subprocess.run(cmd, cwd=root, capture_output=True, text=True,
                          env={**__import__("os").environ,
                               "PYTHONPATH": str(PROJECT_ROOT / "src")})
    if proc.returncode != 0:
        print(f"    FAILED: {proc.stdout[-600:]}\n{proc.stderr[-600:]}")
        return {"question_id": question["id"], "status": "failed",
                "stdout_tail": proc.stdout[-2000:],
                "stderr_tail": proc.stderr[-2000:]}

    packets = sorted((root / ".epistemic" / "packets").glob("*.json"))
    if len(packets) != 1:
        raise SystemExit(f"{question['id']}: expected one packet, found {len(packets)}")
    packet = json.loads(packets[0].read_text())

    dest = ARMS_DIR / arm["id"] / question["id"]
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copy(packets[0], dest / "packet.json")
    branch = f"epr/{packet['pr_id']}"
    (dest / "branch.diff").write_text(
        _git(root, "diff", f"{baseline_commit}..{branch}") + "\n")

    checks = packet.get("checks", {}).get("hard", [])
    failed = [c for c in checks if not c.get("passed", True)]
    concerns = packet.get("model_concerns") or packet.get("concerns") or []
    record = {
        "question_id": question["id"],
        "status": "recorded",
        "kb": question["kb"],
        "kb_tree": tree,
        "kb_baseline_commit": baseline_commit[:12],
        "target": question["target"],
        "challenge_message": message,
        "runner": arm["runner"],
        "model": arm.get("model"),
        "effort_tier": packet.get("effort_tier", effort),
        "pr_id": packet["pr_id"],
        "packet_file_sha256": hashlib.sha256(
            (dest / "packet.json").read_bytes()).hexdigest(),
        "suggested_disposition": packet.get("suggested_disposition"),
        "no_change": bool(packet.get("no_change")),
        "no_change_reason": packet.get("no_change_reason", ""),
        "deltas": len(packet.get("claim_deltas", [])),
        "hard_checks_total": len(checks),
        "hard_checks_failed": len(failed),
        "failed_check_ids": [c.get("id") or c.get("check") for c in failed],
        "model_concerns": len(concerns),
        "open_questions": len(packet.get("open_questions", [])),
    }
    print(f"    -> {record['suggested_disposition']} "
          f"(no_change={record['no_change']}, "
          f"{record['hard_checks_total'] - record['hard_checks_failed']}"
          f"/{record['hard_checks_total']} checks, "
          f"{record['model_concerns']} concern(s))")
    return record


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--arm", required=True)
    parser.add_argument("--only", default="")
    args = parser.parse_args(argv)

    prereg = json.loads(PREREG.read_text())
    arms = {arm["id"]: arm for arm in prereg["arms"]}
    # Amendments add arms without editing the original preregistration, so the
    # committed plan stays exactly as it was when the first arm ran.
    for path in sorted(ARMS_DIR.glob("amendment-*.json")):
        amendment = json.loads(path.read_text())
        arms[amendment["arm"]["id"]] = amendment["arm"]
    if args.arm not in arms:
        raise SystemExit(f"unknown arm {args.arm}; choose from {sorted(arms)}")
    arm = arms[args.arm]
    if arm["context"] != "protocol":
        raise SystemExit(f"{args.arm} is a baseline arm; use run_challenge_arms.py")

    questions = prereg["question_set"]
    if isinstance(arm["questions"], list):
        questions = [q for q in questions if q["id"] in set(arm["questions"])]
    if args.only:
        wanted = {q.strip() for q in args.only.split(",")}
        questions = [q for q in questions if q["id"] in wanted]

    print(f"arm {arm['id']}: {len(questions)} question(s), "
          f"{arm['runner']} ({arm.get('model') or 'default model'})")

    out_path = ARMS_DIR / f"{arm['id']}.json"
    existing = json.loads(out_path.read_text()) if out_path.is_file() else {}
    observations = {o["question_id"]: o for o in existing.get("observations", [])}
    for question in questions:
        observations[question["id"]] = run_question(
            arm, question, prereg["kb_trees"][question["kb"]])

    record = {
        "schema_version": SCHEMA,
        "arm": arm["id"],
        "label": arm.get("label", arm["id"]),
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "preregistration": "demo/challenge-arms/preregistration.json",
        "structure": arm["structure"],
        "context": arm["context"],
        "in_head_to_head_ledger": False,
        "observations": [observations[k] for k in sorted(observations)],
    }
    out_path.write_text(json.dumps(record, indent=2, ensure_ascii=False,
                                   sort_keys=True) + "\n")
    print(f"wrote {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
