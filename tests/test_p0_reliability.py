"""P0 CLI and Git recovery regressions."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from epr import cli, gitops


FIXTURE = Path(__file__).parent.parent / "fixtures" / "attention-wiki"


def test_init_kb_excludes_host_junk_from_the_pinned_baseline(tmp_path):
    fixture = tmp_path / "fixture"
    fixture.mkdir()
    (fixture / "README.md").write_text("fixture\n")
    (fixture / ".DS_Store").write_bytes(b"host metadata")
    cache = fixture / "__pycache__"
    cache.mkdir()
    (cache / "fixture.pyc").write_bytes(b"host bytecode")

    root = tmp_path / "kb"
    gitops.init_kb(fixture, root)

    assert (root / "README.md").is_file()
    assert not (root / ".DS_Store").exists()
    assert not (root / "__pycache__").exists()
    assert "README.md" in gitops._git(root, "ls-files").splitlines()


def test_commit_all_is_a_noop_when_source_bytes_are_already_on_main(tmp_path):
    root = tmp_path / "kb"
    gitops.init_kb(FIXTURE, root)
    gitops.start_pr(root, "first")
    raw = root / "sources" / "raw" / "shared.txt"
    raw.parent.mkdir(parents=True)
    raw.write_text("same authoritative bytes")
    gitops.commit_all(root, "bind source")
    gitops._git(root, "checkout", "-q", "main")
    gitops._git(root, "-c", "user.name=epr", "-c", "user.email=epr@local",
                "merge", "--no-ff", "-q", "epr/first", "-m", "merge first")

    gitops.start_pr(root, "second")
    before = gitops._git(root, "rev-parse", "HEAD")
    raw.write_text("same authoritative bytes")

    assert gitops.commit_all(root, "bind same source") == before
    assert gitops._git(root, "status", "--porcelain") == ""


def test_start_pr_reports_branch_collision_with_next_step(tmp_path):
    root = tmp_path / "kb"
    gitops.init_kb(FIXTURE, root)
    gitops.start_pr(root, "repeat")
    gitops.return_to_main(root)

    with pytest.raises(RuntimeError, match=r"already exists.*another --id"):
        gitops.start_pr(root, "repeat")


def test_main_reports_run_error_and_recovers_main_without_losing_work(
        tmp_path, monkeypatch, capsys):
    root = tmp_path / "kb"
    gitops.init_kb(FIXTURE, root)
    monkeypatch.setattr(cli, "WORK_KB", root)

    def fail(_args):
        gitops.start_pr(root, "failed-run")
        (root / "partial-output.txt").write_text("preserve me")
        raise RuntimeError("runner failed cleanly")

    monkeypatch.setattr(cli, "cmd_run", fail)

    assert cli.main(["--kb", str(root), "run", "unused"]) == 1
    stderr = capsys.readouterr().err
    assert stderr.strip() == "epr: runner failed cleanly"
    assert gitops._git(root, "rev-parse", "--abbrev-ref", "HEAD") == "main"
    assert "epr: preserve partial failed run" in gitops._git(root, "stash", "list")
    assert not (root / "partial-output.txt").exists()


def test_main_keeps_original_error_when_recovery_also_fails(
        tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "WORK_KB", tmp_path / "missing")
    monkeypatch.setattr(
        cli, "cmd_run", lambda _args: (_ for _ in ()).throw(ValueError("bad output")))
    monkeypatch.setattr(
        cli.gitops, "return_to_main",
        lambda _root: (_ for _ in ()).throw(RuntimeError("checkout failed")))

    assert cli.main(["--kb", str(tmp_path / "missing"), "run", "unused"]) == 1
    lines = capsys.readouterr().err.strip().splitlines()
    assert lines == [
        "epr: bad output",
        "epr: could not return working KB to main: checkout failed",
    ]


def test_main_never_unwinds_a_branch_it_did_not_create(
        tmp_path, monkeypatch, capsys):
    root = tmp_path / "kb"
    gitops.init_kb(FIXTURE, root)
    gitops._git(root, "checkout", "-q", "-b", "human-work")
    note = root / "notes.txt"
    note.write_text("still editing")
    monkeypatch.setattr(cli, "WORK_KB", root)
    monkeypatch.setattr(
        cli, "cmd_run",
        lambda _args: (_ for _ in ()).throw(RuntimeError("wrong starting branch")))

    assert cli.main(["--kb", str(root), "run", "unused"]) == 1
    assert "wrong starting branch" in capsys.readouterr().err
    assert gitops._git(root, "rev-parse", "--abbrev-ref", "HEAD") == "human-work"
    assert note.read_text() == "still editing"
    assert gitops._git(root, "stash", "list") == ""


def test_history_requires_a_working_kb(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "WORK_KB", tmp_path / "missing")

    with pytest.raises(SystemExit) as exc:
        cli.cmd_history(SimpleNamespace())

    assert exc.value.code == 1
    assert "run `epr init` first" in capsys.readouterr().err


def test_scenario_mode_is_validated(tmp_path, monkeypatch):
    golden = tmp_path / "goldens" / "bad-mode"
    golden.mkdir(parents=True)
    (golden / "scenario.json").write_text(
        '{"title":"Bad","trigger":{"kind":"question"},"mode":"other"}')
    monkeypatch.setattr(cli, "GOLDENS", tmp_path / "goldens")

    with pytest.raises(SystemExit, match="scenario `mode`"):
        cli.cmd_run(SimpleNamespace(
            scenario="bad-mode", effort="focused", runner="fake",
            model=None, open=False, pr_id=None))


def test_challenge_scenario_uses_the_challenge_prompt(tmp_path, monkeypatch):
    golden = tmp_path / "goldens" / "challenge"
    golden.mkdir(parents=True)
    (golden / "scenario.json").write_text(json.dumps({
        "title": "Challenge", "trigger": {"kind": "question"},
        "mode": "challenge",
    }))
    work = tmp_path / "kb"
    work.mkdir()
    captured = {}
    ctx = object()
    runner = object()
    proposal = object()
    monkeypatch.setattr(cli, "GOLDENS", tmp_path / "goldens")
    monkeypatch.setattr(cli, "WORK_KB", work)
    monkeypatch.setattr(cli, "_start", lambda *args, **kwargs: ctx)
    monkeypatch.setattr(cli, "_runner", lambda *args, **kwargs: runner)
    monkeypatch.setattr(
        cli.pipeline, "run_propose",
        lambda *args, **kwargs: captured.update(kwargs) or proposal)
    monkeypatch.setattr(cli, "_finish", lambda *args, **kwargs: 0)

    assert cli.cmd_run(SimpleNamespace(
        scenario="challenge", effort="focused", runner="fake",
        model=None, open=False, pr_id="challenge")) == 0
    assert captured["challenge"] is True


@pytest.mark.parametrize("name", ["../outside", "nested/fixture", "..", ""])
def test_fixture_names_cannot_escape_fixtures(tmp_path, monkeypatch, name):
    monkeypatch.setattr(cli, "ROOT", tmp_path)

    with pytest.raises(SystemExit, match="one directory name"):
        cli._fixture_path(name)


def test_scenario_initializes_its_named_fixture(tmp_path, monkeypatch):
    custom = tmp_path / "fixtures" / "lhc-wiki"
    custom.mkdir(parents=True)
    golden = tmp_path / "goldens" / "lhc"
    golden.mkdir(parents=True)
    (golden / "scenario.json").write_text(json.dumps({
        "title": "LHC", "trigger": {"kind": "question"},
        "fixture": "lhc-wiki",
    }))
    work = tmp_path / "work" / "kb"
    initialized = []

    monkeypatch.setattr(cli, "ROOT", tmp_path)
    monkeypatch.setattr(cli, "GOLDENS", tmp_path / "goldens")
    monkeypatch.setattr(cli, "WORK_KB", work)

    def fake_init(fixture, target):
        initialized.append((fixture, target))
        target.mkdir(parents=True)
        return "a" * 40

    monkeypatch.setattr(cli.gitops, "init_kb", fake_init)
    monkeypatch.setattr(
        cli, "_start", lambda *args, **kwargs: (_ for _ in ()).throw(
            RuntimeError("stop after init")))

    with pytest.raises(RuntimeError, match="stop after init"):
        cli.cmd_run(SimpleNamespace(
            scenario="lhc", effort="focused", runner="fake",
            model=None, open=False, pr_id=None))

    assert initialized == [(custom.resolve(), work)]


def test_scenario_reports_current_fixture_mismatch_before_starting(tmp_path, monkeypatch):
    golden = tmp_path / "goldens" / "lhc"
    golden.mkdir(parents=True)
    (golden / "scenario.json").write_text(json.dumps({
        "title": "LHC", "trigger": {"kind": "question"},
        "fixture": "lhc-wiki",
        "targets": [["claim", "compact-star-survival-constrains-fast-accretion"]],
    }))
    work = tmp_path / "work" / "kb"
    work.mkdir(parents=True)
    monkeypatch.setattr(cli, "GOLDENS", tmp_path / "goldens")
    monkeypatch.setattr(cli, "WORK_KB", work)

    with pytest.raises(RuntimeError, match=r"init --force --fixture lhc-wiki"):
        cli.cmd_run(SimpleNamespace(
            scenario="lhc", effort="focused", runner="fake",
            model=None, open=False, pr_id=None))


def test_init_uses_the_named_fixture(tmp_path, monkeypatch):
    custom = tmp_path / "fixtures" / "eggs-wiki"
    custom.mkdir(parents=True)
    work = tmp_path / "work" / "kb"
    calls = []
    monkeypatch.setattr(cli, "ROOT", tmp_path)
    monkeypatch.setattr(cli, "WORK_KB", work)
    monkeypatch.setattr(
        cli.gitops, "init_kb",
        lambda fixture, target, force=False: calls.append(
            (fixture, target, force)) or "b" * 40)

    assert cli.cmd_init(SimpleNamespace(fixture="eggs-wiki", force=False,
                                        demo=True)) == 0
    assert calls == [(custom.resolve(), work, False)]
