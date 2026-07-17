"""Negative tests for the anti-over-blocking disposition ladder."""

import shutil
from pathlib import Path

from epr import checks, kb, pipeline, stages
from epr.model import (Adversary, BeforeAfter, Checks, ClaimDelta,
                       Corroboration, CoverageContract, CoverageRule,
                       EvidenceDelta, ModelFinding)


FIXTURE = Path(__file__).parent.parent / "fixtures" / "attention-wiki"


def _proposal():
    return stages.ProposeOutput(deltas=[ClaimDelta(
        op="add", claim_id="bounded-change",
        statement=BeforeAfter(after="A bounded new claim."), rationale="test")])


def _finding(status="concern", severity="blocking", raises=1):
    return ModelFinding(
        check="scope", family="scope_preservation", target="claim:bounded-change",
        status=status, severity=severity, allegation="possible overstatement",
        corroboration=Corroboration(
            raised_by=[f"reviewer-{index}" for index in range(raises)]))


def test_single_blocker_and_insufficient_findings_do_not_promote():
    assert pipeline.suggest_disposition(
        Checks(model=[_finding(raises=1)]), Adversary(), [], _proposal()) == "merge"
    assert pipeline.suggest_disposition(
        Checks(model=[_finding(status="insufficient", raises=3)]),
        Adversary(), [], _proposal()) == "merge"


def test_corroborated_material_finding_promotes_only_to_narrow():
    assert pipeline.suggest_disposition(
        Checks(model=[_finding(severity="material", raises=2)]),
        Adversary(), [], _proposal()) == "narrow"


def test_minimum_reliability_fails_even_with_enough_sources(tmp_path):
    root = tmp_path / "kb"
    shutil.copytree(FIXTURE, root)
    sources = ["arxiv:1911.02150", "arxiv:2006.04768"]
    delta = ClaimDelta(
        op="add", claim_id="two-weak-sources",
        statement=BeforeAfter(after="Two preprints establish this claim."),
        status=BeforeAfter(after="established"),
        evidence=[EvidenceDelta(
            op="add", source=source, stance="supports", quote="test")
            for source in sources], rationale="test")
    kb.apply_claim_delta(root, delta)
    contract = CoverageContract(rules=[CoverageRule(
        applies_to="status=established", min_supporting=2,
        min_reliability="peer-reviewed")])

    result = checks.check_coverage(kb.load(root), [delta], contract)[0]
    assert result.status == "fail"
    assert "needs a source ≥peer-reviewed" in result.detail
