"""A decision must sign and merge the exact branch-tip packet."""

import datetime as dt
import json
from pathlib import Path

import pytest

from epr import gitops, pipeline, stages
from epr.model import Checks, DecisionRecord, NoChange, Packet, RunRecord, SampleAudit


FIXTURE = Path(__file__).parent.parent / "fixtures" / "attention-wiki"


def _packet(root: Path, pr_id: str) -> Packet:
    base = gitops.start_pr(root, pr_id)
    effort = pipeline.EFFORT["focused"]
    output = stages.CheckPassOutput(findings=[{
        "check": "clean", "family": family, "target": "packet",
        "status": "pass", "severity": "minor",
        "allegation": "No grounded concern.",
    } for family in stages.FAMILIES]).model_dump(mode="json")
    run = RunRecord(
        stage="check", role=stages.CHECK_ROLES[0], runner="fake", model="fixture",
        prompt_version="deadbeef", sample_index=0, phase="initial",
        output_sha256=pipeline._json_hash(output), normalized_output=output)
    payload = {"corpus_manifest": [], "granted_raw_source_texts": {}}
    audit = SampleAudit(
        stage="check", role=stages.CHECK_ROLES[0], sample_index=0,
        input_sha256="0" * 64, initial_run_index=0,
        phases=[{
            "phase": "initial", "run_index": 0, "payload": payload,
            "payload_sha256": pipeline._json_hash(payload),
        }])
    model_findings, adversary = pipeline.aggregate_outputs(
        [run], [audit], effort, False)
    no_change = NoChange(reason="Nothing to change.")
    checks = Checks(model=model_findings)
    proposal = stages.ProposeOutput(no_change=no_change)
    packet = Packet(
        pr_id=pr_id, title="Bound decision", trigger={"kind": "question"},
        repo={"base_commit": base, "branch": f"epr/{pr_id}"}, effort=effort,
        runs=[run], scan={"roots": [], "source_set": [], "hop_limit": 1,
                          "candidate_limit": 8}, sample_audit=[audit],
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
