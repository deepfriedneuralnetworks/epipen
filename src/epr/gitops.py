"""Git plumbing for the working KB. Git IS the ledger: branches are PRs,
`--no-ff` merges are decisions, `git log --first-parent` + packets + decision
records are the audit trail. No database."""

from __future__ import annotations

import json
import re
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
SAFE_PR_ID = re.compile(r"^[a-z0-9][a-z0-9._-]{0,95}$")


def validate_pr_id(pr_id: str) -> str:
    if not SAFE_PR_ID.fullmatch(pr_id):
        raise ValueError(
            "PR id must be 1-96 lowercase letters, digits, dots, underscores, or hyphens")
    return pr_id


def init_kb(fixture: Path, work_kb: Path, coverage: dict | None = None,
            *, force: bool = False) -> str:
    """Copy the pinned fixture into a fresh git repo with coverage contract and
    issues/ directory. Returns the baseline commit sha.

    Existing work is preserved unless the caller explicitly opts into the
    destructive reset with ``force=True``.
    """
    if work_kb.exists():
        if not force:
            raise FileExistsError(
                f"working KB already exists at {work_kb}; "
                "use `epr init --force` to replace it")
        if work_kb.is_dir():
            shutil.rmtree(work_kb)
        else:
            work_kb.unlink()
    shutil.copytree(
        fixture,
        work_kb,
        ignore=shutil.ignore_patterns(
            ".git", ".DS_Store", "__pycache__", ".pytest_cache", "*.pyc", "*.pyo"),
    )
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


KB_LAYOUT = ("claims", "sources", "topics")


def adopt_kb(work_kb: Path) -> tuple[str, list[str]]:
    """Adopt an existing knowledge base in place: add epr's record directories
    and the coverage contract without touching the knowledge itself.

    Never re-inits git on an existing repo and never overwrites an existing
    coverage.yaml. Returns (baseline commit sha, repo-relative paths created).
    """
    missing = [d for d in KB_LAYOUT if not (work_kb / d).is_dir()]
    if missing:
        raise ValueError(
            f"not a knowledge base: {work_kb} is missing {'/'.join(missing)}/ "
            "(see docs/kb_contract.md for the expected layout)")
    created: list[str] = []

    def ensure(path: Path, content: str | None = None) -> None:
        if path.exists():
            return
        if content is None:
            path.mkdir(parents=True)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)
        created.append(str(path.relative_to(work_kb)))

    ensure(work_kb / ".epistemic" / "packets")
    ensure(work_kb / ".epistemic" / "decisions")
    # run transcripts and the baked viewer live beside the records but never
    # enter the user's history
    ensure(work_kb / ".epistemic" / ".gitignore", "runs/\nviewer.html\n")
    ensure(work_kb / "issues" / ".gitkeep", "")
    ensure(work_kb / "coverage.yaml",
           yaml.safe_dump(DEFAULT_COVERAGE, sort_keys=False))

    probe = subprocess.run(["git", "-C", str(work_kb), "rev-parse",
                            "--is-inside-work-tree"],
                           capture_output=True, text=True)
    if probe.returncode != 0 or probe.stdout.strip() != "true":
        _git(work_kb, "init", "-b", "main")
        _git(work_kb, "add", "-A")
        _git(work_kb, "-c", "user.name=epr", "-c", "user.email=epr@local",
             "commit", "-q", "-m", "baseline: adopt existing knowledge base")
        return _git(work_kb, "rev-parse", "HEAD"), created

    tracked_new = [p for p in created if (work_kb / p).is_file()]
    if tracked_new:
        _git(work_kb, "add", "--", *tracked_new)
        if _git(work_kb, "diff", "--cached", "--name-only"):
            _git(work_kb, "-c", "user.name=epr", "-c", "user.email=epr@local",
                 "commit", "-q", "-m", "epr: adopt knowledge base")
    return _git(work_kb, "rev-parse", "HEAD"), created


def start_pr(root: Path, pr_id: str) -> str:
    validate_pr_id(pr_id)
    branch = f"epr/{pr_id}"
    current = _git(root, "rev-parse", "--abbrev-ref", "HEAD")
    if current != "main":
        raise RuntimeError(
            f"cannot start {branch}: working KB is on {current}; return to main first")
    if _git(root, "status", "--porcelain"):
        raise RuntimeError("cannot start an Epistemic PR with uncommitted KB changes")
    if _git(root, "branch", "--list", branch):
        raise RuntimeError(
            f"Epistemic PR branch {branch} already exists; choose another --id "
            "or clean up the existing branch")
    base = _git(root, "rev-parse", "main")
    _git(root, "checkout", "-q", "-b", branch, "main")
    return base


def commit_all(root: Path, message: str) -> str:
    _git(root, "add", "-A")
    if not _git(root, "status", "--porcelain"):
        return _git(root, "rev-parse", "HEAD")
    _git(root, "-c", "user.name=epr", "-c", "user.email=epr@local",
         "commit", "-q", "-m", message)
    return _git(root, "rev-parse", "HEAD")


def return_to_main(root: Path) -> None:
    """Recover from a failed generated run without discarding partial work."""
    if not (root / ".git").is_dir():
        return
    current = _git(root, "rev-parse", "--abbrev-ref", "HEAD")
    if current == "main":
        return
    if not current.startswith("epr/"):
        raise RuntimeError(f"refusing to recover unrelated branch {current}")
    if _git(root, "status", "--porcelain"):
        _git(root, "stash", "push", "-q", "--include-untracked", "-m",
             "epr: preserve partial failed run")
    _git(root, "checkout", "-q", "main")


def changed_paths(root: Path, base: str) -> list[str]:
    out = _git(root, "diff", "--name-only", base, "HEAD")
    return [p for p in out.splitlines() if p and not p.startswith(".epistemic/")]


def unified_diff(root: Path, base: str) -> str:
    return _git(root, "diff", base, "HEAD", "--", ".", ":!.epistemic")


def write_packet(root: Path, packet: Packet) -> Path:
    validate_pr_id(packet.pr_id)
    path = root / ".epistemic" / "packets" / f"{packet.pr_id}.json"
    # `epr init` creates this directory, but git cannot track an empty one, so
    # it exists only on branches that already hold a packet. Returning the KB to
    # main removes it again — and without this the next review would run to
    # completion and then die on the final write, losing the whole run.
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(packet.artifact_dict(), indent=2,
                               ensure_ascii=False, sort_keys=True))
    return path


def load_branch_packet(root: Path, pr_id: str) -> tuple[Packet, str]:
    """Load and bind the exact packet at the tip of its Epistemic PR branch."""
    validate_pr_id(pr_id)
    branch = f"epr/{pr_id}"
    packet_path = f".epistemic/packets/{pr_id}.json"
    packet = Packet.model_validate_json(_git(root, "show", f"{branch}:{packet_path}"))
    head = _git(root, "rev-parse", branch)
    packet_commit = _git(root, "log", "-1", "--format=%H", branch, "--", packet_path)
    base = _git(root, "merge-base", "main", branch)
    if packet.pr_id != pr_id or packet.repo.branch != branch:
        raise ValueError("packet identity/repo binding does not match target branch")
    if packet.repo.base_commit != base:
        raise ValueError("packet base_commit does not match target branch merge base")
    if packet_commit != head:
        raise ValueError("target branch changed after its packet was committed")
    return packet, head


def decide(root: Path, packet: Packet, record: DecisionRecord) -> DecisionRecord:
    """Record the human decision. merge = --no-ff merge to main; everything
    else leaves the branch in place. Always returns the final record."""
    verified, branch_head = load_branch_packet(root, packet.pr_id)
    if (verified.sha256() != packet.sha256() or record.pr_id != packet.pr_id or
            record.packet_sha256 != verified.sha256()):
        raise ValueError("decision is not bound to the packet at the target branch tip")
    if _git(root, "status", "--porcelain"):
        raise ValueError("working KB must be clean before recording a decision")
    dec_dir = root / ".epistemic" / "decisions"
    dec_dir.mkdir(parents=True, exist_ok=True)   # empty dirs do not survive git
    if record.decision == "merge":
        _git(root, "checkout", "-q", "main")
        _git(root, "-c", "user.name=epr", "-c", "user.email=epr@local",
             "merge", "--no-ff", "-q", branch_head,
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
