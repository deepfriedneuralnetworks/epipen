"""Regression tests for the packet's deterministic trust boundaries."""

import shutil
from pathlib import Path

import pytest
from pydantic import ValidationError

from epr import checks, ingest, kb, pipeline, stages
from epr.model import (
    Adversary,
    Attack,
    BeforeAfter,
    Checks,
    ClaimDelta,
    Corroboration,
    CoverageContract,
    CoverageRule,
    EvidenceDelta,
    Excerpt,
    HardCheck,
    Locator,
    ModelFinding,
    NoChange,
    OpenQuestion,
    SourceDelta,
    Trigger,
)
from epr.runner import RunnerResult

FIXTURE = Path(__file__).parent.parent / "fixtures" / "attention-wiki"


@pytest.fixture()
def work_kb(tmp_path):
    root = tmp_path / "kb"
    shutil.copytree(FIXTURE, root)
    return root


def test_neighborhood_is_sorted_unique_and_cycle_bounded():
    a = kb.Entity("claim", "a", "claims/a.md", {"related": ["b"]}, "")
    b = kb.Entity("claim", "b", "claims/b.md", {"related": ["a"]}, "")
    state = kb.KB(Path("."), {("claim", "a"): a, ("claim", "b"): b})

    explicit, candidates, truncated = kb.neighborhood(
        state, state, [("claim", "a")], hop_limit=20, candidate_limit=8)

    assert [(n.hops, n.target, n.relationship) for n in explicit] == [
        (1, "claim:b", "cites")]
    assert candidates == [] and truncated == 0


def test_fixture_neighborhood_has_stable_sort_order():
    state = kb.load(FIXTURE)
    first = kb.neighborhood(
        state, state, [("claim", "flash-attention-is-exact")], 2, 32)
    second = kb.neighborhood(
        state, state, [("claim", "flash-attention-is-exact")], 2, 32)
    explicit = [(n.hops, n.target, n.relationship) for n in first[0]]
    assert explicit == sorted(explicit)
    assert len({n.target for n in first[0]}) == len(first[0])
    assert first == second


@pytest.mark.parametrize(
    ("ref", "source_id", "requested"),
    [
        ("https://arxiv.org/abs/0806.3381v2", "arxiv:0806.3381", "0806.3381v2"),
        ("arxiv:hep-ph/9910333v3", "arxiv:hep-ph/9910333", "hep-ph/9910333v3"),
    ],
)
def test_arxiv_ingest_accepts_pinned_and_legacy_ids(
        monkeypatch, ref, source_id, requested):
    seen = []
    monkeypatch.setattr(
        ingest, "_fetch",
        lambda url: seen.append(url) or (
            "<feed><title>feed</title><entry><title>Paper</title>"
            "<summary>Exact abstract text.</summary></entry></feed>"))

    result = ingest.ingest(ref, "2026-07-17")

    assert result.source_id == source_id
    assert result.raw_text == "Paper\n\nExact abstract text."
    assert seen == [f"https://export.arxiv.org/api/query?id_list={requested}"]


def test_stage_contracts_reject_unknown_enum_values():
    with pytest.raises(ValidationError):
        stages.ImpactJudgment(
            target="claim:x", affected="maybe", rationale="?", confidence="high")
    with pytest.raises(ValidationError):
        stages.SuggestedEdge(target="claim:x", rationale="?", confidence="certain")
    with pytest.raises(ValidationError):
        stages.FindingOut(
            check="scope", family="scope_preservation", target="claim:x",
            status="warning", severity="minor")
    with pytest.raises(ValidationError):
        stages.FindingOut(
            check="scope", family="made_up", target="claim:x",
            status="pass", severity="minor")


def test_evidence_and_grounding_quotes_must_be_nonblank():
    with pytest.raises(ValidationError):
        EvidenceDelta(
            op="add", source="arxiv:2205.14135", stance="supports", quote="  \n")
    with pytest.raises(ValidationError):
        Excerpt(
            source_id="arxiv:2205.14135", quote="\t",
            locator=Locator(file="sources/arxiv-2205.14135.md"),
            why_relevant="test")


def _excerpt(quote: str, file: str = "sources/arxiv-2205.14135.md") -> Excerpt:
    return Excerpt(
        source_id="arxiv:2205.14135", quote=quote,
        locator=Locator(file=file), why_relevant="test")


def test_grounding_quote_and_source_locator_are_both_verified(work_kb):
    state = kb.load(work_kb)
    real = "computes exact softmax attention"
    assert checks.check_quotes_verbatim(
        state, [], None, [_excerpt(real)])[0].status == "pass"

    fabricated = checks.check_quotes_verbatim(
        state, [], None, [_excerpt("guarantees ten times faster everywhere")])[0]
    assert fabricated.status == "fail" and "grounding" in fabricated.detail

    misbound = checks.check_quotes_verbatim(
        state, [], None, [_excerpt(real, "sources/arxiv-1706.03762.md")])[0]
    assert misbound.status == "fail" and "locator/source mismatch" in misbound.detail

    same_name_elsewhere = checks.check_quotes_verbatim(
        state, [], None, [_excerpt(real, "elsewhere/arxiv-2205.14135.md")])[0]
    assert same_name_elsewhere.status == "fail"


def test_raw_source_bytes_take_precedence_over_model_authored_record(work_kb):
    raw = work_kb / "sources" / "raw"
    raw.mkdir()
    (raw / "arxiv-2205.14135.txt").write_text("The actual ingested source bytes.")
    state = kb.load(work_kb)
    result = checks.check_quotes_verbatim(
        state, [], raw, [_excerpt("computes exact softmax attention")])[0]
    assert result.status == "fail"


def test_modify_befores_are_hydrated_and_false_befores_rejected():
    state = kb.load(FIXTURE)
    current = state.get("claim", "flash-attention-is-exact")
    delta = ClaimDelta(
        op="modify", claim_id="flash-attention-is-exact",
        statement=BeforeAfter(after="A carefully revised statement."),
        rationale="test")

    hydrated = kb.hydrate_claim_befores(state, [delta])[0]
    assert hydrated.statement.before == current.front["statement"]
    assert hydrated.status.before == current.front["status"]

    lying = delta.model_copy(update={
        "statement": BeforeAfter(before="An invented base statement.",
                                 after="A carefully revised statement.")})
    with pytest.raises(ValueError, match="stale statement.before"):
        kb.hydrate_claim_befores(state, [lying])

    with pytest.raises(ValidationError, match="add cannot have"):
        ClaimDelta(
            op="add", claim_id="false-history",
            statement=BeforeAfter(before="This never existed.", after="A new claim."),
            rationale="test")


def test_added_claim_keeps_empty_before_and_topic_seeds_impact(work_kb):
    base = kb.load(work_kb)
    delta = ClaimDelta(
        op="add", claim_id="attention-explanation-test",
        statement=BeforeAfter(after="Attention explanations are contested."),
        topic="interpretability/attention-as-explanation-debate",
        rationale="test")
    hydrated = kb.hydrate_claim_befores(base, [delta])[0]
    assert hydrated.statement.before is None

    kb.apply(work_kb, [hydrated], [])
    head = kb.load(work_kb)
    assert head.get("claim", delta.claim_id).front["topic"] == delta.topic
    explicit, _, _ = kb.neighborhood(
        base, head, [("claim", delta.claim_id)], hop_limit=1, candidate_limit=8)
    assert any(n.target == f"topic:{delta.topic}" for n in explicit)


def test_claim_ids_cannot_escape_the_kb(work_kb, tmp_path):
    with pytest.raises(ValidationError, match="claim_id"):
        ClaimDelta(
            op="add", claim_id="../../outside",
            statement=BeforeAfter(after="Unsafe."), rationale="test")

    safe = ClaimDelta(
        op="add", claim_id="safe-claim",
        statement=BeforeAfter(after="Safe."), rationale="test")
    bypassed = safe.model_copy(update={"claim_id": "../../outside"})
    outside = tmp_path / "outside.md"
    with pytest.raises(ValueError, match="unsafe KB path"):
        kb.apply(work_kb, [bypassed], [])
    assert not outside.exists()


@pytest.mark.parametrize(("source_id", "expected"), [
    ("arxiv:9999.99999", "preprint"),
    ("url:anonymous-input", "anecdotal"),
])
def test_source_default_reliability_is_conservative(work_kb, source_id, expected):
    kb.apply_source_delta(
        work_kb, SourceDelta(op="add", source_id=source_id, summary="Source text."))
    assert kb.load(work_kb).get("source", source_id).front["reliability"] == expected


def test_run_propose_hydrates_packet_delta_before_applying(
        work_kb, tmp_path, monkeypatch):
    (work_kb / "coverage.yaml").write_text("{}\n")
    original = kb.load(work_kb).get("claim", "flash-attention-is-exact")
    proposed = stages.ProposeOutput(deltas=[ClaimDelta(
        op="modify", claim_id="flash-attention-is-exact",
        statement=BeforeAfter(after="FlashAttention remains exact."),
        rationale="A smaller wording change.")])

    class StubRunner:
        kind = "fake"

        def run(self, *args, **kwargs):
            return RunnerResult(
                output=proposed.model_dump(mode="json"), model="fake",
                usage=None, attempts=1)

    monkeypatch.setattr(pipeline.gitops, "commit_all", lambda *args: "commit")
    ctx = pipeline.PRContext(
        work_kb=work_kb, run_dir=tmp_path / "runs", pr_id="hydrate",
        title="Hydrate", trigger=Trigger(kind="correction"),
        effort=pipeline.EFFORT["focused"], base_commit="base")
    output = pipeline.run_propose(
        ctx, StubRunner(), targets=[("claim", "flash-attention-is-exact")])

    assert output.deltas[0].statement.before == original.front["statement"]
    assert output.deltas[0].status.before == original.front["status"]
    assert kb.load(work_kb).get(
        "claim", "flash-attention-is-exact").front["statement"] == \
        "FlashAttention remains exact."


def _finding(status="concern", severity="blocking") -> stages.FindingOut:
    return stages.FindingOut(
        check="overstatement", family="evidence_fidelity", target="claim:x",
        status=status, severity=severity, allegation="The claim outruns the quote.")


def test_corroboration_counts_each_role_once_and_dissent_is_unique():
    concern = _finding()
    clean = _finding(status="pass", severity="minor")
    grouped = pipeline._group_findings([
        ("general-reviewer", concern),
        ("general-reviewer", concern),
        ("evidence-verifier", concern),
        ("ripple-hunter", clean),
        ("ripple-hunter", clean),
    ], n_passes=3)
    finding = next(f for f in grouped if f.status == "concern")
    assert finding.corroboration.raised_by == [
        "evidence-verifier", "general-reviewer"]
    assert finding.corroboration.dissent == ["ripple-hunter"]


def _attack(outcome: str, raised_by: int = 1) -> Attack:
    return Attack(
        target_delta="claim:x", kind="refute", argument=f"argument: {outcome}",
        outcome=outcome, raised_by=raised_by)


def test_adversary_ignores_model_counts_and_counts_matching_passes_only():
    grouped = pipeline._dedupe_attacks([
        ("adversary-1", _attack("refuted", raised_by=99)),
        ("adversary-1", _attack("refuted", raised_by=42)),
        ("adversary-2", _attack("survived", raised_by=99)),
    ])
    assert grouped[0].outcome == "refuted"
    assert grouped[0].raised_by == 1

    corroborated = pipeline._dedupe_attacks([
        ("adversary-1", _attack("refuted", raised_by=99)),
        ("adversary-2", _attack("refuted", raised_by=99)),
    ])
    assert corroborated[0].raised_by == 2


def _no_change(*, unresolved: bool = False) -> stages.ProposeOutput:
    return stages.ProposeOutput(
        no_change=NoChange(reason="The concern is not substantiated."),
        open_questions=([OpenQuestion(question="What would settle this?",
                                      would_resolve="A direct experiment.")]
                        if unresolved else []))


def test_disposition_orders_integrity_then_no_change_resolution():
    assert pipeline.suggest_disposition(
        Checks(), Adversary(), [], _no_change()) == "merge"
    assert pipeline.suggest_disposition(
        Checks(), Adversary(), [], _no_change(unresolved=True)) == "open_issue"

    hard_failure = Checks(hard=[HardCheck(
        check="quote-verbatim", family="evidence_fidelity", status="fail")])
    assert pipeline.suggest_disposition(
        hard_failure, Adversary(), [], _no_change(unresolved=True)) == "request_changes"

    corroborated = Checks(model=[ModelFinding(
        check="overstatement", family="evidence_fidelity", target="claim:x",
        status="concern", severity="blocking", allegation="unsupported",
        corroboration=Corroboration(raised_by=["one", "two"]))])
    assert pipeline.suggest_disposition(
        corroborated, Adversary(), [], _no_change()) == "request_changes"


def test_open_questions_on_a_real_change_remain_visible_but_do_not_block():
    proposal = stages.ProposeOutput(
        deltas=[ClaimDelta(
            op="add", claim_id="contested-change",
            statement=BeforeAfter(after="A deliberately contested claim."),
            rationale="The evidence supports recording the disagreement.")],
        open_questions=[OpenQuestion(
            question="Which follow-up settles the remaining disagreement?",
            would_resolve="A preregistered replication.")])
    assert pipeline.suggest_disposition(
        Checks(), Adversary(), [], proposal) == "merge"


def test_coverage_rejects_duplicate_edges_and_counts_distinct_sources(work_kb):
    delta = ClaimDelta(
        op="add", claim_id="duplicate-support",
        statement=BeforeAfter(after="Duplicate support is not independent."),
        status=BeforeAfter(after="established"),
        evidence=[EvidenceDelta(
            op="add", source="arxiv:2205.14135", stance="supports",
            quote="exact softmax attention") for _ in range(2)],
        rationale="test")
    kb.apply(work_kb, [delta], [])
    contract = CoverageContract(rules=[CoverageRule(
        applies_to="status=established", min_supporting=2,
        min_reliability="peer-reviewed")])

    result = checks.check_coverage(kb.load(work_kb), [delta], contract)[0]
    assert result.status == "fail"
    assert "duplicate evidence edge" in result.detail
    assert "has 1" in result.detail
