"""A decision must sign and merge the exact branch-tip packet."""

import datetime as dt
from pathlib import Path

import pytest

from epr import gitops
from epr.model import DecisionRecord, Effort, NoChange, Packet, RepoBinding, Scan, Trigger


FIXTURE = Path(__file__).parent.parent / "fixtures" / "attention-wiki"


def _packet(root: Path, pr_id: str) -> Packet:
    base = gitops.start_pr(root, pr_id)
    packet = Packet(
        pr_id=pr_id, title="Bound decision", trigger=Trigger(kind="question"),
        repo=RepoBinding(base_commit=base, branch=f"epr/{pr_id}"),
        effort=Effort(tier="focused", check_passes=1, adversary_passes=0,
                      hop_limit=1, candidate_limit=8),
        scan=Scan(roots=[], source_set=[], hop_limit=1, candidate_limit=8),
        no_change=NoChange(reason="Nothing to change."),
        suggested_disposition="merge",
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


@pytest.mark.parametrize("pr_id", ["../escape", "bad/name", "UPPER", ""])
def test_pr_ids_are_safe_path_components(pr_id):
    with pytest.raises(ValueError, match="PR id"):
        gitops.validate_pr_id(pr_id)
