import shutil
from pathlib import Path

import pytest

from epr import kb, pipeline, stages
from epr.model import (BeforeAfter, ClaimDelta, Excerpt, Locator, NoChange,
                       SourceDelta, Trigger)
from epr.runner import RunnerResult


FIXTURE = Path(__file__).parent.parent / "fixtures" / "attention-wiki"


def test_propose_payload_names_the_ingested_source():
    payload = stages.propose_payload(
        {"kind": "new_source"}, "raw", [], [], {},
        ingested_source_id="url:example")
    assert payload["ingested_source_id"] == "url:example"


def test_source_binding_rejects_ignoring_triggering_bytes():
    base = kb.load(FIXTURE)
    out = stages.ProposeOutput(
        source_deltas=[SourceDelta(
            op="add", source_id="url:invented", summary="self-certified")],
        deltas=[ClaimDelta(
            op="add", claim_id="invented", statement=BeforeAfter(after="Invented."),
            rationale="test")])
    with pytest.raises(ValueError, match="not bound to ingested source"):
        pipeline._validate_source_binding(base, out, "url:actual")


def test_source_binding_accepts_grounded_no_change():
    base = kb.load(FIXTURE)
    out = stages.ProposeOutput(
        grounding=[Excerpt(
            source_id="arxiv:2205.14135", quote="exact softmax attention",
            locator=Locator(file="sources/arxiv-2205.14135.md"),
            why_relevant="confirms current claim")],
        no_change=NoChange(reason="Already represented."))
    pipeline._validate_source_binding(base, out, "arxiv:2205.14135")


def test_source_binding_rejects_uningested_second_new_source():
    base = kb.load(FIXTURE)
    out = stages.ProposeOutput(
        source_deltas=[
            SourceDelta(op="add", source_id="url:actual", summary="actual"),
            SourceDelta(op="add", source_id="url:other", summary="other"),
        ],
        deltas=[ClaimDelta(
            op="add", claim_id="new", statement=BeforeAfter(after="New claim."),
            rationale="test")])
    with pytest.raises(ValueError, match="without ingested raw bytes"):
        pipeline._validate_source_binding(base, out, "url:actual")


def test_every_door_rejects_a_new_source_without_raw_bytes(tmp_path):
    work = tmp_path / "kb"
    shutil.copytree(FIXTURE, work)
    (work / "coverage.yaml").write_text("{}\n")
    proposal = stages.ProposeOutput(source_deltas=[SourceDelta(
        op="add", source_id="url:invented", summary="model-authored summary")])

    class StubRunner:
        kind = "fake"

        def run(self, *args, **kwargs):
            return RunnerResult(output=proposal.model_dump(mode="json"), model="fake",
                                usage=None, attempts=1)

    ctx = pipeline.PRContext(
        work_kb=work, run_dir=tmp_path / "runs", pr_id="challenge",
        title="Challenge", trigger=Trigger(kind="question"),
        effort=pipeline.EFFORT["focused"], base_commit="unused")
    with pytest.raises(ValueError, match="lack raw bytes"):
        pipeline.run_propose(ctx, StubRunner(), challenge=True)


def test_propose_receives_exact_existing_and_raw_locator_paths(tmp_path):
    work = tmp_path / "kb"
    shutil.copytree(FIXTURE, work)
    (work / "coverage.yaml").write_text("{}\n")
    raw = work / "sources" / "raw" / "case-new.txt"
    raw.parent.mkdir(parents=True)
    raw.write_text("new source bytes")
    existing_raw = raw.parent / "arxiv-2205.14135.txt"
    existing_raw.write_text("existing authoritative bytes")
    captured = {}
    proposal = stages.ProposeOutput(no_change=NoChange(reason="No change."))

    class StubRunner:
        kind = "fake"

        def run(self, stage, role, prompt, payload, schema, **kwargs):
            captured.update(payload)
            return RunnerResult(output=proposal.model_dump(mode="json"), model="fake",
                                usage=None, attempts=1)

    ctx = pipeline.PRContext(
        work_kb=work, run_dir=tmp_path / "runs", pr_id="locators",
        title="Locators", trigger=Trigger(kind="question"),
        effort=pipeline.EFFORT["focused"], base_commit="unused")
    pipeline.run_propose(
        ctx, StubRunner(), targets=[("source", "arxiv:2205.14135")],
        raw_source_ids={"case:new"})

    locators = captured["accepted_source_locators"]
    assert locators["arxiv:2205.14135"] == [
        "sources/arxiv-2205.14135.md", "sources/raw/arxiv-2205.14135.txt"]
    assert locators["case:new"] == [
        "sources/case-new.md", "sources/raw/case-new.txt"]


def test_source_filename_collision_cannot_amend_another_source(tmp_path):
    root = tmp_path / "kb"
    (root / "sources").mkdir(parents=True)
    kb.apply_source_delta(
        root, SourceDelta(op="add", source_id="case:first", summary="original"))
    with pytest.raises(ValueError, match="id/path collision"):
        kb.apply_source_delta(
            root, SourceDelta(op="amend", source_id="case/first", summary="overwrite"))
    assert kb.load(root).get("source", "case:first").body.strip().endswith("original")
