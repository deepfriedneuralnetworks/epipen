"""One tripping and one passing micro-fixture per deterministic check."""

import shutil
from pathlib import Path

import pytest

from epr import checks, kb
from epr.model import (BeforeAfter, ClaimDelta, CoverageContract, CoverageRule,
                       EvidenceDelta, SourceDelta)

FIXTURE = Path(__file__).parent.parent / "fixtures" / "attention-wiki"


@pytest.fixture()
def work_kb(tmp_path):
    root = tmp_path / "kb"
    shutil.copytree(FIXTURE, root)
    return root


def d_modify(claim_id="flash-attention-is-exact", **kw):
    return ClaimDelta(op="modify", claim_id=claim_id, rationale="test", **kw)


def by_name(results, name):
    return next(c for c in results if c.check == name)


# --- quote-verbatim ------------------------------------------------------------

def test_quote_verbatim_passes_on_real_quote(work_kb):
    delta = d_modify(evidence=[EvidenceDelta(
        op="add", source="arxiv:2205.14135", stance="supports",
        quote="Fast and Memory-Efficient Exact Attention with IO-Awareness")])
    kb.apply(work_kb, [delta], [])
    head = kb.load(work_kb)
    result = by_name(checks.check_quotes_verbatim(head, [delta], None), "quote-verbatim")
    assert result.status == "pass"


def test_quote_verbatim_fails_on_fabricated_quote(work_kb):
    delta = d_modify(evidence=[EvidenceDelta(
        op="add", source="arxiv:2205.14135", stance="supports",
        quote="FlashAttention guarantees a 10x speedup on all hardware")])
    kb.apply(work_kb, [delta], [])
    head = kb.load(work_kb)
    result = by_name(checks.check_quotes_verbatim(head, [delta], None), "quote-verbatim")
    assert result.status == "fail"


def test_quote_verbatim_survives_markup_and_wrapping(work_kb):
    # the source body says "exact softmax attention" wrapped in ** emphasis
    delta = d_modify(evidence=[EvidenceDelta(
        op="add", source="arxiv:2205.14135", stance="supports",
        quote="computes exact softmax attention")])
    kb.apply(work_kb, [delta], [])
    head = kb.load(work_kb)
    result = by_name(checks.check_quotes_verbatim(head, [delta], None), "quote-verbatim")
    assert result.status == "pass"


def test_quote_removal_is_bound_to_the_base_claim_not_the_source(work_kb):
    base = kb.load(work_kb)
    delta = d_modify(evidence=[EvidenceDelta(
        op="remove", source="arxiv:2307.08691", stance="supports",
        quote="exact attention with better parallelism and work partitioning")])
    kb.apply(work_kb, [delta], [])
    head = kb.load(work_kb)

    result = by_name(checks.check_quotes_verbatim(
        head, [delta], None, base=base), "quote-verbatim")

    assert result.status == "pass"  # cited source is absent; the edge really existed


def test_quote_removal_fails_when_the_base_edge_does_not_match(work_kb):
    base = kb.load(work_kb)
    delta = d_modify(evidence=[EvidenceDelta(
        op="remove", source="arxiv:2307.08691", stance="supports",
        quote="a quote that was never attached to the claim")])
    kb.apply(work_kb, [delta], [])
    head = kb.load(work_kb)

    result = by_name(checks.check_quotes_verbatim(
        head, [delta], None, base=base), "quote-verbatim")

    assert result.status == "fail"
    assert "base claim edge" in result.detail


# --- links-resolve ---------------------------------------------------------------

def test_links_resolve_tolerates_preexisting_debt(work_kb):
    # the fixture claim already cites arxiv:2307.08691, which has no source
    # record — inherited debt must be reported but never block the PR
    delta = d_modify()
    base = kb.load(work_kb)
    r = by_name(checks.check_links_resolve(base, base, [delta]), "links-resolve")
    assert r.status == "pass" and "pre-existing debt" in r.detail


def test_links_resolve_fails_on_introduced_dangling_source(work_kb):
    base = kb.load(work_kb)
    delta = d_modify(evidence=[EvidenceDelta(
        op="add", source="arxiv:0000.00000", stance="supports", quote="x")])
    kb.apply(work_kb, [delta], [])
    head = kb.load(work_kb)
    assert by_name(checks.check_links_resolve(head, base, [delta]), "links-resolve").status == "fail"


# --- status lints ----------------------------------------------------------------

def test_status_lint_fails_when_established_lacks_support(work_kb):
    delta = ClaimDelta(op="add", claim_id="test-unsupported",
                       statement=BeforeAfter(after="A brand new unsupported assertion."),
                       status=BeforeAfter(after="established"), rationale="test")
    kb.apply(work_kb, [delta], [])
    head = kb.load(work_kb)
    assert by_name(checks.check_status_lints(head, [delta]), "status-evidence-lint").status == "fail"


def test_status_lint_passes_on_supported_claim(work_kb):
    head = kb.load(work_kb)
    assert by_name(checks.check_status_lints(head, [d_modify()]), "status-evidence-lint").status == "pass"


# --- diff hygiene ------------------------------------------------------------------

def test_diff_hygiene_flags_undeclared_file():
    delta = d_modify()
    r = by_name(checks.check_diff_hygiene(
        ["claims/flash-attention-is-exact.md", "topics/efficiency/flash-attention.md"],
        [delta], []), "diff-hygiene")
    assert r.status == "fail" and "undeclared" in r.detail


def test_diff_hygiene_passes_when_exact():
    delta = d_modify()
    r = by_name(checks.check_diff_hygiene(
        ["claims/flash-attention-is-exact.md"], [delta], []), "diff-hygiene")
    assert r.status == "pass"


# --- coverage contract ---------------------------------------------------------------

CONTRACT = CoverageContract(rules=[CoverageRule(
    applies_to="status=established", min_supporting=2, min_reliability="peer-reviewed")])


def test_coverage_fails_on_single_weak_source(work_kb):
    delta = ClaimDelta(op="add", claim_id="test-weak",
                       statement=BeforeAfter(after="Attention cures headaches."),
                       status=BeforeAfter(after="established"),
                       evidence=[EvidenceDelta(op="add", source="arxiv:2205.14135",
                                               stance="supports", quote="exact attention")],
                       rationale="test")
    kb.apply(work_kb, [delta], [])
    head = kb.load(work_kb)
    assert by_name(checks.check_coverage(head, [delta], CONTRACT), "coverage-contract").status == "fail"


def test_coverage_passes_on_well_supported_claim(work_kb):
    head = kb.load(work_kb)
    r = by_name(checks.check_coverage(head, [d_modify()], CONTRACT), "coverage-contract")
    assert r.status == "pass"  # flash-attention-is-exact has 2 supporting peer-reviewed/preprint…


def test_every_reliability_value_used_in_the_corpus_is_ranked():
    """An unranked reliability silently scores 0 — as low as `anecdotal`.

    Two committed sources (an AHA scientific advisory, a CERN SPC review) carry
    `institutional` / `institutional-review`, which were previously missing from
    RELIABILITY_ORDER and therefore floored to `anecdotal` in coverage arithmetic.
    """
    root = Path(__file__).parent.parent
    used = {
        str(entity.front.get("reliability"))
        for fixture in sorted((root / "fixtures").glob("*/"))
        if (fixture / "sources").is_dir()
        for entity in kb.load(fixture).entities.values()
        if entity.kind == "source" and entity.front.get("reliability")
    }
    assert used
    assert used <= set(checks.RELIABILITY_ORDER), (
        f"unranked reliability value(s): {sorted(used - set(checks.RELIABILITY_ORDER))}"
    )


def test_institutional_tiers_rank_above_preprint_and_below_peer_reviewed():
    """The insertion point is what keeps committed coverage outcomes identical.

    Every coverage rule in this repo requires `peer-reviewed`. Ranking the
    institutional tiers below it means no previously failing check now passes.
    """
    rank = {name: index for index, name in enumerate(checks.RELIABILITY_ORDER)}
    assert rank["preprint"] < rank["institutional"] < rank["institutional-review"]
    assert rank["institutional-review"] < rank["peer-reviewed"]


# --- candidate generators --------------------------------------------------------------

def test_duplicate_candidates_catch_restatement(work_kb):
    delta = ClaimDelta(op="add", claim_id="test-dup",
                       statement=BeforeAfter(
                           after="FlashAttention computes exact softmax attention; it is an IO optimization, not an approximation."),
                       rationale="test")
    head = kb.load(work_kb)
    cands = checks.duplicate_candidates(head, [delta])
    assert any(c["duplicate_of"] == "flash-attention-is-exact" for c in cands)


def test_duplicate_candidates_quiet_on_novel_claim(work_kb):
    delta = ClaimDelta(op="add", claim_id="test-novel",
                       statement=BeforeAfter(after="Bananas ripen faster in paper bags."),
                       rationale="test")
    head = kb.load(work_kb)
    assert checks.duplicate_candidates(head, [delta]) == []


def test_stale_candidates_fan_out(work_kb):
    sd = SourceDelta(op="amend", source_id="arxiv:2205.14135",
                     reliability="preprint", note="Correction issued.")
    head = kb.load(work_kb)
    cands = checks.stale_candidates(head, [sd])
    assert any(c["claim_id"] == "flash-attention-is-exact" for c in cands)


def test_lineage_candidates_flag_same_team(work_kb):
    # FlashAttention and FlashAttention-2 cross-reference each other
    head = kb.load(work_kb)
    cands = checks.lineage_candidates(head, [d_modify()])
    assert any({"arxiv:2205.14135", "arxiv:2307.08691"} == {c["source_a"], c["source_b"]}
               for c in cands)


def test_qualifier_diff_detects_dropped_hedge():
    out = checks.qualifier_diff("Gives up to ~3x speedup", "Gives 3x speedup")
    assert "dropped:up" in out and "dropped:~" in out


def test_status_lint_rejects_a_status_outside_the_contract(work_kb):
    """The status vocabulary is recall, not judgment, so code owns it.

    A live challenge on kbs/attention proposed `contested` -> `provisional`.
    Nothing caught it: the packet validated, the lint passed, and only an
    unrelated duplicate-edge failure kept it from suggesting merge. Merging
    would have written a seventh status into the KB — one that every coverage
    rule keyed on `status=established` would then silently skip.
    """
    delta = ClaimDelta(
        op="modify", claim_id="flash-attention-is-exact",
        status=BeforeAfter(before="established", after="provisional"),
        rationale="test")
    kb.apply(work_kb, [delta], [])
    result = by_name(checks.check_status_lints(kb.load(work_kb), [delta]),
                     "status-evidence-lint")

    assert result.status == "fail"
    assert "provisional" in result.detail
    assert "established" in result.detail      # names the allowed vocabulary


def test_status_lint_still_passes_every_status_the_contract_defines(work_kb):
    for status in sorted(checks.CLAIM_STATUSES):
        delta = ClaimDelta(
            op="modify", claim_id="flash-attention-is-exact",
            status=BeforeAfter(before=None, after=status), rationale="test")
        kb.apply(work_kb, [delta], [])
        result = by_name(checks.check_status_lints(kb.load(work_kb), [delta]),
                         "status-evidence-lint")
        # `established` legitimately trips the separate supporting-evidence rule
        # only when support is absent; this fixture has it.
        assert "not one of" not in result.detail, status
