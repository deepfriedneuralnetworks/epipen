"""The living knowledge bases in `kbs/` satisfy the KB contract.

`fixtures/` holds pinned experiment inputs that can never change. `kbs/` holds
the knowledge that is allowed to grow — one per case in the brief. Growth is
only worth anything if the same invariants still hold, so they are checked here
rather than trusted: links resolve, every quote is byte-verbatim against the
bytes that were actually retrieved, every raw file carries a provenance sidecar
whose hash matches, declared identifiers really appear in the retrieved bytes,
and the origin receipt's counts reconcile with what is on disk.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from epr import kb as kbmod
from epr.checks import _norm


ROOT = Path(__file__).parent.parent
KBS = ROOT / "kbs"
LIVING = sorted(path.name for path in KBS.glob("*") if (path / "claims").is_dir())


def load(name: str) -> kbmod.KB:
    return kbmod.load(KBS / name)


def test_every_brief_case_has_a_living_kb():
    """The brief is built on three cases; all three are covered."""
    assert set(LIVING) == {"covid-origins", "eggs", "lhc-safety"}


@pytest.mark.parametrize("name", LIVING)
def test_kb_parses_and_every_link_resolves(name):
    state = load(name)
    assert state.parse_failures == []
    dangling = [
        f"{entity.path} -> {kind}:{ref}"
        for entity in state.entities.values()
        for kind, ref in entity.links()
        # Topic stubs may legitimately lag, exactly as the deterministic
        # link check allows for a KB under review.
        if kind != "topic" and state.get(kind, ref) is None
    ]
    assert dangling == []


@pytest.mark.parametrize("name", LIVING)
def test_raw_sources_carry_a_matching_provenance_sidecar(name):
    raw_dir = KBS / name / "sources" / "raw"
    raw_files = sorted(raw_dir.glob("*.txt"))
    assert raw_files
    for raw in raw_files:
        sidecar = raw.with_suffix(".provenance.json")
        assert sidecar.is_file(), f"{raw.name} has no provenance sidecar"
        record = json.loads(sidecar.read_text())
        assert record["sha256"] == hashlib.sha256(raw.read_bytes()).hexdigest()
        for field in ("source_id", "ref", "retrieved_at"):
            assert str(record.get(field) or "").strip(), f"{raw.name}: empty {field}"


@pytest.mark.parametrize("name", LIVING)
def test_every_evidence_quote_is_verbatim_in_the_retrieved_bytes(name):
    state = load(name)
    root = KBS / name
    misses = []
    checked = 0
    for entity in state.entities.values():
        if entity.kind != "claim":
            continue
        for edge in entity.front.get("evidence") or []:
            source_id, quote = edge.get("source"), edge.get("quote")
            if not source_id or not quote:
                continue
            checked += 1
            raw = root / "sources" / "raw" / (
                f"{kbmod.sanitize_source_id(str(source_id))}.txt"
            )
            assert raw.is_file(), f"{entity.id} cites un-ingested {source_id}"
            if _norm(str(quote)) not in _norm(raw.read_text()):
                misses.append(f"{entity.id} <- {source_id}")
    assert checked
    assert misses == []


@pytest.mark.parametrize("name", LIVING)
def test_declared_identifiers_appear_in_their_own_retrieved_bytes(name):
    """A doi/pmid/pmcid that is not in the document is an unbound assertion."""
    state = load(name)
    root = KBS / name
    unbound = []
    for entity in state.entities.values():
        if entity.kind != "source":
            continue
        raw = root / "sources" / "raw" / (
            f"{kbmod.sanitize_source_id(entity.id)}.txt"
        )
        if not raw.is_file():
            continue
        body = raw.read_text().lower()
        for field in ("doi", "pmid", "pmcid"):
            value = str(entity.front.get(field) or "").strip().lower()
            if value and value not in body:
                unbound.append(f"{entity.id}: {field}={value}")
    assert unbound == []


@pytest.mark.parametrize("name", LIVING)
def test_sources_carry_an_explicit_url(name):
    """`url:<slug>` ids are a lossy derivative of the URL and can never be
    reversed, so the viewer needs the URL itself or the source is unlinkable."""
    state = load(name)
    missing = [
        entity.id for entity in state.entities.values()
        if entity.kind == "source" and not str(entity.front.get("url") or "").strip()
    ]
    assert missing == []


@pytest.mark.parametrize("name", LIVING)
def test_origin_receipt_is_honest_and_reconciles_with_disk(name):
    receipt = json.loads((KBS / f"{name}.origin.json").read_text())
    authorship = receipt["knowledge_layer_authorship"]

    # None of this knowledge was produced by the review protocol, and saying so
    # is the whole point of the receipt.
    assert authorship["through_epistemic_pr_protocol"] is False
    assert str(authorship.get("disclosure") or authorship.get("reason") or "").strip()

    root = KBS / name
    counts = receipt["counts"]
    assert counts["claims"] == len(list((root / "claims").glob("*.md")))
    assert counts["source_records"] == len(list((root / "sources").glob("*.md")))
    assert counts["topics"] == len(list((root / "topics").rglob("*.md")))
    assert counts["raw_sources_with_provenance"] == len(
        list((root / "sources" / "raw").glob("*.provenance.json"))
    )
    assert counts["ingested_sources"] + counts["skipped_sources"] == (
        counts["discovered_sources"]
    )
    # No human ever decided anything here, and the receipt must not imply one did.
    assert counts.get("human_decisions", 0) == 0


@pytest.mark.parametrize("name", LIVING)
def test_a_living_kb_claims_no_governance_it_has_not_earned(name):
    root = KBS / name
    assert not (root / ".git").exists()
    assert not (root / ".epistemic").exists()
    assert not (root / "issues").exists()


@pytest.mark.parametrize("name", LIVING)
def test_start_here_tour_names_claims_that_exist(name):
    """The brief asks submissions to designate a representative slice."""
    receipt = json.loads((KBS / f"{name}.origin.json").read_text())
    tour = receipt["start_here"]
    entry_points = tour if isinstance(tour, list) else tour["claims"]
    assert 2 <= len(entry_points) <= 4
    state = load(name)
    assert all(state.get("claim", claim_id) for claim_id in entry_points)
