"""A decision must sign and merge the exact branch-tip packet."""

import datetime as dt
import hashlib
import json
from pathlib import Path

import pytest

from epr import gitops, pipeline, stages
from epr.model import (
    Checks, DecisionRecord, NoChange, Packet, RunAttempt, RunRecord,
)
from epr.runner import build_prompt


FIXTURE = Path(__file__).parent.parent / "fixtures" / "attention-wiki"


def _packet(root: Path, pr_id: str) -> Packet:
    base = gitops.start_pr(root, pr_id)
    effort = pipeline.EFFORT["focused"]
    output = stages.CheckPassOutput(findings=[{
        "check": "clean", "family": family, "target": "packet",
        "status": "pass", "severity": "minor",
        "allegation": "No grounded concern.",
    } for family in stages.FAMILIES]).model_dump(mode="json")
    trigger = {"kind": "question", "ref": None, "note": ""}
    payload = stages.check_payload(
        {
            "deltas": [], "source_deltas": [], "grounding": [],
            "no_change": {
                "is_no_change": True, "reason": "Nothing to change."
            },
            "trigger": trigger, "targets": [],
        },
        {}, [], [], [], {}, {}, [], review_context="full-kb",
    )
    prompt = stages.prompt_text("check", role=stages.CHECK_ROLES[0])
    assembled = build_prompt(prompt, payload, stages.CheckPassOutput)
    raw = json.dumps(output, ensure_ascii=False, sort_keys=True)
    trace = RunAttempt(
        assembled_input=assembled,
        assembled_input_sha256=hashlib.sha256(assembled.encode()).hexdigest(),
        raw_output=raw,
        raw_output_sha256=hashlib.sha256(raw.encode()).hexdigest(),
        normalized_output_sha256=pipeline._json_hash(output),
    )
    run = RunRecord(
        stage="check", role=stages.CHECK_ROLES[0], runner="fake", model="fixture",
        prompt_version=stages.prompt_version(
            "check", role=stages.CHECK_ROLES[0]),
        sample_index=0, phase="initial",
        payload=payload, payload_sha256=pipeline._json_hash(payload),
        output_sha256=pipeline._json_hash(output), normalized_output=output,
        attempt_trace_status="complete", attempt_traces=[trace])
    model_findings, adversary = pipeline.aggregate_outputs(
        [run], effort, False)
    no_change = NoChange(reason="Nothing to change.")
    checks = Checks(model=model_findings)
    proposal = stages.ProposeOutput(no_change=no_change)
    packet = Packet(
        pr_id=pr_id, title="Bound decision", trigger=trigger,
        repo={"base_commit": base, "branch": f"epr/{pr_id}"}, effort=effort,
        review_context="full-kb", runs=[run],
        scan={"roots": [], "source_set": [], "hop_limit": 1,
              "candidate_limit": 8},
        no_change=no_change, checks=checks, adversary=adversary,
        suggested_disposition=pipeline.suggest_disposition(
            checks, adversary, [], proposal),
    )
    gitops.write_packet(root, packet)
    gitops.commit_all(root, f"packet for {pr_id}")
    return packet


def _record(packet: Packet) -> DecisionRecord:
    return DecisionRecord(
        pr_id=packet.pr_id, packet_sha256=packet.sha256(), decision="merge",
        by="test", at=dt.datetime.now(dt.timezone.utc).isoformat())


def test_decision_merges_the_verified_branch_tip(tmp_path):
    root = tmp_path / "kb"
    gitops.init_kb(FIXTURE, root)
    packet = _packet(root, "bound")

    record = gitops.decide(root, packet, _record(packet))

    assert record.merge_commit
    assert gitops._git(root, "rev-parse", "--abbrev-ref", "HEAD") == "main"
    assert (root / ".epistemic" / "packets" / "bound.json").is_file()


def test_decision_rejects_forged_packet_and_post_packet_commits(tmp_path):
    root = tmp_path / "kb"
    gitops.init_kb(FIXTURE, root)
    packet = _packet(root, "guarded")
    forged = packet.model_copy(update={"title": "Different bytes"})
    with pytest.raises(ValueError, match="not bound"):
        gitops.decide(root, forged, _record(forged))

    (root / "after-packet.txt").write_text("not reviewed")
    gitops.commit_all(root, "unreviewed branch change")
    with pytest.raises(ValueError, match="changed after"):
        gitops.load_branch_packet(root, "guarded")


def test_branch_packet_verifier_rejects_a_downgraded_current_packet(tmp_path):
    root = tmp_path / "kb"
    gitops.init_kb(FIXTURE, root)
    packet = _packet(root, "downgraded")
    path = root / ".epistemic" / "packets" / f"{packet.pr_id}.json"
    raw = json.loads(path.read_text())
    raw["schema_version"] = "epr.v1"
    path.write_text(json.dumps(raw))
    gitops.commit_all(root, "malicious schema downgrade")

    with pytest.raises(ValueError, match="epr.v2"):
        gitops.load_branch_packet(root, packet.pr_id)


@pytest.mark.parametrize("pr_id", ["../escape", "bad/name", "UPPER", ""])
def test_pr_ids_are_safe_path_components(pr_id):
    with pytest.raises(ValueError, match="PR id"):
        gitops.validate_pr_id(pr_id)


def test_a_second_pr_survives_returning_the_kb_to_main(tmp_path):
    """git cannot track an empty directory, so `.epistemic/packets/` exists only
    on branches that already hold one. Returning to main removes it again, and
    the next review used to run to completion and then die on its final write —
    losing the whole run's work at the last step.
    """
    root = tmp_path / "kb"
    gitops.init_kb(FIXTURE, root)
    _packet(root, "first")

    gitops._git(root, "checkout", "-q", "main")
    assert not (root / ".epistemic" / "packets").exists()

    second = _packet(root, "second")

    assert (root / ".epistemic" / "packets" / "second.json").is_file()
    assert gitops.load_branch_packet(root, "second")[0].pr_id == second.pr_id
