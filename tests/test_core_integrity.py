"""Regression tests for the packet's deterministic trust boundaries."""

import hashlib
import json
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
    CorpusSource,
    CoverageContract,
    CoverageRule,
    EvidenceDelta,
    Excerpt,
    HardCheck,
    Locator,
    LegacyPacketV1,
    ModelFinding,
    NoChange,
    OpenQuestion,
    Packet,
    RepoBinding,
    Scan,
    SourceDelta,
    Trigger,
)
from epr.runner import FakeRunner, RunnerResult

FIXTURE = Path(__file__).parent.parent / "fixtures" / "attention-wiki"
ROOT = Path(__file__).parent.parent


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


def _sample(*concerns: stages.FindingOut,
            requests: list[str] | None = None) -> stages.CheckPassOutput:
    flagged = {finding.family for finding in concerns}
    findings = list(concerns)
    findings.extend(stages.FindingOut(
        check="clean", family=family, target="packet", status="pass",
        severity="minor", allegation="clean")
        for family in stages.FAMILIES if family not in flagged)
    return stages.CheckPassOutput(
        findings=findings, requested_source_ids=requests or [])


def test_one_of_three_samples_does_not_become_a_role_raise():
    role_vote = pipeline._majority_role_findings([
        _sample(_finding()), _sample(), _sample()])

    assert not [finding for finding in role_vote if finding.status == "concern"]


def test_scattered_union_across_a_b_c_never_becomes_a_role_raise():
    scattered = [
        _finding().model_copy(update={"target": f"claim:{label}"})
        for label in ("a", "b", "c")
    ]
    role_vote = pipeline._majority_role_findings([
        _sample(scattered[0]), _sample(scattered[1]), _sample(scattered[2])])

    assert not [finding for finding in role_vote if finding.status == "concern"]


def test_five_sample_majority_is_three_not_two():
    two_of_five = pipeline._majority_role_findings([
        _sample(_finding()), _sample(_finding()), _sample(), _sample(), _sample()])
    three_of_five = pipeline._majority_role_findings([
        _sample(_finding()), _sample(_finding()), _sample(_finding()),
        _sample(), _sample()])

    assert not [finding for finding in two_of_five if finding.status == "concern"]
    assert len([finding for finding in three_of_five
                if finding.status == "concern"]) == 1


def test_two_of_three_samples_raise_but_one_role_cannot_promote():
    role_vote = pipeline._majority_role_findings([
        _sample(_finding()), _sample(_finding()), _sample()])
    concern = next(finding for finding in role_vote
                   if finding.status == "concern")
    grouped = pipeline._group_findings(
        [("general-reviewer", finding) for finding in role_vote])
    aggregate = next(finding for finding in grouped
                     if finding.status == "concern")
    proposal = stages.ProposeOutput(deltas=[ClaimDelta(
        op="add", claim_id="sampled-claim",
        statement=BeforeAfter(after="A sampled claim."), rationale="test")])

    assert concern.family == "evidence_fidelity"
    assert aggregate.corroboration.raised_by == ["general-reviewer"]
    assert pipeline.suggest_disposition(
        Checks(model=grouped), Adversary(), [], proposal) == "merge"


def test_cross_role_corroboration_uses_family_and_target_not_check_wording():
    first = _finding()
    second = first.model_copy(update={"check": "different-phrase"})
    grouped = pipeline._group_findings([
        ("general-reviewer", first), ("evidence-verifier", second)])

    concern = next(finding for finding in grouped if finding.status == "concern")
    assert concern.corroboration.raised_by == [
        "evidence-verifier", "general-reviewer"]


def test_two_roles_with_replicated_blocker_promote_request_changes():
    votes = []
    for role in ("general-reviewer", "evidence-verifier"):
        role_vote = pipeline._majority_role_findings([
            _sample(_finding()), _sample(_finding()), _sample()])
        votes.extend((role, finding) for finding in role_vote)
    grouped = pipeline._group_findings(votes)
    proposal = stages.ProposeOutput(deltas=[ClaimDelta(
        op="add", claim_id="replicated-claim",
        statement=BeforeAfter(after="A replicated claim."), rationale="test")])

    assert pipeline.suggest_disposition(
        Checks(model=grouped), Adversary(), [], proposal) == "request_changes"


def test_effort_tiers_define_the_full_role_by_sample_matrix():
    expected = {
        "focused": (1, 1, 0),
        "thorough": (3, 3, 1),
        "adversarial": (5, 5, 3),
    }
    for tier, (roles, samples, adversaries) in expected.items():
        effort = pipeline.EFFORT[tier]
        matrix = {(role, sample)
                  for role in stages.CHECK_ROLES[:effort.check_passes]
                  for sample in range(effort.check_samples)}
        assert (effort.check_passes, effort.check_samples,
                effort.adversary_passes) == (roles, samples, adversaries)
        assert len(matrix) == roles * samples


def _corpus_source(source_id: str, raw_text: str | None) -> CorpusSource:
    return CorpusSource(
        id=source_id, raw_available=raw_text is not None,
        raw_sha256=(hashlib.sha256(raw_text.encode()).hexdigest()
                    if raw_text is not None else None))


def test_source_requests_are_capped_restarted_once_and_fully_audited(tmp_path):
    initial = _sample(requests=["source:c", "missing", "source:a", "source:b"])
    rerun = _sample(requests=["source:c", "still-missing"])

    class RequestRunner:
        kind = "fake"

        def __init__(self):
            self.calls = []

        def run(self, stage, role, prompt, payload, schema, *, pass_index=0):
            self.calls.append(payload)
            output = rerun if payload.get("source_grant") else initial
            return RunnerResult(
                output=output.model_dump(mode="json"), model="fake",
                usage=None, attempts=2)

    runner = RequestRunner()
    ctx = pipeline.PRContext(
        work_kb=tmp_path, run_dir=tmp_path / "runs", pr_id="requests",
        title="Requests", trigger=Trigger(kind="question"),
        effort=pipeline.EFFORT["thorough"], base_commit="base")
    corpus = [
        _corpus_source("source:a", "A"),
        _corpus_source("source:b", "B"),
        _corpus_source("source:c", "C"),
    ]
    pipeline._run_requestable(
        ctx, runner, stage="check", role="general-reviewer", prompt="prompt",
        payload={
            "corpus_manifest": [item.model_dump(mode="json") for item in corpus],
            "granted_raw_source_texts": {},
        }, schema=stages.CheckPassOutput,
        sample_index=0, source_request_cap=2,
        corpus_manifest=corpus,
        available_raw_source_texts={
            "source:a": "A", "source:b": "B", "source:c": "C"})

    assert len(runner.calls) == 2
    assert runner.calls[1]["granted_raw_source_texts"] == {
        "source:a": "A", "source:b": "B"}
    assert runner.calls[1]["source_grant"]["grant_kind"] == "pinned-raw-text"
    grant = ctx.runs[1].payload["source_grant"]
    assert grant["granted_source_ids"] == ["source:a", "source:b"]
    assert grant["denied_source_ids"] == ["missing", "source:c"]
    assert grant["denied_source_reasons"] == {
        "missing": "unknown-source", "source:c": "cap-exceeded"}
    assert [run.phase for run in ctx.runs] == ["initial", "source-grant"]
    assert [run.sample_index for run in ctx.runs] == [0, 0]
    assert all(run.attempts == 2 and run.output_sha256 for run in ctx.runs)
    assert all(run.attempt_trace_status == "unavailable" for run in ctx.runs)
    assert all(run.payload_sha256 == pipeline._json_hash(run.payload)
               for run in ctx.runs)
    assert ctx.runs[0].normalized_output["requested_source_ids"] == [
        "source:c", "missing", "source:a", "source:b"]
    assert ctx.runs[1].normalized_output["requested_source_ids"] == [
        "source:c", "still-missing"]
    packet = _packet_from_runs(ctx, corpus)
    bad_grant = packet.model_dump(mode="json")
    grant_run = bad_grant["runs"][1]
    grant_run["payload"]["source_grant"]["granted_source_ids"] = ["source:c"]
    grant_run["payload_sha256"] = pipeline._json_hash(grant_run["payload"])
    with pytest.raises(ValidationError, match="derived grant"):
        Packet.model_validate(bad_grant)

    bad_shape = packet.model_dump(mode="json")
    grant_run = bad_shape["runs"][1]
    grant_run["payload"]["source_grant"]["extra"] = "unbound"
    grant_run["payload_sha256"] = pipeline._json_hash(grant_run["payload"])
    with pytest.raises(ValidationError, match="shape is not exact"):
        Packet.model_validate(bad_shape)

    bad_raw = packet.model_dump(mode="json")
    grant_run = bad_raw["runs"][1]
    grant_run["payload"]["granted_raw_source_texts"]["source:a"] = "tampered"
    grant_run["payload_sha256"] = pipeline._json_hash(grant_run["payload"])
    with pytest.raises(ValidationError, match="pinned manifest hash"):
        Packet.model_validate(bad_raw)

    changed_rerun = packet.model_dump(mode="json")
    grant_run = changed_rerun["runs"][1]
    grant_run["payload"]["unbound"] = True
    grant_run["payload_sha256"] = pipeline._json_hash(grant_run["payload"])
    with pytest.raises(ValidationError, match="outside the grant"):
        Packet.model_validate(changed_rerun)

    bad_manifest = packet.model_dump(mode="json")
    initial_run = bad_manifest["runs"][0]
    initial_run["payload"]["corpus_manifest"] = []
    initial_run["payload_sha256"] = pipeline._json_hash(initial_run["payload"])
    with pytest.raises(ValidationError, match="corpus manifest"):
        Packet.model_validate(bad_manifest)

    initial_grant = packet.model_dump(mode="json")
    initial_run = initial_grant["runs"][0]
    initial_run["payload"]["source_grant"] = {"round": 1}
    initial_run["payload_sha256"] = pipeline._json_hash(initial_run["payload"])
    with pytest.raises(ValidationError, match="initial sample run"):
        Packet.model_validate(initial_grant)


def test_invalid_or_zero_cap_request_is_denied_without_rerun(tmp_path):
    output = _sample(requests=["missing"])

    class Runner:
        kind = "fake"

        def __init__(self):
            self.calls = 0

        def run(self, *args, **kwargs):
            self.calls += 1
            return RunnerResult(output=output.model_dump(mode="json"),
                                model="fake", usage=None, attempts=1)

    runner = Runner()
    ctx = pipeline.PRContext(
        work_kb=tmp_path, run_dir=tmp_path, pr_id="denied", title="Denied",
        trigger=Trigger(kind="question"), effort=pipeline.EFFORT["focused"],
        base_commit="base")
    pipeline._run_requestable(
        ctx, runner, stage="check", role="general-reviewer", prompt="prompt",
        payload={}, schema=stages.CheckPassOutput, sample_index=0,
        source_request_cap=0,
        corpus_manifest=[_corpus_source("source:a", "A")],
        available_raw_source_texts={"source:a": "A"})

    assert runner.calls == 1
    assert ctx.runs[0].normalized_output["requested_source_ids"] == ["missing"]
    assert ctx.runs[0].phase == "initial"


def test_body_only_source_is_labeled_raw_unavailable_and_never_granted(tmp_path):
    output = _sample(requests=["source:raw", "source:body-only"])

    class Runner:
        kind = "fake"

        def __init__(self):
            self.calls = []

        def run(self, stage, role, prompt, payload, schema, *, pass_index=0):
            self.calls.append(payload)
            return RunnerResult(output=output.model_dump(mode="json"),
                                model="fake", usage=None, attempts=1)

    runner = Runner()
    ctx = pipeline.PRContext(
        work_kb=tmp_path, run_dir=tmp_path, pr_id="raw-only", title="Raw only",
        trigger=Trigger(kind="question"), effort=pipeline.EFFORT["thorough"],
        base_commit="base")
    pipeline._run_requestable(
        ctx, runner, stage="check", role="general-reviewer", prompt="prompt",
        payload={}, schema=stages.CheckPassOutput, sample_index=0,
        source_request_cap=2,
        corpus_manifest=[_corpus_source("source:raw", "literal raw"),
                         _corpus_source("source:body-only", None)],
        available_raw_source_texts={"source:raw": "literal raw"})

    assert runner.calls[1]["granted_raw_source_texts"] == {
        "source:raw": "literal raw"}
    assert "source:body-only" not in runner.calls[1]["granted_raw_source_texts"]
    assert ctx.runs[1].payload["source_grant"]["denied_source_reasons"] == {
        "source:body-only": "raw-unavailable"}


def test_malformed_or_duplicate_source_markdown_blocks_review(tmp_path):
    sources = tmp_path / "sources"
    sources.mkdir()
    (sources / "malformed.md").write_text("plain body without frontmatter\n")
    malformed = kb.load(tmp_path)
    assert malformed.parse_failures == ["sources/malformed.md"]
    with pytest.raises(ValueError, match="incomplete source corpus"):
        pipeline._require_complete_source_corpus(malformed)

    (sources / "malformed.md").write_text(
        "---\nid: source:duplicate\ntitle: First\n---\n\nFirst.\n")
    (sources / "second.md").write_text(
        "---\nid: source:duplicate\ntitle: Second\n---\n\nSecond.\n")
    duplicate = kb.load(tmp_path)
    assert len([entity for entity in duplicate.entities.values()
                if entity.kind == "source"]) == 1
    assert any("duplicate source id source:duplicate" in failure
               for failure in duplicate.parse_failures)
    with pytest.raises(ValueError, match="duplicate source id"):
        pipeline._require_complete_source_corpus(duplicate)


def test_adversary_source_request_preserves_initial_and_effective_outputs(tmp_path):
    initial = stages.AdversaryOutput(
        attacks=[Attack(target_delta="claim:x", kind="refute", argument="initial",
                        outcome="weakened")],
        requested_source_ids=["source:a"])
    rerun = stages.AdversaryOutput(
        attacks=[Attack(target_delta="claim:x", kind="refute", argument="rerun",
                        outcome="survived")])

    class Runner:
        kind = "fake"

        def run(self, stage, role, prompt, payload, schema, *, pass_index=0):
            output = rerun if payload.get("source_grant") else initial
            return RunnerResult(output=output.model_dump(mode="json"),
                                model="fake", usage=None, attempts=1)

    ctx = pipeline.PRContext(
        work_kb=tmp_path, run_dir=tmp_path, pr_id="adversary-request",
        title="Adversary request", trigger=Trigger(kind="question"),
        effort=pipeline.EFFORT["adversarial"], base_commit="base")
    pipeline._run_requestable(
        ctx, Runner(), stage="adversary", role="adversary-1", prompt="prompt",
        payload={}, schema=stages.AdversaryOutput, sample_index=0,
        source_request_cap=1,
        corpus_manifest=[_corpus_source("source:a", "raw A")],
        available_raw_source_texts={"source:a": "raw A"})

    assert len(ctx.runs) == 2
    assert ctx.runs[0].normalized_output["attacks"][0]["outcome"] == "weakened"
    assert ctx.runs[1].normalized_output["attacks"][0]["outcome"] == "survived"
    assert ctx.runs[-1].phase == "source-grant"
    assert not [attack for attack in ctx.runs[-1].normalized_output["attacks"]
                if attack["outcome"] in {"weakened", "refuted"}]


def _packet_from_runs(ctx: pipeline.PRContext,
                      corpus: list[CorpusSource] | None = None) -> Packet:
    effort = ctx.effort.model_copy(update={
        "check_passes": 1, "check_samples": 1, "adversary_passes": 0,
    })
    model_findings, adversary = pipeline.aggregate_outputs(
        ctx.runs, effort, False)
    return Packet(
        pr_id=ctx.pr_id, title=ctx.title, trigger=ctx.trigger,
        repo=RepoBinding(base_commit=ctx.base_commit, branch="epr/test"),
        effort=effort, runs=ctx.runs,
        scan=Scan(roots=["claim:x"], source_set=[], hop_limit=1,
                  candidate_limit=8),
        corpus_manifest=corpus or [],
        no_change=NoChange(reason="No change."),
        checks=Checks(model=model_findings), adversary=adversary,
        suggested_disposition="merge")


def test_packet_run_order_and_recomputed_payload_tamper_are_rejected(
        tmp_path):
    output = _sample()
    (tmp_path / "check-general-reviewer-0.json").write_text(
        json.dumps(output.model_dump(mode="json")))
    ctx = pipeline.PRContext(
        work_kb=tmp_path, run_dir=tmp_path, pr_id="audit-consistency",
        title="Audit consistency", trigger=Trigger(kind="question"),
        effort=pipeline.EFFORT["focused"], base_commit="base")
    pipeline._run_requestable(
        ctx, FakeRunner(tmp_path), stage="check", role="general-reviewer",
        prompt="prompt", payload={
            "stable": "input", "corpus_manifest": [],
            "granted_raw_source_texts": {}},
        schema=stages.CheckPassOutput, sample_index=0, source_request_cap=0,
        corpus_manifest=[], available_raw_source_texts={})
    packet = _packet_from_runs(ctx)
    assert packet.runs[0].attempt_trace_status == "complete"

    omitted = packet.model_dump(mode="json")
    omitted["runs"][0]["payload"] = None
    omitted["runs"][0]["payload_sha256"] = None
    with pytest.raises(ValidationError, match="sampled and auditable"):
        Packet.model_validate(omitted)

    unaudited = packet.model_dump(mode="json")
    extra = dict(unaudited["runs"][0])
    extra.update(sample_index=None, phase=None)
    unaudited["runs"].append(extra)
    with pytest.raises(ValidationError, match="sampled and auditable"):
        Packet.model_validate(unaudited)

    bad_order = packet.model_dump(mode="json")
    bad_order["runs"][0]["phase"] = "source-grant"
    with pytest.raises(ValidationError, match="one initial"):
        Packet.model_validate(bad_order)

    rehashed_payload = packet.model_dump(mode="json")
    run = rehashed_payload["runs"][0]
    run["payload"]["stable"] = "tampered"
    run["payload_sha256"] = pipeline._json_hash(run["payload"])
    with pytest.raises(ValidationError, match="attempt trace"):
        Packet.model_validate(rehashed_payload)

    rehashed_output = packet.model_dump(mode="json")
    run = rehashed_output["runs"][0]
    run["normalized_output"]["requested_source_ids"] = ["tampered"]
    run["output_sha256"] = hashlib.sha256(json.dumps(
        run["normalized_output"], ensure_ascii=False, sort_keys=True,
        separators=(",", ":")).encode()).hexdigest()
    with pytest.raises(ValidationError, match="bind normalized output"):
        Packet.model_validate(rehashed_output)


def test_v2_recomputes_model_adversary_and_disposition_aggregates(tmp_path):
    output = _sample()
    (tmp_path / "check-general-reviewer-0.json").write_text(
        json.dumps(output.model_dump(mode="json")))
    ctx = pipeline.PRContext(
        work_kb=tmp_path, run_dir=tmp_path, pr_id="aggregate-consistency",
        title="Aggregate consistency", trigger=Trigger(kind="question"),
        effort=pipeline.EFFORT["focused"], base_commit="base")
    pipeline._run_requestable(
        ctx, FakeRunner(tmp_path), stage="check", role="general-reviewer",
        prompt="prompt", payload={"corpus_manifest": [],
                                    "granted_raw_source_texts": {}},
        schema=stages.CheckPassOutput, sample_index=0, source_request_cap=0,
        corpus_manifest=[], available_raw_source_texts={})
    packet = _packet_from_runs(ctx)

    clean = packet.artifact_dict()
    clean["checks"]["model"][0]["allegation"] = "tampered aggregate"
    with pytest.raises(ValidationError, match="model findings"):
        Packet.model_validate(clean)

    disposition = packet.artifact_dict()
    disposition["suggested_disposition"] = "request_changes"
    with pytest.raises(ValidationError, match="suggested disposition"):
        Packet.model_validate(disposition)

    attacked = packet.artifact_dict()
    attacked["adversary"]["strongest_alternative"] = "tampered"
    with pytest.raises(ValidationError, match="packet adversary"):
        Packet.model_validate(attacked)


def test_new_schema_defaults_preserve_a_frozen_live_packet_hash():
    summary = json.loads(
        (ROOT / "demo/live/clean-control/summary.json").read_text())
    observation = summary["observations"][0]
    packet = LegacyPacketV1.model_validate_json(
        (ROOT / "demo" / observation["packet"]).read_text())

    assert packet.sha256() == observation["packet_sha256"]


def test_corroboration_counts_each_role_once_and_dissent_is_unique():
    concern = _finding()
    clean = _finding(status="pass", severity="minor")
    grouped = pipeline._group_findings([
        ("general-reviewer", concern),
        ("general-reviewer", concern),
        ("evidence-verifier", concern),
        ("ripple-hunter", clean),
        ("ripple-hunter", clean),
    ])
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
