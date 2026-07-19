"""Adoption path: `epr init` on a knowledge base that is not ours.

The KB contract (docs/kb_contract.md) promises: adopt in place, create only
epr's record surfaces, never overwrite coverage.yaml, never re-init git on an
existing repo, copy nothing from the bundled fixtures.
"""

import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

from epr import cli, gitops


def make_kb(root: Path) -> Path:
    """Hand-author a minimal conforming KB with no fixture involvement."""
    (root / "claims").mkdir(parents=True)
    (root / "sources").mkdir()
    (root / "topics" / "general").mkdir(parents=True)
    (root / "claims" / "coffee-improves-focus.md").write_text(
        "---\n"
        "id: coffee-improves-focus\n"
        "statement: Moderate coffee intake improves short-term focus.\n"
        "topic: general/habits\n"
        "status: emerging\n"
        "tags: [nutrition]\n"
        "evidence:\n"
        "  - source: url:example-review\n"
        "    stance: supports\n"
        "    quote: Caffeine improved sustained-attention scores.\n"
        "resolution: {state: open, summary: '', open_questions: [],"
        " would_resolve: ''}\n"
        "related: []\n"
        "---\n\n## Discussion\n\nHand-authored test claim.\n")
    (root / "sources" / "url-example-review.md").write_text(
        "---\n"
        "id: url:example-review\n"
        "type: web\n"
        "title: Example caffeine review\n"
        "reliability: anecdotal\n"
        "---\n\n## Summary\n\nA review of caffeine studies.\n")
    (root / "topics" / "general" / "habits.md").write_text(
        "---\nkey_claims: [coffee-improves-focus]\n---\n\nHabits.\n")
    return root


def git(root: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(root), *args], check=True,
                          capture_output=True, text=True).stdout.strip()


def test_adopt_creates_only_epr_surfaces_and_a_git_baseline(tmp_path):
    kb = make_kb(tmp_path / "kb")
    before = sorted(p.relative_to(kb) for p in kb.rglob("*") if p.is_file())

    base, created = gitops.adopt_kb(kb)

    assert (kb / ".epistemic" / "packets").is_dir()
    assert (kb / ".epistemic" / "decisions").is_dir()
    assert (kb / ".epistemic" / ".gitignore").read_text() == "runs/\nviewer.html\n"
    assert (kb / "issues" / ".gitkeep").exists()
    assert (kb / "coverage.yaml").exists()
    # nothing copied from fixtures, nothing rewritten
    after_originals = [p for p in before if (kb / p).is_file()]
    assert after_originals == before
    assert not (kb / "claims" / "attention-scales-quadratically.md").exists()
    assert git(kb, "rev-parse", "--abbrev-ref", "HEAD") == "main"
    assert git(kb, "rev-parse", "HEAD") == base
    assert set(created) >= {".epistemic/.gitignore", "coverage.yaml"}


def test_adopt_preserves_existing_git_history_and_coverage(tmp_path):
    kb = make_kb(tmp_path / "kb")
    coverage = {"scope": ["general"], "rules": []}
    (kb / "coverage.yaml").write_text(yaml.safe_dump(coverage))
    git(kb, "init", "-b", "trunk")
    git(kb, "add", "-A")
    git(kb, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-m", "mine")
    first = git(kb, "rev-parse", "HEAD")

    base, created = gitops.adopt_kb(kb)

    assert git(kb, "rev-parse", "--abbrev-ref", "HEAD") == "trunk"
    assert git(kb, "rev-parse", f"{first}^{{commit}}") == first
    assert yaml.safe_load((kb / "coverage.yaml").read_text()) == coverage
    assert "coverage.yaml" not in created
    assert base == git(kb, "rev-parse", "HEAD")
    assert base != first  # epr's additions were committed on top, not squashed


def test_adopt_is_idempotent(tmp_path):
    kb = make_kb(tmp_path / "kb")
    base1, created1 = gitops.adopt_kb(kb)
    base2, created2 = gitops.adopt_kb(kb)
    assert created2 == []
    assert base1 == base2


def test_adopt_rejects_a_directory_that_is_not_a_kb(tmp_path):
    with pytest.raises(ValueError, match="missing claims/"):
        gitops.adopt_kb(tmp_path)


def test_cmd_init_adopts_and_reports_counts(tmp_path, monkeypatch, capsys):
    kb = make_kb(tmp_path / "kb")
    monkeypatch.setattr(cli, "WORK_KB", kb)
    assert cli.cmd_init(SimpleNamespace(demo=False, force=False)) == 0
    out = capsys.readouterr().out
    assert "adopted KB" in out
    assert "1 claims, 1 sources, 1 topics" in out


def test_cmd_init_points_non_kb_users_at_the_demo(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "ROOT", tmp_path)
    monkeypatch.setattr(cli, "DEMO_KB", tmp_path / "work" / "kb")
    monkeypatch.setattr(cli, "WORK_KB", tmp_path / "work" / "kb")
    assert cli.cmd_init(SimpleNamespace(demo=False, force=False)) == 2
    err = capsys.readouterr().err
    assert "not a knowledge base" in err
    assert "epr init --demo" in err


def test_resolve_paths_prefers_flag_env_cwd_then_demo(tmp_path, monkeypatch):
    kb = make_kb(tmp_path / "somewhere" / "kb")
    monkeypatch.setattr(cli, "ROOT", tmp_path)
    monkeypatch.setattr(cli, "DEMO_KB", tmp_path / "work" / "kb")
    monkeypatch.setattr(cli, "WORK_KB", cli.WORK_KB)  # restore after mutation
    monkeypatch.setattr(cli, "RUNS", cli.RUNS)
    monkeypatch.delenv("EPR_KB", raising=False)

    cli._resolve_paths(str(kb))
    assert cli.WORK_KB == kb.resolve()
    assert cli.RUNS == kb.resolve() / ".epistemic" / "runs"

    monkeypatch.setenv("EPR_KB", str(kb))
    cli._resolve_paths(None)
    assert cli.WORK_KB == kb.resolve()

    monkeypatch.delenv("EPR_KB")
    cli._resolve_paths(None)
    assert cli.WORK_KB == tmp_path / "work" / "kb"  # cwd is not a KB → demo
    assert cli.RUNS == tmp_path / "work" / "runs"

    make_kb(tmp_path)  # now cwd itself conforms
    cli._resolve_paths(None)
    assert cli.WORK_KB == tmp_path
