"""Prompt provenance and model-facing locator contracts."""

import hashlib
from pathlib import Path

import pytest
from pydantic import ValidationError

from epr import kb, pipeline, stages
from epr.model import SourceDelta, Trigger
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


def test_corpus_manifest_is_complete_compact_and_in_every_review_payload(tmp_path):
    raw_root = tmp_path / "sources" / "raw"
    raw_root.mkdir(parents=True)
    raw_bytes = b"literal pinned A\r\n"
    (raw_root / kb.sanitize_source_id("source:a")).with_suffix(".txt").write_bytes(
        raw_bytes)
    state = kb.KB(tmp_path, {
        ("source", "source:b"): kb.Entity(
            "source", "source:b", "sources/b.md",
            {"title": "B", "perspective_tags": ["critic"],
             "lineage": {"group": "lab-b", "dataset": "shared"}},
            "## Summary\n\nA second source.\n"),
        ("source", "source:a"): kb.Entity(
            "source", "source:a", "sources/a.md", {"title": "A"},
            "## Abstract\n\nA first source.\n"),
    })
    manifest = stages.corpus_manifest(state)
    check = stages.check_payload({}, {}, [], [], [], {}, {}, manifest)
    adversary = stages.adversary_payload({}, {}, [], manifest)

    assert [item.id for item in manifest] == ["source:a", "source:b"]
    assert manifest[0].description == "A first source."
    assert manifest[0].raw_available is True
    assert manifest[0].raw_sha256 == hashlib.sha256(raw_bytes).hexdigest()
    assert manifest[1].raw_available is False
    assert manifest[1].raw_sha256 is None
    assert manifest[1].perspective_tags == ["critic"]
    assert manifest[1].lineage == {"dataset": "shared", "group": "lab-b"}
    assert check["corpus_manifest"] == adversary["corpus_manifest"]
    assert check["review_context"] == "full-kb"
    assert adversary["review_context"] == "full-kb"
    assert check["context_entities"] == adversary["context_entities"] == []
    assert check["granted_raw_source_texts"] == {}
    assert adversary["granted_raw_source_texts"] == {}


def test_added_source_preserves_manifest_metadata(tmp_path):
    (tmp_path / "sources" / "raw").mkdir(parents=True)
    source_id = "source:correlated"
    raw_bytes = b"Pinned source bytes.\n"
    (tmp_path / "sources" / "raw" /
     f"{kb.sanitize_source_id(source_id)}.txt").write_bytes(raw_bytes)

    kb.apply_source_delta(tmp_path, SourceDelta(
        op="add",
        source_id=source_id,
        title="Correlated follow-up",
        reliability="peer-reviewed",
        description="A follow-up analysis of the same recorded cohort.",
        perspective_tags=["follow-up", "cohort"],
        lineage={
            "group": "Example Research Group",
            "dataset": "cohort-01",
            "overlap": {"participants": True},
        },
        summary="The pinned source reports a follow-up analysis.",
    ))

    state = kb.load(tmp_path)
    source = state.get("source", source_id)
    assert source is not None
    assert source.front["description"] == (
        "A follow-up analysis of the same recorded cohort."
    )
    assert source.front["perspective_tags"] == ["follow-up", "cohort"]
    assert source.front["lineage"] == {
        "group": "Example Research Group",
        "dataset": "cohort-01",
        "overlap": {"participants": True},
    }

    manifest = stages.corpus_manifest(state)
    assert len(manifest) == 1
    assert manifest[0].description == source.front["description"]
    assert manifest[0].perspective_tags == ["cohort", "follow-up"]
    assert manifest[0].lineage == source.front["lineage"]
    assert manifest[0].raw_sha256 == hashlib.sha256(raw_bytes).hexdigest()


def test_baseline_findings_require_nonblank_quotes_but_may_be_empty():
    clean = stages.BaselineReview(
        review_markdown="No material concerns.", recommendation="merge")
    assert clean.findings == []

    finding = stages.BaselineFinding(
        finding_key="scope:claim-x", family="scope_preservation",
        target="claim:x", severity="material", allegation="Scope expanded.",
        evidence_quote="  exact visible quote  ",
        smallest_fix="Restore the qualifier.")
    assert finding.evidence_quote == "exact visible quote"

    with pytest.raises(ValidationError, match="at least 1 character"):
        stages.BaselineFinding(
            finding_key="scope:claim-x", family="scope_preservation",
            target="claim:x", severity="material", allegation="Scope expanded.",
            evidence_quote="   ", smallest_fix="Restore the qualifier.")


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
