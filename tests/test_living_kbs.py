"""The living knowledge bases in `kbs/` satisfy the KB contract.

`fixtures/` holds pinned experiment inputs that can never change. `kbs/` holds
the knowledge that is allowed to grow. Growth is only worth anything if the
invariants still hold, so they are checked here rather than trusted.

Two provenance models, held to different standards on purpose:

* **Built** (`covid-origins`, `eggs`, `lhc-safety`) — this project retrieved each
  source and pinned its raw bytes. These get the strict treatment: every link
  resolves, every quote matches the bytes actually retrieved under the same
  normalization the hard check uses,
  every raw file has a sidecar whose hash matches, every declared identifier
  appears in its own document.
* **Adopted** (`attention`) — external prior art, written by other people and
  taken as it stands, with a pinned upstream commit instead of per-source
  retrieval. Holding it to the built standard would be dishonest: it ships no
  raw bytes, so most of its quotes cannot be verified, and it arrived with
  broken references. Those are measured here as *inherited debt* so that the
  number is public and any drift is caught — not asserted away.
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

BUILT = ("covid-origins", "eggs", "lhc-safety")
ADOPTED = ("attention",)
ALL_KBS = BUILT + ADOPTED


def load(name: str) -> kbmod.KB:
    return kbmod.load(KBS / name)


def receipt(name: str) -> dict:
    return json.loads((KBS / f"{name}.origin.json").read_text())


def dangling_refs(state: kbmod.KB) -> list[str]:
    # Topic stubs may legitimately lag, exactly as the deterministic link check
    # allows for a KB under review.
    return sorted(
        f"{entity.path} -> {kind}:{ref}"
        for entity in state.entities.values()
        for kind, ref in entity.links()
        if kind != "topic" and state.get(kind, ref) is None
    )


def test_the_living_set_is_what_we_say_it_is():
    on_disk = {path.name for path in KBS.glob("*") if (path / "claims").is_dir()}
    assert on_disk == set(ALL_KBS)
    # The brief is built on three cases; all three are covered by a KB this
    # project built and pinned itself.
    assert set(BUILT) == {"covid-origins", "eggs", "lhc-safety"}


@pytest.mark.parametrize("name", ALL_KBS)
def test_kb_parses(name):
    assert load(name).parse_failures == []


@pytest.mark.parametrize("name", ALL_KBS)
def test_sources_carry_an_explicit_url(name):
    """`url:<slug>` ids are a lossy derivative of the URL and can never be
    reversed, so the viewer needs the URL itself or the source is unlinkable."""
    state = load(name)
    missing = [
        entity.id for entity in state.entities.values()
        if entity.kind == "source" and not str(entity.front.get("url") or "").strip()
    ]
    assert missing == []


@pytest.mark.parametrize("name", ALL_KBS)
def test_a_living_kb_claims_no_governance_it_has_not_earned(name):
    root = KBS / name
    assert not (root / ".git").exists()
    assert not (root / ".epistemic").exists()
    assert not (root / "issues").exists()


@pytest.mark.parametrize("name", ALL_KBS)
def test_authorship_disclosure_is_present_and_honest(name):
    authorship = receipt(name)["knowledge_layer_authorship"]
    # None of this knowledge was produced by the review protocol, and saying so
    # is the whole point of the receipt.
    assert authorship["through_epistemic_pr_protocol"] is False
    assert str(
        authorship.get("disclosure") or authorship.get("reason") or ""
    ).strip()
    # No human ever decided anything here, and no receipt may imply one did.
    assert receipt(name)["counts"].get("human_decisions", 0) == 0


@pytest.mark.parametrize("name", ALL_KBS)
def test_origin_counts_reconcile_with_disk(name):
    root = KBS / name
    counts = receipt(name)["counts"]
    assert counts["claims"] == len(list((root / "claims").glob("*.md")))
    assert counts["source_records"] == len(list((root / "sources").glob("*.md")))
    assert counts["topics"] == len(list((root / "topics").rglob("*.md")))
    assert counts["raw_sources_with_provenance"] == len(
        list((root / "sources" / "raw").glob("*.provenance.json"))
    )


@pytest.mark.parametrize("name", ALL_KBS)
def test_start_here_tour_names_claims_that_exist(name):
    """The brief asks submissions to designate a representative slice."""
    tour = receipt(name)["start_here"]
    entry_points = tour if isinstance(tour, list) else tour["claims"]
    assert 2 <= len(entry_points) <= 4
    state = load(name)
    assert all(state.get("claim", claim_id) for claim_id in entry_points)


# --- the strict half: knowledge bases this project retrieved and pinned --------

@pytest.mark.parametrize("name", BUILT)
def test_built_kb_has_no_dangling_references(name):
    assert dangling_refs(load(name)) == []


@pytest.mark.parametrize("name", BUILT)
def test_built_kb_raw_sources_carry_a_matching_provenance_sidecar(name):
    raw_files = sorted((KBS / name / "sources" / "raw").glob("*.txt"))
    assert raw_files
    for raw in raw_files:
        sidecar = raw.with_suffix(".provenance.json")
        assert sidecar.is_file(), f"{raw.name} has no provenance sidecar"
        record = json.loads(sidecar.read_text())
        assert record["sha256"] == hashlib.sha256(raw.read_bytes()).hexdigest()
        for field in ("source_id", "ref", "retrieved_at"):
            assert str(record.get(field) or "").strip(), f"{raw.name}: empty {field}"


@pytest.mark.parametrize("name", BUILT)
def test_built_kb_quotes_are_verbatim_in_the_retrieved_bytes(name):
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


@pytest.mark.parametrize("name", BUILT)
def test_built_kb_identifiers_appear_in_their_own_retrieved_bytes(name):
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


# --- the adopted half: external prior art, and the debt it arrived with -------

@pytest.mark.parametrize("name", ADOPTED)
def test_adopted_kb_records_its_upstream_pin(name):
    upstream = receipt(name)["upstream"]
    assert upstream["source"].startswith("http")
    assert len(upstream["pinned_commit"]) == 40
    assert receipt(name)["kb_class"] == "adopted_external"
    assert receipt(name)["provenance_model"]["kind"] == "upstream_pin"


@pytest.mark.parametrize("name", ADOPTED)
def test_adopted_kb_inherited_debt_is_measured_and_disclosed(name):
    """Adopting a knowledge base written by strangers is the realistic case, and
    this is what it costs. The numbers are pinned so the debt cannot quietly
    grow, and so that any repair is visible as a reduction.
    """
    state = load(name)
    declared = receipt(name)["inherited_debt"]

    assert len(dangling_refs(state)) == declared["dangling_references"]

    unverifiable = 0
    checked = 0
    for entity in state.entities.values():
        if entity.kind != "claim":
            continue
        for edge in entity.front.get("evidence") or []:
            source_id, quote = edge.get("source"), edge.get("quote")
            if not source_id or not quote:
                continue
            checked += 1
            source = state.get("source", source_id)
            haystack = (source.body + " " + str(source.front)) if source else ""
            if _norm(str(quote)) not in _norm(haystack):
                unverifiable += 1

    assert checked == declared["evidence_quotes"]
    assert unverifiable == declared["quotes_not_verifiable_against_source_records"]
    # The whole point of the distinction: this KB ships no retrieved bytes, so
    # these quotes cannot be checked the way a built KB's can.
    assert receipt(name)["counts"]["raw_sources_with_provenance"] == 0


@pytest.mark.parametrize("name", ADOPTED)
def test_adopted_kb_single_source_established_tension_is_disclosed(name):
    """`epr init` writes a contract requiring two supporting sources for
    `established`. Most of this KB's claims arrived below that floor."""
    state = load(name)
    thin = [
        entity.id for entity in state.entities.values()
        if entity.kind == "claim" and entity.front.get("status") == "established"
        and len({
            edge.get("source") for edge in entity.front.get("evidence") or []
            if edge.get("stance") == "supports"
        }) < 2
    ]
    assert len(thin) == receipt(name)["inherited_debt"][
        "established_claims_below_the_default_contract"
    ]
