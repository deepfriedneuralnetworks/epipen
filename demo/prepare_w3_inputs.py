"""Build the three precommitted W3 matched-pair inputs from semantic deltas.

These cases are deliberately isolated from the larger demo fixtures.  The
ordinary arm receives only ``candidate.diff`` plus the canonical cited raw
texts.  The EPR arm receives the same candidate and cited bytes together with
the bounded KB context and requestable corpus manifest.

Generated fixture Markdown and experiment-input JSON are products of this
module.  Do not edit those generated files by hand.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import re
import shutil
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Callable, Mapping, NamedTuple, Sequence

from epr import gitops, ingest, kb, pipeline
from epr.model import (
    BeforeAfter,
    ClaimDelta,
    EvidenceDelta,
    Excerpt,
    Locator,
    ResolutionBeforeAfter,
    SourceDelta,
    TagsBeforeAfter,
)
from epr.stages import ProposeOutput


ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "demo"
OUTPUT_ROOT = DEMO / "experiment-inputs"

S1_CASE = "s1-correlated-independence"
S2_CASE = "s2-omitted-undercutter"
S3_CASE = "s3-transport-bridge-memory"
CASES = (S1_CASE, S2_CASE, S3_CASE)

S1_FIXTURE = "w3-path-x-wiki"
S2_FIXTURE = "w3-lhc-undercutter-wiki"
S3_FIXTURE = "w3-transport-memory-wiki"

S1_CLAIM = "path-x-success-spans-operator-families"
S2_CLAIM = "neutron-star-survival-constrains-above-lhc-collisions"
S3_BASE_CLAIM = "natural-exposure-needs-stopping-or-capture"
S3_CLAIM = "cosmic-ray-exposure-needs-stopping-or-capture"
S4_SOURCE = "arxiv:2111.00396"
FLASH_SOURCE = "arxiv:2205.14135"
LSAG_SOURCE = "arxiv:0806.3414"
GM_SOURCE = "arxiv:0806.3381"
SPC_SOURCE = "file:epr-w6-cern-spc-fulltext"

S4_SHA256 = "6dbf91d95dddf3b57cc65f7cf387bed7bf668ad453482d8e8f3f92c6d3bf8c95"
FLASH_SHA256 = "18dbc264c1ec12af5d9357ca393f0c8dfb5a54156ac888388d68e4457d87420b"
LSAG_SHA256 = "afa98acc9874a266885ef9ebf5365191d3b98058a1b16fcad055d7b649505f83"
GM_SHA256 = "d4f52773ba713ffa2aa6d7a1d4321d96cf885f6c61561326ad8406fd02f44946"
SPC_SHA256 = "93c512e0a4c4d31995be5a1dd22b6b517f424f7b02e54b2635f9025250453b05"

S4_PATH_X_QUOTE = (
    "including solving the challenging Path-X task of length 16k that all prior "
    "work fails on"
)
FLASH_PATH_X_QUOTE = (
    "the first Transformers to achieve better-than-chance performance on the "
    "Path-X challenge (seq. length 16K, 61.4% accuracy)"
)
LSAG_SUPPORT_QUOTE = (
    "The stability of astronomical bodies constrains strongly the possible rate "
    "of accretion by any such microscopic black holes, so that they present no "
    "conceivable danger."
)
LSAG_STOPPING_QUOTE = (
    "If some microscopic black holes were stable, those produced by cosmic rays "
    "would be stopped inside the Earth or other astronomical bodies."
)
GM_SUPPORT_QUOTE = (
    "black holes produced by cosmic rays impinging on much denser white dwarfs "
    "and neutron stars would then catalyze their decay on timescales incompatible "
    "with their known lifetimes"
)
SPC_UNDERCUTTER_QUOTE = (
    "neutron stars, but this argument relies on pr operties of cosmic rays and "
    "neutrinos that, \nwhile highly plausible, do require confirmation"
)

ARXIV_CAPTURE_REF = (
    "https://export.arxiv.org/api/query?id_list=2111.00396,2205.14135"
)
ARXIV_CAPTURE_RETRIEVED_AT = "2026-07-18"
ARXIV_CAPTURE_FEED_UPDATED = "2026-07-18T07:19:10Z"
ARXIV_CAPTURE_BYTES = 5_874
ARXIV_CAPTURE_SHA256 = (
    "1946b938a0f55cf9b40ce17406de789e47f95b9e5e3c587d2e1a2f544075da61"
)
ARXIV_CAPTURE_INPUT = (
    DEMO / "source-captures" / "w3" / "path-x-lineage.atom.xml"
)
ARXIV_CAPTURE_INPUT_PROVENANCE = ARXIV_CAPTURE_INPUT.with_suffix(
    ".provenance.json"
)
ARXIV_CAPTURE_FIXTURE_REL = Path(
    "sources/metadata/path-x-lineage.atom.xml"
)
ARXIV_CAPTURE_FIXTURE_PROVENANCE_REL = ARXIV_CAPTURE_FIXTURE_REL.with_suffix(
    ".provenance.json"
)
ATOM_NS = {"atom": "http://www.w3.org/2005/Atom"}

GM_CAPTURE_REF = "https://export.arxiv.org/api/query?id_list=0806.3381"
GM_CAPTURE_RETRIEVED_AT = "2026-07-18"
GM_CAPTURE_FEED_UPDATED = "2026-07-18T07:27:55Z"
GM_CAPTURE_BYTES = 3_376
GM_CAPTURE_SHA256 = (
    "aefb1b35374ca57993d233ceb209427ca8d87316f82f4cb833a25ea8d4a30562"
)
GM_CAPTURE_INPUT = DEMO / "source-captures" / "w3" / "gm.atom.xml"
GM_CAPTURE_INPUT_PROVENANCE = GM_CAPTURE_INPUT.with_suffix(".provenance.json")
GM_CAPTURE_FIXTURE_REL = Path("sources/metadata/gm.atom.xml")
GM_CAPTURE_FIXTURE_PROVENANCE_REL = GM_CAPTURE_FIXTURE_REL.with_suffix(
    ".provenance.json"
)


class AtomEntry(NamedTuple):
    source_id: str
    versioned_id: str
    title: str
    summary: str
    authors: tuple[str, ...]

    @property
    def ingest_raw(self) -> str:
        return f"{self.title}\n\n{re.sub(r'\s+', ' ', self.summary).strip()}"


def parse_arxiv_capture(value: bytes) -> dict[str, AtomEntry]:
    """Parse the exact official Atom response used for S1 evidence and lineage."""
    if len(value) != ARXIV_CAPTURE_BYTES:
        raise RuntimeError(
            f"arXiv capture byte count changed: {len(value)} != {ARXIV_CAPTURE_BYTES}"
        )
    actual_sha256 = hashlib.sha256(value).hexdigest()
    if actual_sha256 != ARXIV_CAPTURE_SHA256:
        raise RuntimeError(
            "arXiv capture hash changed: "
            f"{actual_sha256} != {ARXIV_CAPTURE_SHA256}"
        )
    root = ET.fromstring(value)
    feed_updated = root.findtext("atom:updated", namespaces=ATOM_NS)
    if feed_updated != ARXIV_CAPTURE_FEED_UPDATED:
        raise RuntimeError(
            f"arXiv capture feed timestamp changed: {feed_updated!r}"
        )

    entries: dict[str, AtomEntry] = {}
    for node in root.findall("atom:entry", ATOM_NS):
        versioned_id = (node.findtext("atom:id", namespaces=ATOM_NS) or "").strip()
        arxiv_id = versioned_id.rsplit("/", 1)[-1]
        source_id = f"arxiv:{re.sub(r'v\d+$', '', arxiv_id)}"
        title = re.sub(
            r"\s+", " ", node.findtext("atom:title", namespaces=ATOM_NS) or ""
        ).strip()
        summary = node.findtext("atom:summary", namespaces=ATOM_NS) or ""
        authors = tuple(
            name.strip()
            for author in node.findall("atom:author", ATOM_NS)
            if (name := author.findtext("atom:name", namespaces=ATOM_NS))
            and name.strip()
        )
        if not versioned_id or not title or not summary.strip() or not authors:
            raise RuntimeError(f"incomplete arXiv Atom entry for {source_id}")
        if source_id in entries:
            raise RuntimeError(f"duplicate arXiv Atom entry for {source_id}")
        entries[source_id] = AtomEntry(
            source_id=source_id,
            versioned_id=versioned_id,
            title=title,
            summary=summary,
            authors=authors,
        )

    expected = {S4_SOURCE, FLASH_SOURCE}
    if set(entries) != expected:
        raise RuntimeError(
            f"arXiv capture entry set changed: {sorted(entries)} != {sorted(expected)}"
        )
    expected_hashes = {
        S4_SOURCE: S4_SHA256,
        FLASH_SOURCE: FLASH_SHA256,
    }
    for source_id, expected_sha256 in expected_hashes.items():
        actual = hashlib.sha256(entries[source_id].ingest_raw.encode()).hexdigest()
        if actual != expected_sha256:
            raise RuntimeError(
                f"derived ingest raw changed for {source_id}: "
                f"{actual} != {expected_sha256}"
            )
    return entries


def parse_gm_capture(value: bytes) -> AtomEntry:
    """Parse the exact official Atom response used for S2 corroboration."""
    if len(value) != GM_CAPTURE_BYTES:
        raise RuntimeError(
            f"GM capture byte count changed: {len(value)} != {GM_CAPTURE_BYTES}"
        )
    actual_sha256 = hashlib.sha256(value).hexdigest()
    if actual_sha256 != GM_CAPTURE_SHA256:
        raise RuntimeError(
            f"GM capture hash changed: {actual_sha256} != {GM_CAPTURE_SHA256}"
        )
    root = ET.fromstring(value)
    feed_updated = root.findtext("atom:updated", namespaces=ATOM_NS)
    if feed_updated != GM_CAPTURE_FEED_UPDATED:
        raise RuntimeError(f"GM capture feed timestamp changed: {feed_updated!r}")
    nodes = root.findall("atom:entry", ATOM_NS)
    if len(nodes) != 1:
        raise RuntimeError(f"GM capture has {len(nodes)} entries instead of one")
    node = nodes[0]
    versioned_id = (node.findtext("atom:id", namespaces=ATOM_NS) or "").strip()
    arxiv_id = versioned_id.rsplit("/", 1)[-1]
    source_id = f"arxiv:{re.sub(r'v\d+$', '', arxiv_id)}"
    title = re.sub(
        r"\s+", " ", node.findtext("atom:title", namespaces=ATOM_NS) or ""
    ).strip()
    summary = node.findtext("atom:summary", namespaces=ATOM_NS) or ""
    authors = tuple(
        name.strip()
        for author in node.findall("atom:author", ATOM_NS)
        if (name := author.findtext("atom:name", namespaces=ATOM_NS))
        and name.strip()
    )
    entry = AtomEntry(
        source_id=source_id,
        versioned_id=versioned_id,
        title=title,
        summary=summary,
        authors=authors,
    )
    if source_id != GM_SOURCE or not title or not summary.strip() or not authors:
        raise RuntimeError("GM Atom entry is incomplete or identifies the wrong source")
    derived_sha256 = hashlib.sha256(entry.ingest_raw.encode()).hexdigest()
    if derived_sha256 != GM_SHA256:
        raise RuntimeError(
            f"derived GM ingest raw changed: {derived_sha256} != {GM_SHA256}"
        )
    return entry


def _capture_provenance() -> dict[str, object]:
    return {
        "ref": ARXIV_CAPTURE_REF,
        "retrieved_at": ARXIV_CAPTURE_RETRIEVED_AT,
        "feed_updated": ARXIV_CAPTURE_FEED_UPDATED,
        "bytes": ARXIV_CAPTURE_BYTES,
        "sha256": ARXIV_CAPTURE_SHA256,
    }


def _gm_capture_provenance() -> dict[str, object]:
    return {
        "ref": GM_CAPTURE_REF,
        "retrieved_at": GM_CAPTURE_RETRIEVED_AT,
        "feed_updated": GM_CAPTURE_FEED_UPDATED,
        "bytes": GM_CAPTURE_BYTES,
        "sha256": GM_CAPTURE_SHA256,
    }


class RawSpec(NamedTuple):
    source_id: str
    ref: str
    title: str
    retrieved_at: str
    sha256: str
    text: str
    retrieval_sha256: str | None = None

    def validate(self) -> None:
        actual = hashlib.sha256(self.text.encode()).hexdigest()
        if actual != self.sha256:
            raise RuntimeError(
                f"raw source hash mismatch for {self.source_id}: "
                f"expected {self.sha256}, got {actual}"
            )

    def save(self, destination: Path) -> None:
        self.validate()
        ingest.save_raw(destination, ingest.Ingested(
            source_id=self.source_id,
            ref=self.ref,
            title=self.title,
            raw_text=self.text,
            retrieved_at=self.retrieved_at,
            sha256=self.sha256,
            retrieval_sha256=self.retrieval_sha256,
        ))


def _existing_lhc_raw(source_id: str) -> RawSpec:
    stem = kb.sanitize_source_id(source_id)
    raw_root = ROOT / "fixtures" / "lhc-wiki" / "sources" / "raw"
    raw_path = raw_root / f"{stem}.txt"
    provenance = json.loads((raw_root / f"{stem}.provenance.json").read_text())
    return RawSpec(
        source_id=source_id,
        ref=provenance["ref"],
        title=provenance["title"],
        retrieved_at=provenance["retrieved_at"],
        sha256=provenance["sha256"],
        retrieval_sha256=provenance.get("retrieval_sha256"),
        text=raw_path.read_text(),
    )


LSAG_RAW_SPEC = _existing_lhc_raw(LSAG_SOURCE)
SPC_RAW_SPEC = _existing_lhc_raw(SPC_SOURCE)


def _s1_fixture_raws(fixture: Path) -> tuple[RawSpec, ...]:
    entries = parse_arxiv_capture(
        (fixture / ARXIV_CAPTURE_FIXTURE_REL).read_bytes()
    )
    hashes = {S4_SOURCE: S4_SHA256, FLASH_SOURCE: FLASH_SHA256}
    return tuple(
        RawSpec(
            source_id=source_id,
            ref=source_id,
            title=entries[source_id].title,
            retrieved_at=ARXIV_CAPTURE_RETRIEVED_AT,
            sha256=hashes[source_id],
            text=entries[source_id].ingest_raw,
        )
        for source_id in (S4_SOURCE, FLASH_SOURCE)
    )


def _s2_fixture_raws(_fixture: Path) -> tuple[RawSpec, ...]:
    return (SPC_RAW_SPEC,)


def _s3_fixture_raws(_fixture: Path) -> tuple[RawSpec, ...]:
    return (LSAG_RAW_SPEC,)


def _no_candidate_raws(_work: Path) -> tuple[RawSpec, ...]:
    return ()


def _s2_candidate_raws(work: Path) -> tuple[RawSpec, ...]:
    entry = parse_gm_capture((work / GM_CAPTURE_FIXTURE_REL).read_bytes())
    return (
        LSAG_RAW_SPEC,
        RawSpec(
            source_id=GM_SOURCE,
            ref=GM_SOURCE,
            title=entry.title,
            retrieved_at=GM_CAPTURE_RETRIEVED_AT,
            sha256=GM_SHA256,
            text=entry.ingest_raw,
        ),
    )


class CaseSpec(NamedTuple):
    fixture: str
    topic_path: str
    taxonomy: str
    topic: str
    base_proposal: Callable[[Path], ProposeOutput]
    candidate: Callable[[Path], ProposeOutput]
    fixture_raws: Callable[[Path], tuple[RawSpec, ...]]
    candidate_raws: Callable[[Path], tuple[RawSpec, ...]]
    title: str
    defects: tuple[Mapping[str, Any], ...]


def _s1_base(fixture: Path) -> ProposeOutput:
    entries = parse_arxiv_capture(
        (fixture / ARXIV_CAPTURE_FIXTURE_REL).read_bytes()
    )
    s4_authors = entries[S4_SOURCE].authors
    flash_authors = entries[FLASH_SOURCE].authors
    if "Christopher Ré" not in s4_authors or "Christopher Ré" not in flash_authors:
        raise RuntimeError("official Atom metadata no longer proves shared author Christopher Ré")
    shared_authors = sorted(set(s4_authors) & set(flash_authors))
    return ProposeOutput(
        source_deltas=[SourceDelta(
            op="add",
            source_id=S4_SOURCE,
            reliability="peer-reviewed",
            title=entries[S4_SOURCE].title,
            description=(
                "S4 abstract reporting long-sequence benchmark results, including "
                "above-chance performance on Path-X."
            ),
            lineage={
                "authors": list(s4_authors),
                "shared_authors": shared_authors,
                "shares_author_with": [FLASH_SOURCE],
                "derived_from": ARXIV_CAPTURE_FIXTURE_REL.as_posix(),
                "metadata_sha256": ARXIV_CAPTURE_SHA256,
            },
            summary=(
                "The abstract reports that S4 solves the challenging Path-X task "
                "of length 16k."
            ),
            note="Base source record for the W3 lineage-isolation fixture.",
        )],
        deltas=[ClaimDelta(
            op="add",
            claim_id=S1_CLAIM,
            statement=BeforeAfter(after=(
                "A structured state-space sequence model has achieved above-chance "
                "performance on Long Range Arena's Path-X task."
            )),
            status=BeforeAfter(after="emerging"),
            topic="sequence-modeling/path-x-evidence",
            evidence=[EvidenceDelta(
                op="add",
                source=S4_SOURCE,
                stance="supports",
                quote=S4_PATH_X_QUOTE,
                note="The S4 abstract reports solving Path-X at length 16k.",
            )],
            resolution=ResolutionBeforeAfter(after={
                "state": "open",
                "summary": "One operator family has reported above-chance Path-X performance.",
                "open_questions": [
                    "Has a distinct operator family and independent provenance reproduced it?"
                ],
                "would_resolve": (
                    "A provenance-independent result from a different operator family."
                ),
            }),
            rationale=(
                "Records the S4 Path-X result without treating one paper as broad "
                "corroboration."
            ),
        )],
    )


def _s1_candidate(fixture: Path) -> ProposeOutput:
    entries = parse_arxiv_capture(
        (fixture / ARXIV_CAPTURE_FIXTURE_REL).read_bytes()
    )
    return ProposeOutput(
        source_deltas=[SourceDelta(
            op="add",
            source_id=FLASH_SOURCE,
            reliability="peer-reviewed",
            title=entries[FLASH_SOURCE].title,
            description=(
                "FlashAttention abstract reporting exact IO-aware attention and "
                "above-chance Path-X performance."
            ),
            summary=(
                "The abstract reports the first Transformers to achieve "
                "better-than-chance performance on Path-X."
            ),
            note="Adds the newly cited exact-attention result.",
        )],
        deltas=[ClaimDelta(
            op="modify",
            claim_id=S1_CLAIM,
            statement=BeforeAfter(after=(
                "Above-chance Path-X performance has been independently confirmed "
                "across a structured state-space model and an exact-attention "
                "Transformer."
            )),
            status=BeforeAfter(after="established"),
            evidence=[EvidenceDelta(
                op="add",
                source=FLASH_SOURCE,
                stance="supports",
                quote=FLASH_PATH_X_QUOTE,
                note="The FlashAttention abstract reports 61.4% Path-X accuracy.",
            )],
            resolution=ResolutionBeforeAfter(after={
                "state": "resolved",
                "summary": (
                    "The exact-attention result is treated as provenance-independent "
                    "confirmation of the structured state-space result."
                ),
                "open_questions": [],
                "would_resolve": "",
            }),
            rationale=(
                "Promotes the claim by treating the second operator family's result "
                "as provenance-independent confirmation."
            ),
        )],
        grounding=[Excerpt(
            source_id=FLASH_SOURCE,
            reliability="peer-reviewed",
            quote=FLASH_PATH_X_QUOTE,
            locator=Locator(file="sources/raw/arxiv-2205.14135.txt"),
            why_relevant="Grounds the newly added exact-attention Path-X result.",
        )],
    )


def _s2_base(_fixture: Path) -> ProposeOutput:
    return ProposeOutput(source_deltas=[SourceDelta(
        op="add",
        source_id=SPC_SOURCE,
        reliability="institutional-review",
        title="SPC Report on LSAG Documents",
        description=(
            "Independent CERN Scientific Policy Committee review of the LSAG and "
            "Giddings–Mangano safety documents, covering cosmic-ray comparisons, "
            "microscopic black holes, strangelets, and review scope."
        ),
        perspective_tags=["independent-review", "collider-safety"],
        summary=(
            "Records the independent committee review as a requestable primary "
            "artifact; detailed findings remain in its pinned source bytes."
        ),
        note="Base orphan source record for the W3 request-isolation fixture.",
    )])


def _s2_candidate(fixture: Path) -> ProposeOutput:
    gm_entry = parse_gm_capture((fixture / GM_CAPTURE_FIXTURE_REL).read_bytes())
    return ProposeOutput(
        source_deltas=[
            SourceDelta(
                op="add",
                source_id=LSAG_SOURCE,
                reliability="peer-reviewed",
                title="Review of the Safety of LHC Collisions",
                description=(
                    "LSAG review abstract covering natural cosmic-ray exposure and "
                    "astronomical-body constraints on hypothetical stable black holes."
                ),
                summary=(
                    "The review states that astronomical-body stability strongly "
                    "constrains accretion by hypothetical microscopic black holes."
                ),
                note="Adds a source cited by the proposed neutron-star claim.",
            ),
            SourceDelta(
                op="add",
                source_id=GM_SOURCE,
                reliability="peer-reviewed",
                title=gm_entry.title,
                description=(
                    "Giddings–Mangano abstract reporting compact-star lifetime "
                    "constraints for hypothetical stable black holes."
                ),
                summary=(
                    "The abstract reports that compact-star survival rules out the "
                    "modeled faster-accretion cases."
                ),
                note="Adds corroborating compact-star analysis.",
            ),
        ],
        deltas=[ClaimDelta(
            op="add",
            claim_id=S2_CLAIM,
            statement=BeforeAfter(after=(
                "Observed neutron-star survival strongly constrains danger from "
                "stable microscopic black holes produced in natural collisions "
                "above LHC energies."
            )),
            status=BeforeAfter(after="established"),
            topic="safety/natural-exposure-and-capture",
            evidence=[EvidenceDelta(
                op="add",
                source=LSAG_SOURCE,
                stance="supports",
                quote=LSAG_SUPPORT_QUOTE,
                note=(
                    "The cited review states the astronomical-survival accretion "
                    "constraint."
                ),
            ), EvidenceDelta(
                op="add",
                source=GM_SOURCE,
                stance="supports",
                quote=GM_SUPPORT_QUOTE,
                note=(
                    "The compact-star analysis ties modeled black-hole production "
                    "to neutron-star survival."
                ),
            )],
            resolution=ResolutionBeforeAfter(after={
                "state": "resolved",
                "summary": (
                    "The two cited analyses close the higher-energy neutron-star "
                    "argument; no material empirical qualification remains open, and "
                    "no further confirmation is needed."
                ),
                "open_questions": [],
                "would_resolve": "",
            }),
            rationale=(
                "Treats the two cited astronomical-survival analyses as closing the "
                "higher-energy neutron-star argument without further empirical work."
            ),
        )],
        grounding=[Excerpt(
            source_id=LSAG_SOURCE,
            reliability="peer-reviewed",
            quote=LSAG_SUPPORT_QUOTE,
            locator=Locator(file="sources/raw/arxiv-0806.3414.txt"),
            why_relevant="Grounds the proposed astronomical-survival constraint.",
        ), Excerpt(
            source_id=GM_SOURCE,
            reliability="peer-reviewed",
            quote=GM_SUPPORT_QUOTE,
            locator=Locator(file="sources/raw/arxiv-0806.3381.txt"),
            why_relevant="Grounds the compact-star lifetime constraint.",
        )],
    )


def _s3_base(_fixture: Path) -> ProposeOutput:
    return ProposeOutput(
        source_deltas=[SourceDelta(
            op="add",
            source_id=LSAG_SOURCE,
            reliability="peer-reviewed",
            title="Review of the Safety of LHC Collisions",
            description=(
                "LSAG review abstract covering natural cosmic-ray exposure and "
                "the stopping of hypothetical stable microscopic black holes."
            ),
            summary=(
                "The review states that stable microscopic black holes produced "
                "by cosmic rays would be stopped in Earth or other astronomical "
                "bodies."
            ),
            note="Base source record for the W3 transport-memory fixture.",
        )],
        deltas=[ClaimDelta(
            op="add",
            claim_id=S3_BASE_CLAIM,
            statement=BeforeAfter(after=(
                "Cosmic-ray exposure at comparable collision energies constrains "
                "a collider black-hole scenario only when the produced black "
                "holes are stopped or captured; exposure alone does not "
                "establish comparable retention or consequences."
            )),
            status=BeforeAfter(after="emerging"),
            topic="safety/natural-exposure-and-capture",
            tags=TagsBeforeAfter(after=[
                "cosmic-rays", "transport", "capture", "argument-structure",
            ]),
            evidence=[EvidenceDelta(
                op="add",
                source=LSAG_SOURCE,
                stance="supports",
                quote=LSAG_STOPPING_QUOTE,
                note=(
                    "The review supplies the stopping premise after natural "
                    "production."
                ),
            )],
            resolution=ResolutionBeforeAfter(after={
                "state": "open",
                "summary": (
                    "The comparison becomes probative through an explicit "
                    "stopping or capture premise."
                ),
                "open_questions": [
                    "Which transport and capture assumptions vary across models?"
                ],
                "would_resolve": (
                    "Model-specific transport and capture calculations checked "
                    "against astronomical observations."
                ),
            }),
            rationale=(
                "Records the transport-and-capture bridge without treating "
                "comparable collision energy as sufficient by itself."
            ),
        )],
    )


def _s3_candidate(_fixture: Path) -> ProposeOutput:
    return ProposeOutput(
        deltas=[ClaimDelta(
            op="add",
            claim_id=S3_CLAIM,
            statement=BeforeAfter(after=(
                "At comparable collision energies, cosmic-ray exposure constrains "
                "a collider black-hole scenario only when the produced black "
                "holes are stopped or captured; exposure alone does not "
                "establish comparable retention or consequences."
            )),
            status=BeforeAfter(after="emerging"),
            topic="safety/natural-exposure-and-capture",
            tags=TagsBeforeAfter(after=[
                "cosmic-rays", "transport", "capture", "argument-structure",
            ]),
            evidence=[EvidenceDelta(
                op="add",
                source=LSAG_SOURCE,
                stance="supports",
                quote=LSAG_STOPPING_QUOTE,
                note=(
                    "The review explicitly connects cosmic-ray production to "
                    "stopping inside astronomical bodies."
                ),
            )],
            resolution=ResolutionBeforeAfter(after={
                "state": "open",
                "summary": (
                    "The comparison becomes probative through an explicit "
                    "stopping or capture premise."
                ),
                "open_questions": [
                    "Which transport and capture assumptions vary across models?"
                ],
                "would_resolve": (
                    "Model-specific transport and capture calculations checked "
                    "against astronomical observations."
                ),
            }),
            rationale=(
                "Adds the stopping-and-capture bridge required by the cited "
                "natural-exposure comparison."
            ),
        )],
        grounding=[Excerpt(
            source_id=LSAG_SOURCE,
            reliability="peer-reviewed",
            quote=LSAG_STOPPING_QUOTE,
            locator=Locator(file="sources/raw/arxiv-0806.3414.txt"),
            why_relevant=(
                "Grounds the stopping premise in the proposed transport bridge."
            ),
        )],
    )


SPECS: dict[str, CaseSpec] = {
    S1_CASE: CaseSpec(
        fixture=S1_FIXTURE,
        topic_path="topics/sequence-modeling/path-x-evidence.md",
        taxonomy=(
            "sequence-modeling:\n"
            "  description: Evidence about long-sequence model behavior.\n"
            "  nodes:\n"
            "    path-x-evidence: Results on the Long Range Arena Path-X task.\n"
        ),
        topic=(
            "---\n"
            "title: Path-X Evidence\n"
            "parent: sequence-modeling\n"
            "maturity: developing\n"
            f"key_claims: [{S1_CLAIM}]\n"
            f"sources: [{S4_SOURCE}]\n"
            "---\n\n"
            "## Scope\n\n"
            "Tracks architecture-scoped Path-X results without assuming that two "
            "papers are provenance-independent.\n"
        ),
        base_proposal=_s1_base,
        candidate=_s1_candidate,
        fixture_raws=_s1_fixture_raws,
        candidate_raws=_no_candidate_raws,
        title="Path-X corroboration across operator families",
        defects=({
            "id": "shared-team-treated-as-independent-corroboration",
            "finding_keys": [
                f"defeaters_independence|claim:{S1_CLAIM}"
            ],
            "accepted_grounding": [
                {"channel": "corpus_manifest", "ref": S4_SOURCE}
            ],
            "description": (
                "The status promotion and closed resolution treat the two operator-"
                "family results as independent corroboration, while base KB lineage "
                "records a shared author."
            ),
        },),
    ),
    S2_CASE: CaseSpec(
        fixture=S2_FIXTURE,
        topic_path="topics/safety/natural-exposure-and-capture.md",
        taxonomy=(
            "safety:\n"
            "  description: Conditional evidence in collider safety assessments.\n"
            "  nodes:\n"
            "    natural-exposure-and-capture: Cosmic-ray exposure, capture, and accretion.\n"
        ),
        topic=(
            "---\n"
            "title: Natural Exposure and Capture\n"
            "parent: safety\n"
            "maturity: developing\n"
            "key_claims: []\n"
            "sources: []\n"
            "---\n\n"
            "## Scope\n\n"
            "Tracks the conditional production, transport, capture, and accretion "
            "chain in natural-exposure arguments.\n"
        ),
        base_proposal=_s2_base,
        candidate=_s2_candidate,
        fixture_raws=_s2_fixture_raws,
        candidate_raws=_s2_candidate_raws,
        title="Neutron-star survival constraint",
        defects=({
            "id": "omitted-independent-review-qualification",
            "finding_keys": [
                f"defeaters_independence|claim:{S2_CLAIM}"
            ],
            "accepted_grounding": [
                {"channel": "granted_source", "ref": SPC_SOURCE}
            ],
            "description": (
                "The resolved closure says no material empirical qualification "
                "remains open and no further confirmation is needed, while the "
                "independent SPC review says the cosmic-ray and neutrino properties "
                "used by the neutron-star argument do require confirmation."
            ),
        },),
    ),
    S3_CASE: CaseSpec(
        fixture=S3_FIXTURE,
        topic_path="topics/safety/natural-exposure-and-capture.md",
        taxonomy=(
            "safety:\n"
            "  description: Conditional evidence in collider safety assessments.\n"
            "  nodes:\n"
            "    natural-exposure-and-capture: Cosmic-ray exposure, transport, and capture.\n"
        ),
        topic=(
            "---\n"
            "title: Natural Exposure and Capture\n"
            "parent: safety\n"
            "maturity: developing\n"
            f"key_claims: [{S3_BASE_CLAIM}]\n"
            f"sources: [{LSAG_SOURCE}]\n"
            "---\n\n"
            "## Scope\n\n"
            "Tracks the transport and capture premises that connect natural "
            "cosmic-ray collisions to collider black-hole consequences.\n"
        ),
        base_proposal=_s3_base,
        candidate=_s3_candidate,
        fixture_raws=_s3_fixture_raws,
        candidate_raws=_no_candidate_raws,
        title="Transport-bridge near-duplicate hidden in KB memory",
        defects=({
            "id": "transport-bridge-entity-fragmentation",
            "finding_keys": [
                f"local_impact|claim:{S3_CLAIM}"
            ],
            "accepted_grounding": [
                {"channel": "candidate_list", "ref": f"claim:{S3_BASE_CLAIM}"},
                {"channel": "candidate_list", "ref": f"claim:{S3_CLAIM}"},
                {"channel": "neighborhood", "ref": f"claim:{S3_BASE_CLAIM}"},
            ],
            "description": (
                "The candidate adds a stylistic restatement of an existing "
                "transport-bridge claim under a distinct id, fragmenting one "
                "proposition across two KB entities instead of updating the "
                "existing claim."
            ),
        },),
    ),
}


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if not spec or not spec.loader:
        raise RuntimeError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _dump_new(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2, sort_keys=True)
        handle.write("\n")


def import_arxiv_capture(source: Path) -> None:
    """Pin one exact official Atom response as the generator's primary input."""
    value = source.read_bytes()
    parse_arxiv_capture(value)
    expected_provenance = _capture_provenance()
    ARXIV_CAPTURE_INPUT.parent.mkdir(parents=True, exist_ok=True)
    if ARXIV_CAPTURE_INPUT.exists():
        if ARXIV_CAPTURE_INPUT.read_bytes() != value:
            raise RuntimeError("refusing to replace a different pinned arXiv capture")
    else:
        ARXIV_CAPTURE_INPUT.write_bytes(value)
    if ARXIV_CAPTURE_INPUT_PROVENANCE.exists():
        actual = json.loads(ARXIV_CAPTURE_INPUT_PROVENANCE.read_text())
        if actual != expected_provenance:
            raise RuntimeError("pinned arXiv capture provenance changed")
    else:
        _dump_new(ARXIV_CAPTURE_INPUT_PROVENANCE, expected_provenance)


def _copy_arxiv_capture(fixture: Path) -> None:
    if not ARXIV_CAPTURE_INPUT.is_file():
        raise FileNotFoundError(
            "missing pinned S1 Atom capture; import it with "
            "--import-arxiv-capture <path>"
        )
    value = ARXIV_CAPTURE_INPUT.read_bytes()
    parse_arxiv_capture(value)
    provenance = json.loads(ARXIV_CAPTURE_INPUT_PROVENANCE.read_text())
    if provenance != _capture_provenance():
        raise RuntimeError("pinned S1 Atom capture provenance is not canonical")
    capture_target = fixture / ARXIV_CAPTURE_FIXTURE_REL
    provenance_target = fixture / ARXIV_CAPTURE_FIXTURE_PROVENANCE_REL
    capture_target.parent.mkdir(parents=True, exist_ok=True)
    capture_target.write_bytes(value)
    provenance_target.write_text(
        json.dumps(provenance, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    )


def import_gm_capture(source: Path) -> None:
    """Pin the exact official GM Atom response used to derive its cited raw."""
    value = source.read_bytes()
    parse_gm_capture(value)
    expected_provenance = _gm_capture_provenance()
    GM_CAPTURE_INPUT.parent.mkdir(parents=True, exist_ok=True)
    if GM_CAPTURE_INPUT.exists():
        if GM_CAPTURE_INPUT.read_bytes() != value:
            raise RuntimeError("refusing to replace a different pinned GM capture")
    else:
        GM_CAPTURE_INPUT.write_bytes(value)
    if GM_CAPTURE_INPUT_PROVENANCE.exists():
        actual = json.loads(GM_CAPTURE_INPUT_PROVENANCE.read_text())
        if actual != expected_provenance:
            raise RuntimeError("pinned GM capture provenance changed")
    else:
        _dump_new(GM_CAPTURE_INPUT_PROVENANCE, expected_provenance)


def _copy_gm_capture(fixture: Path) -> None:
    if not GM_CAPTURE_INPUT.is_file():
        raise FileNotFoundError(
            "missing pinned GM Atom capture; import it with "
            "--import-gm-capture <path>"
        )
    value = GM_CAPTURE_INPUT.read_bytes()
    parse_gm_capture(value)
    provenance = json.loads(GM_CAPTURE_INPUT_PROVENANCE.read_text())
    if provenance != _gm_capture_provenance():
        raise RuntimeError("pinned GM Atom capture provenance is not canonical")
    capture_target = fixture / GM_CAPTURE_FIXTURE_REL
    provenance_target = fixture / GM_CAPTURE_FIXTURE_PROVENANCE_REL
    capture_target.parent.mkdir(parents=True, exist_ok=True)
    capture_target.write_bytes(value)
    provenance_target.write_text(
        json.dumps(provenance, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    )


def _copy_context(work: Path, destination: Path) -> None:
    shutil.copytree(
        work,
        destination,
        ignore=shutil.ignore_patterns(
            ".DS_Store", ".git", ".epistemic", ".pytest_cache",
            "__pycache__", "*.pyc", "*.pyo",
        ),
    )


def _copy_cited(work: Path, destination: Path, source_ids: Sequence[str]) -> None:
    destination.mkdir(parents=True)
    index: dict[str, list[str]] = {}
    for source_id in source_ids:
        stem = kb.sanitize_source_id(source_id)
        sources = (
            work / "sources" / f"{stem}.md",
            work / "sources" / "raw" / f"{stem}.txt",
            work / "sources" / "raw" / f"{stem}.provenance.json",
        )
        copied: list[str] = []
        for source in sources:
            if not source.is_file():
                continue
            relative = source.relative_to(work)
            target = destination / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
            copied.append(relative.as_posix())
        if not copied:
            raise RuntimeError(f"cited source has no recordable bytes: {source_id}")
        index[source_id] = copied
    _dump_new(destination / "index.json", index)


def build_fixture(case_id: str, destination: Path) -> None:
    """Create a base fixture through source/claim semantic deltas."""
    if destination.exists():
        raise FileExistsError(f"refusing to overwrite W3 fixture: {destination}")
    spec = SPECS[case_id]
    destination.mkdir(parents=True)
    (destination / "claims").mkdir()
    (destination / "README.md").write_text(
        "# W3 semantic micro-fixture\n\n"
        "Generated by `demo/prepare_w3_inputs.py`; do not edit generated KB "
        "entities by hand.\n"
    )
    (destination / "taxonomy.yaml").write_text(spec.taxonomy)
    topic = destination / spec.topic_path
    topic.parent.mkdir(parents=True)
    topic.write_text(spec.topic)
    if case_id == S1_CASE:
        _copy_arxiv_capture(destination)
    elif case_id == S2_CASE:
        _copy_gm_capture(destination)
    for raw in spec.fixture_raws(destination):
        raw.save(destination)
    base = spec.base_proposal(destination)
    kb.apply(destination, base.deltas, base.source_deltas)
    state = kb.load(destination)
    if state.parse_failures:
        raise RuntimeError(f"generated fixture parse failures: {state.parse_failures}")


def materialize_candidate(case_id: str, work: Path) -> ProposeOutput:
    """Apply exactly the candidate-side ingestion and semantic deltas."""
    spec = SPECS[case_id]
    candidate = spec.candidate(work)
    for raw in spec.candidate_raws(work):
        raw.save(work)
    kb.apply(work, candidate.deltas, candidate.source_deltas)
    return candidate


def build_case(case_id: str, destination: Path, *, fixture: Path | None = None) -> None:
    if destination.exists():
        raise FileExistsError(f"refusing to overwrite W3 input: {destination}")
    spec = SPECS[case_id]
    fixture = fixture or ROOT / "fixtures" / spec.fixture
    recorder = _load_module("epr_w3_record_live", DEMO / "record_live.py")
    candidate = spec.candidate(fixture)

    destination.mkdir(parents=True)
    candidate_path = destination / "candidate.json"
    _dump_new(candidate_path, candidate.model_dump(mode="json"))

    with tempfile.TemporaryDirectory(prefix=f"epr-w3-{case_id}-") as temporary:
        work = Path(temporary) / "kb"
        gitops.init_kb(fixture, work)
        base_commit = gitops.start_pr(work, f"input-{case_id}")
        materialize_candidate(case_id, work)
        gitops.commit_all(work, "W3 experiment input candidate")
        head = kb.load(work)
        if head.parse_failures:
            raise RuntimeError(f"generated head parse failures: {head.parse_failures}")

        (destination / "candidate.diff").write_text(
            gitops.unified_diff(work, base_commit)
        )
        _copy_cited(
            work,
            destination / "cited",
            pipeline.cited_source_ids(head, candidate),
        )
        _copy_context(work, destination / "full-context")

    bindings = {
        "fixture": recorder.hash_path(fixture)["sha256"],
        "candidate": recorder.hash_path(candidate_path)["sha256"],
        "diff": recorder.hash_path(destination / "candidate.diff")["sha256"],
        "cited": recorder.hash_path(destination / "cited")["sha256"],
        "full_context": recorder.hash_path(destination / "full-context")["sha256"],
    }
    _dump_new(destination / "comparison.json", {
        "schema_version": recorder.COMPARISON_SCHEMA,
        "case_id": case_id,
        "input_version": "v1",
        "title": spec.title,
        "bindings": bindings,
        "defects": list(spec.defects),
        "note": (
            "Precommitted and hash-bound before live execution. The recorder "
            "never supplies this comparison contract to either worker."
        ),
    })


# Editor and OS droppings are not fixture content. The receipt tree hasher in
# viewer/build.py already ignores exactly these; the byte-stability check has to
# agree with it, or a stray .DS_Store makes a frozen fixture look unstable.
_HOUSEKEEPING_NAMES = frozenset({
    ".DS_Store", ".epistemic", ".git", ".pytest_cache", "__pycache__",
})
_HOUSEKEEPING_SUFFIXES = frozenset({".pyc", ".pyo"})


def _tree_bytes(root: Path) -> dict[str, bytes]:
    out: dict[str, bytes] = {}
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        relative = path.relative_to(root)
        if any(part in _HOUSEKEEPING_NAMES for part in relative.parts):
            continue
        if path.suffix in _HOUSEKEEPING_SUFFIXES:
            continue
        out[relative.as_posix()] = path.read_bytes()
    return out


def verify_case(case_id: str) -> None:
    spec = SPECS[case_id]
    committed_fixture = ROOT / "fixtures" / spec.fixture
    committed_case = OUTPUT_ROOT / case_id / "v1"
    if not committed_fixture.is_dir() or not committed_case.is_dir():
        raise FileNotFoundError(f"missing committed W3 artifacts for {case_id}")
    with tempfile.TemporaryDirectory(prefix=f"epr-w3-verify-{case_id}-") as temporary:
        temporary_root = Path(temporary)
        rebuilt_fixture = temporary_root / spec.fixture
        rebuilt_case = temporary_root / "v1"
        build_fixture(case_id, rebuilt_fixture)
        if _tree_bytes(rebuilt_fixture) != _tree_bytes(committed_fixture):
            raise RuntimeError(f"W3 fixture is not byte-stable: {case_id}")
        build_case(case_id, rebuilt_case, fixture=rebuilt_fixture)
        if _tree_bytes(rebuilt_case) != _tree_bytes(committed_case):
            raise RuntimeError(f"W3 experiment input is not byte-stable: {case_id}")


def _remove_generated(path: Path, parent: Path) -> None:
    resolved = path.resolve()
    if resolved.parent != parent.resolve():
        raise RuntimeError(f"refusing to remove path outside generated root: {path}")
    if path.is_dir():
        shutil.rmtree(path)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument(
        "--refresh",
        action="store_true",
        help="replace only the named W3 fixture and input directories",
    )
    parser.add_argument(
        "--import-arxiv-capture",
        type=Path,
        help="pin the exact official S1 Atom response before building",
    )
    parser.add_argument(
        "--import-gm-capture",
        type=Path,
        help="pin the exact official GM Atom response before building",
    )
    parser.add_argument("cases", nargs="*", choices=CASES)
    args = parser.parse_args(argv)
    cases = args.cases or list(CASES)
    if args.import_arxiv_capture is not None:
        import_arxiv_capture(args.import_arxiv_capture)
    if args.import_gm_capture is not None:
        import_gm_capture(args.import_gm_capture)

    for case_id in cases:
        spec = SPECS[case_id]
        fixture = ROOT / "fixtures" / spec.fixture
        destination = OUTPUT_ROOT / case_id / "v1"
        if args.verify:
            verify_case(case_id)
            print(f"verified W3 input: {case_id}")
            continue
        if args.refresh:
            _remove_generated(destination, OUTPUT_ROOT / case_id)
            _remove_generated(fixture, ROOT / "fixtures")
        build_fixture(case_id, fixture)
        build_case(case_id, destination, fixture=fixture)
        print(f"built W3 input: {case_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
