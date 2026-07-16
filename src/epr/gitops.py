"""Git plumbing for the working KB. Git IS the ledger: branches are PRs,
`--no-ff` merges are decisions, `git log --first-parent` + packets + decision
records are the audit trail. No database."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import yaml

from .model import DecisionRecord, IssueRecord, Packet


def _git(root: Path, *args: str) -> str:
    proc = subprocess.run(["git", "-C", str(root), *args],
                          capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: {proc.stderr.strip()[:300]}")
    return proc.stdout.strip()


DEFAULT_COVERAGE = {
    "scope": [],
    "rules": [{"applies_to": "status=established",
               "min_supporting": 2, "min_reliability": "peer-reviewed"}],
}


def init_kb(fixture: Path, work_kb: Path, coverage: dict | None = None) -> str:
    """Copy the pinned fixture into a fresh git repo with coverage contract and
    issues/ directory. Returns the baseline commit sha."""
    if work_kb.exists():
        shutil.rmtree(work_kb)
    shutil.copytree(fixture, work_kb)
    (work_kb / "issues").mkdir(exist_ok=True)
    (work_kb / "issues" / ".gitkeep").write_text("")
    (work_kb / "coverage.yaml").write_text(yaml.safe_dump(
        coverage or DEFAULT_COVERAGE, sort_keys=False))
    (work_kb / ".epistemic" / "packets").mkdir(parents=True)
    (work_kb / ".epistemic" / "decisions").mkdir(parents=True)
    _git(work_kb, "init", "-b", "main")
    _git(work_kb, "add", "-A")
    _git(work_kb, "-c", "user.name=epr", "-c", "user.email=epr@local",
         "commit", "-q", "-m", "baseline: pinned fixture + coverage contract")
    return _git(work_kb, "rev-parse", "HEAD")


def start_pr(root: Path, pr_id: str) -> str:
    base = _git(root, "rev-parse", "main")
    _git(root, "checkout", "-q", "-b", f"epr/{pr_id}", "main")
    return base


def commit_all(root: Path, message: str) -> str:
    _git(root, "add", "-A")
    _git(root, "-c", "user.name=epr", "-c", "user.email=epr@local",
         "commit", "-q", "-m", message)
    return _git(root, "rev-parse", "HEAD")


def changed_paths(root: Path, base: str) -> list[str]:
    out = _git(root, "diff", "--name-only", base, "HEAD")
    return [p for p in out.splitlines() if p and not p.startswith(".epistemic/")]


def unified_diff(root: Path, base: str) -> str:
    return _git(root, "diff", base, "HEAD", "--", ".", ":!.epistemic")


def write_packet(root: Path, packet: Packet) -> Path:
    path = root / ".epistemic" / "packets" / f"{packet.pr_id}.json"
    path.write_text(json.dumps(packet.model_dump(mode="json"), indent=2,
                               ensure_ascii=False, sort_keys=True))
    return path


def decide(root: Path, packet: Packet, record: DecisionRecord) -> DecisionRecord:
    """Record the human decision. merge = --no-ff merge to main; everything
    else leaves the branch in place. Always returns the final record."""
    dec_dir = root / ".epistemic" / "decisions"
    if record.decision == "merge":
        _git(root, "checkout", "-q", "main")
        _git(root, "-c", "user.name=epr", "-c", "user.email=epr@local",
             "merge", "--no-ff", "-q", f"epr/{packet.pr_id}",
             "-m", f"merge epr/{packet.pr_id}: {packet.title} "
                   f"[decision={record.decision} packet={record.packet_sha256[:12]}]")
        record = record.model_copy(update={"merge_commit": _git(root, "rev-parse", "HEAD")})
        path = dec_dir / f"{packet.pr_id}.json"
        path.write_text(record.model_dump_json(indent=2))
        commit_all(root, f"decision record for {packet.pr_id}")
    else:
        _git(root, "checkout", "-q", "main")
        path = dec_dir / f"{packet.pr_id}.json"
        path.write_text(record.model_dump_json(indent=2))
        commit_all(root, f"decision record for {packet.pr_id}: {record.decision}")
    return record


def open_issue(root: Path, issue: IssueRecord) -> Path:
    """Issues are markdown files in the KB itself — greppable epistemic debt."""
    front = issue.model_dump(mode="json")
    body = (f"## Question\n\n{issue.question}\n\n"
            f"## What would resolve this\n\n{issue.would_resolve or '_unspecified_'}\n")
    fm = yaml.safe_dump(front, sort_keys=False, allow_unicode=True).rstrip()
    on_main = _git(root, "rev-parse", "--abbrev-ref", "HEAD") == "main"
    if not on_main:
        _git(root, "checkout", "-q", "main")
    path = root / "issues" / f"{issue.issue_id}.md"
    path.write_text(f"---\n{fm}\n---\n\n{body}")
    commit_all(root, f"issue {issue.issue_id} (from {issue.opened_by})")
    return path


def revert_merge(root: Path, merge_commit: str, pr_id: str) -> str:
    _git(root, "checkout", "-q", "main")
    _git(root, "-c", "user.name=epr", "-c", "user.email=epr@local",
         "revert", "-m", "1", "--no-edit", merge_commit)
    return _git(root, "rev-parse", "HEAD")


def history(root: Path) -> list[dict]:
    out = _git(root, "log", "--first-parent", "--format=%H%x09%s", "main")
    return [{"commit": h, "subject": s}
            for h, _, s in (line.partition("\t") for line in out.splitlines())]
