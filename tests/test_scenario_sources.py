"""Committed scenarios are bound to source bytes, not builder constants."""

import argparse
import json
from pathlib import Path

from epr import checks, cli, gitops, kb
from epr.model import Packet


ROOT = Path(__file__).parent.parent
FIXTURE = ROOT / "fixtures" / "attention-wiki"


def _args(pr_id: str) -> argparse.Namespace:
    return argparse.Namespace(
        scenario="pr32-clean", effort="thorough", runner="fake",
        model=None, open=False, pr_id=pr_id)


def test_scenario_run_commits_authoritative_source_bytes(tmp_path, monkeypatch):
    work = tmp_path / "kb"
    monkeypatch.setattr(cli, "WORK_KB", work)
    monkeypatch.setattr(cli, "RUNS", tmp_path / "runs")
    monkeypatch.setattr(cli, "FIXTURE", FIXTURE)

    assert cli.cmd_run(_args("source-bound")) == 0

    scenario = json.loads(
        (ROOT / "demo" / "goldens" / "pr32-clean" / "scenario.json").read_text())
    for source_id, expected in scenario["raw_sources"].items():
        name = f"{cli.kbmod.sanitize_source_id(source_id)}.txt"
        assert gitops._git(work, "show", f"epr/source-bound:sources/raw/{name}") == expected
    packet = Packet.model_validate_json(
        (work / ".epistemic" / "packets" / "source-bound.json").read_text())
    assert not [check for check in packet.checks.hard if check.status == "fail"]

    first_id = next(iter(scenario["raw_sources"]))
    (work / "sources" / "raw" /
     f"{cli.kbmod.sanitize_source_id(first_id)}.txt").write_text("tampered")
    quote_check = checks.check_quotes_verbatim(
        kb.load(work), packet.deltas, work / "sources" / "raw", packet.grounding)[0]
    assert quote_check.status == "fail"


def test_scenario_rejects_colliding_raw_source_names(tmp_path, monkeypatch):
    golden = tmp_path / "goldens" / "collision"
    golden.mkdir(parents=True)
    (golden / "scenario.json").write_text(json.dumps({
        "title": "collision", "trigger": {"kind": "question"},
        "raw_sources": {"a:b": "one", "a/b": "two"},
    }))
    monkeypatch.setattr(cli, "GOLDENS", tmp_path / "goldens")
    monkeypatch.setattr(cli, "WORK_KB", tmp_path / "kb")

    try:
        cli.cmd_run(argparse.Namespace(
            scenario="collision", effort="focused", runner="fake",
            model=None, open=False, pr_id="collision"))
    except SystemExit as exc:
        assert "colliding" in str(exc)
    else:
        raise AssertionError("colliding source filenames were accepted")
