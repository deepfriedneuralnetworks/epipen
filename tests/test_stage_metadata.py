"""Prompt provenance and model-facing locator contracts."""

from pathlib import Path

from epr import pipeline, stages
from epr.model import Trigger
from epr.runner import RunnerResult


def test_check_prompt_versions_bind_the_assembled_role_prompt():
    general = stages.prompt_version("check", "general-reviewer")
    evidence = stages.prompt_version("check", "evidence-verifier")

    assert general != evidence
    assert general == stages.prompt_version("check", "general-reviewer")


def test_propose_payload_exposes_exact_accepted_locators():
    accepted = {
        "arxiv:1234.56789": [
            "sources/arxiv-1234.56789.md",
            "sources/raw/arxiv-1234.56789.txt",
        ]
    }
    payload = stages.propose_payload(
        {"kind": "new_source"}, "source bytes", [], [], {},
        ingested_source_id="arxiv:1234.56789", accepted_locators=accepted)

    assert payload["accepted_source_locators"] == accepted


def test_check_run_record_binds_the_role_specific_prompt(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(
        stages, "prompt_version",
        lambda name, role=None: calls.append((name, role)) or "deadbeef")
    ctx = pipeline.PRContext(
        work_kb=tmp_path, run_dir=tmp_path / "runs", pr_id="metadata",
        title="Metadata", trigger=Trigger(kind="question"),
        effort=pipeline.EFFORT["focused"], base_commit="base")
    runner = type("Runner", (), {"kind": "fake"})()

    pipeline._record(
        ctx, "check", "scope-skeptic", runner,
        RunnerResult(output={}, model="fake", usage=None, attempts=1), "check")

    assert calls == [("check", "scope-skeptic")]
    assert ctx.runs[0].prompt_version == "deadbeef"
