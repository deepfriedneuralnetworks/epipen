"""One-shot retrieval for the COVID-origins living knowledge base.

The helper deliberately refuses to overwrite any pinned payload, provenance
sidecar, or its own report.  It records failed retrievals instead of silently
substituting snippets.  Web source IDs are assigned only after a real payload
has been retrieved; video sources are ingested only when YouTube exposes an
English caption track.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from epr import ingest as ingest_mod
from epr.kb import sanitize_source_id


RETRIEVED_AT = "2026-07-20"
KB = Path(__file__).resolve().parents[1]
REPORT = Path(__file__).with_name("ingestion-report.json")


@dataclass(frozen=True)
class SourceSpec:
    source_id: str
    title: str
    canonical_url: str
    retrieval_url: str
    retrieval_kind: str
    reliability: str
    role: str
    expected_tokens: tuple[str, ...] = ()
    fetcher: str = "html"


SOURCES = (
    SourceSpec(
        "url:acx-rootclaim-debate",
        "Practically-A-Book Review: Rootclaim $100,000 Lab Leak Debate",
        "https://www.astralcodexten.com/p/practically-a-book-review-rootclaim",
        "https://www.astralcodexten.com/p/practically-a-book-review-rootclaim",
        "web-essay-full-page-text",
        "blog",
        "Independent narrative reconstruction and cross-analysis of the debate",
    ),
    SourceSpec(
        "url:judge-will-decision",
        "Will van Treuren's decision in the Rootclaim COVID origins debate",
        "https://drive.google.com/file/d/1YhmkYB32RpGsXvQTsX4xZ0Yul1wiwh8Z/view",
        "https://drive.google.com/uc?export=download&id=1YhmkYB32RpGsXvQTsX4xZ0Yul1wiwh8Z",
        "google-drive-pdf-full-text",
        "expert-analysis",
        "Judge Will's written decision",
        fetcher="pdf",
    ),
    SourceSpec(
        "url:judge-eric-decision",
        "Eric Stansifer's decision in the Rootclaim COVID origins debate",
        "https://drive.google.com/file/d/1aHlhPd-16EOabzXhiajT5PBm3uVCAG3T/view",
        "https://drive.google.com/uc?export=download&id=1aHlhPd-16EOabzXhiajT5PBm3uVCAG3T",
        "google-drive-pdf-full-text",
        "expert-analysis",
        "Judge Eric's written decision",
        fetcher="pdf",
    ),
    SourceSpec(
        "url:weissman-inconvenient-probability",
        "An Inconvenient Probability (living version)",
        "https://michaelweissman.substack.com/p/an-inconvenient-probability-v57",
        "https://michaelweissman.substack.com/p/an-inconvenient-probability-v57",
        "web-essay-full-page-text",
        "expert-analysis",
        "Independent Bayesian analysis favoring a research-related origin",
    ),
    SourceSpec(
        "url:rootclaim-response-to-scott",
        "COVID origins debate: Response to Scott Alexander",
        "https://blog.rootclaim.com/covid-origins-debate-response-to-scott-alexander/",
        "https://blog.rootclaim.com/covid-origins-debate-response-to-scott-alexander/",
        "web-essay-full-page-text",
        "advocacy-analysis",
        "Rootclaim's response and defense of its likelihood assignments",
    ),
    SourceSpec(
        "url:debate-session-1-transcript",
        "Rootclaim COVID origins debate session 1: epidemiology",
        "https://www.youtube.com/watch?v=Y1vaooTKHCM",
        "https://www.youtube.com/watch?v=Y1vaooTKHCM",
        "youtube-caption-track",
        "primary-debate-record",
        "Session 1 auto-generated English transcript",
        fetcher="youtube",
    ),
    SourceSpec(
        "url:debate-session-2-transcript",
        "Rootclaim COVID origins debate session 2: viral genetics",
        "https://www.youtube.com/watch?v=KdORmvU8MLI",
        "https://www.youtube.com/watch?v=KdORmvU8MLI",
        "youtube-caption-track",
        "primary-debate-record",
        "Session 2 auto-generated English transcript",
        fetcher="youtube",
    ),
    SourceSpec(
        "url:debate-session-3-transcript",
        "Rootclaim COVID origins debate session 3: inference",
        "https://www.youtube.com/watch?v=d1dbfoK8nSE",
        "https://www.youtube.com/watch?v=d1dbfoK8nSE",
        "youtube-caption-track",
        "primary-debate-record",
        "Session 3 auto-generated English transcript",
        fetcher="youtube",
    ),
    SourceSpec(
        "pmc:PMC9348750",
        "The Huanan Seafood Wholesale Market in Wuhan was the early epicenter of the COVID-19 pandemic",
        "https://pmc.ncbi.nlm.nih.gov/articles/PMC9348750/",
        "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pmc&id=PMC9348750&retmode=xml",
        "ncbi-pmc-full-text-xml",
        "peer-reviewed",
        "Geospatial and market-environment evidence",
        ("PMC9348750",),
    ),
    SourceSpec(
        "pmc:PMC9348752",
        "The molecular epidemiology of multiple zoonotic origins of SARS-CoV-2",
        "https://pmc.ncbi.nlm.nih.gov/articles/PMC9348752/",
        "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pmc&id=PMC9348752&retmode=xml",
        "ncbi-pmc-full-text-xml",
        "peer-reviewed",
        "Lineage A/B and multiple-introduction model",
        ("PMC9348752",),
    ),
    SourceSpec(
        "pmc:PMC10515900",
        "Genetic tracing of market wildlife and viruses at the epicenter of the COVID-19 pandemic",
        "https://pmc.ncbi.nlm.nih.gov/articles/PMC10515900/",
        "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pmc&id=PMC10515900&retmode=xml",
        "ncbi-pmc-full-text-xml",
        "preprint",
        "Reanalysis of market metagenomic data and host candidates",
        ("PMC10515900",),
    ),
    SourceSpec(
        "pmc:PMC8373617",
        "The origins of SARS-CoV-2: A critical review",
        "https://pmc.ncbi.nlm.nih.gov/articles/PMC8373617/",
        "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pmc&id=PMC8373617&retmode=xml",
        "ncbi-pmc-full-text-xml",
        "peer-reviewed",
        "Scientific synthesis favoring zoonotic emergence",
        ("PMC8373617",),
    ),
    SourceSpec(
        "pmc:PMC8436388",
        "Recovery of Deleted Deep Sequencing Data Sheds More Light on the Early Wuhan SARS-CoV-2 Epidemic",
        "https://pmc.ncbi.nlm.nih.gov/articles/PMC8436388/",
        "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pmc&id=PMC8436388&retmode=xml",
        "ncbi-pmc-full-text-xml",
        "peer-reviewed",
        "Recovered early sequences and data-availability limits",
        ("PMC8436388",),
    ),
    SourceSpec(
        "pmc:PMC7095063",
        "The proximal origin of SARS-CoV-2",
        "https://pmc.ncbi.nlm.nih.gov/articles/PMC7095063/",
        "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pmc&id=PMC7095063&retmode=xml",
        "ncbi-pmc-full-text-xml",
        "peer-reviewed",
        "Early genomic analysis of manipulation and natural-selection hypotheses",
        ("PMC7095063",),
    ),
    SourceSpec(
        "pmc:PMC9220909",
        "SARS-CoV-2 infection at the Huanan seafood market",
        "https://pmc.ncbi.nlm.nih.gov/articles/PMC9220909/",
        "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pmc&id=PMC9220909&retmode=xml",
        "ncbi-pmc-full-text-xml",
        "peer-reviewed",
        "Market-amplification alternative and within-market spatial critique",
        ("PMC9220909",),
    ),
    SourceSpec(
        "pmc:PMC10134824",
        "A Critical Analysis of the Evidence for the SARS-CoV-2 Origin Hypotheses",
        "https://pmc.ncbi.nlm.nih.gov/articles/PMC10134824/",
        "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pmc&id=PMC10134824&retmode=xml",
        "ncbi-pmc-full-text-xml",
        "peer-reviewed",
        "Hypothesis definitions and genomic tests of laboratory adaptation",
        ("PMC10134824",),
    ),
    SourceSpec(
        "url:who-sago-2025-assessment",
        "Independent assessment of the origins of SARS-CoV-2",
        "https://www.who.int/publications/m/item/independent-assessment-of-the-origins-of-sars-cov-2-from-the-scientific-advisory-group-for-the-origins-of-novel-pathogens",
        "https://cdn.who.int/media/docs/default-source/documents/epp/sago/independent-assessment-of-the-origins-of-sars-cov-2-by-sago.pdf?download=true&sfvrsn=b0f90ad4_6",
        "who-pdf-full-text",
        "institutional-review",
        "Current evidence assessment and explicit update frontier",
        fetcher="pdf",
    ),
    SourceSpec(
        "url:odni-wiv-links-2023",
        "The Potential Links Between the Wuhan Institute of Virology and the Origin of the COVID-19 Pandemic",
        "https://www.dni.gov/files/ODNI/documents/assessments/Report-on-Potential-Links-Between-the-Wuhan-Institute-of-Virology-and-the-Origins-of-COVID-19-20230623.pdf",
        "https://www.dni.gov/files/ODNI/documents/assessments/Report-on-Potential-Links-Between-the-Wuhan-Institute-of-Virology-and-the-Origins-of-COVID-19-20230623.pdf",
        "odni-pdf-full-text",
        "government-assessment",
        "Declassified limits on WIV holdings, incidents, and biosafety evidence",
        fetcher="pdf",
    ),
    SourceSpec(
        "url:who-china-origins-2021",
        "WHO-convened global study of origins of SARS-CoV-2: China Part",
        "https://www.who.int/publications/m/item/who-convened-global-study-of-the-origins-of-sars-cov-2",
        "https://www.who.int/docs/default-source/coronaviruse/who-convened-global-study-of-origins-of-sars-cov-2-china-part-joint-report.pdf",
        "who-pdf-full-text",
        "institutional-review",
        "Early-case review, market sampling, and origin-study recommendations",
        fetcher="pdf",
    ),
    SourceSpec(
        "url:defuse-grant-proposal",
        "Project DEFUSE grant proposal",
        "https://zenodo.org/records/15031167",
        "https://zenodo.org/records/15031167/files/Project%20DEFUSE%20Grant%20Proposal.pdf?download=1",
        "archived-primary-document-pdf",
        "primary-document",
        "Rejected 2018 research proposal cited in the viral-genetics dispute",
        ("DEFUSE",),
        fetcher="pdf",
    ),
)


def _paths(source_id: str) -> tuple[Path, Path]:
    stem = sanitize_source_id(source_id)
    raw = KB / "sources" / "raw" / f"{stem}.txt"
    return raw, raw.with_suffix(".provenance.json")


def _pin(
    spec: SourceSpec,
    text: str,
    *,
    retrieval_sha256: str,
    extra_provenance: dict[str, Any] | None = None,
) -> dict[str, Any]:
    missing = [token for token in spec.expected_tokens if token not in text]
    if missing:
        raise ValueError(
            f"refused {spec.source_id}: retrieved text lacks {missing}"
        )
    raw_path, provenance_path = _paths(spec.source_id)
    if raw_path.exists() or provenance_path.exists():
        raise FileExistsError(f"refusing to overwrite pinned source {spec.source_id}")
    raw_path.parent.mkdir(parents=True, exist_ok=True)
    raw_path.write_text(text)
    raw_sha256 = hashlib.sha256(raw_path.read_bytes()).hexdigest()
    provenance = {
        "source_id": spec.source_id,
        "ref": spec.canonical_url,
        "title": spec.title,
        "retrieved_at": RETRIEVED_AT,
        "sha256": raw_sha256,
        "retrieval_url": spec.retrieval_url,
        "retrieval_sha256": retrieval_sha256,
        "retrieval_kind": spec.retrieval_kind,
    }
    provenance.update(extra_provenance or {})
    provenance_path.write_text(
        json.dumps(provenance, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    )
    return {
        "id": spec.source_id,
        "title": spec.title,
        "canonical_url": spec.canonical_url,
        "retrieval_ref": spec.canonical_url,
        "retrieval_url": spec.retrieval_url,
        "identifiers": list(spec.expected_tokens),
        "status": "ingested",
        "ingest_scope": spec.retrieval_kind,
        "reliability": spec.reliability,
        "role": spec.role,
        "raw_path": raw_path.relative_to(KB).as_posix(),
        "provenance_path": provenance_path.relative_to(KB).as_posix(),
        "source_path": (
            Path("sources") / f"{sanitize_source_id(spec.source_id)}.md"
        ).as_posix(),
        "raw_sha256": raw_sha256,
    }


def _html(spec: SourceSpec) -> dict[str, Any]:
    payload = ingest_mod._fetch_bytes(spec.retrieval_url)
    parser = ingest_mod._TextExtractor()
    parser.feed(payload.decode("utf-8", errors="replace"))
    text = "\n".join(parser.chunks)
    if len(text.strip()) < 500:
        raise ValueError("HTML extraction produced less than 500 characters")
    return _pin(
        spec,
        text,
        retrieval_sha256=hashlib.sha256(payload).hexdigest(),
        extra_provenance={"retrieved_title": parser.title},
    )


def _pdf(spec: SourceSpec) -> dict[str, Any]:
    payload = ingest_mod._fetch_bytes(spec.retrieval_url)
    if not payload.startswith(b"%PDF"):
        prefix = payload[:120].decode("utf-8", errors="replace")
        raise ValueError(f"response was not a PDF: {prefix!r}")
    pdf_title, text = ingest_mod._pdf_text(payload)
    return _pin(
        spec,
        text,
        retrieval_sha256=hashlib.sha256(payload).hexdigest(),
        extra_provenance={"retrieved_title": pdf_title, "pdf_bytes": len(payload)},
    )


def _youtube(spec: SourceSpec) -> dict[str, Any]:
    watch_payload = ingest_mod._fetch_bytes(spec.retrieval_url)
    watch_text = watch_payload.decode("utf-8", errors="replace")
    match = re.search(r'"captionTracks":(\[.*?\])', watch_text)
    if not match:
        raise ValueError("watch page exposed no caption track")
    tracks = json.loads(match.group(1))
    track = next(
        (item for item in tracks if item.get("languageCode") == "en"), None
    )
    if not track:
        raise ValueError("watch page exposed no English caption track")
    caption_url = str(track["baseUrl"])
    separator = "&" if "?" in caption_url else "?"
    caption_payload = ingest_mod._fetch_bytes(f"{caption_url}{separator}fmt=json3")
    caption_data = json.loads(caption_payload)
    lines: list[str] = []
    for event in caption_data.get("events", []):
        words = "".join(
            str(segment.get("utf8", "")) for segment in event.get("segs", [])
        ).replace("\n", " ").strip()
        if not words:
            continue
        milliseconds = int(event.get("tStartMs", 0))
        seconds, millis = divmod(milliseconds, 1000)
        minutes, seconds = divmod(seconds, 60)
        hours, minutes = divmod(minutes, 60)
        lines.append(f"[{hours:02d}:{minutes:02d}:{seconds:02d}.{millis:03d}] {words}")
    if len(lines) < 100:
        raise ValueError(f"caption extraction produced only {len(lines)} lines")
    text = "\n".join(lines) + "\n"
    return _pin(
        spec,
        text,
        retrieval_sha256=hashlib.sha256(caption_payload).hexdigest(),
        extra_provenance={
            "caption_kind": track.get("kind", "human"),
            "caption_language": track.get("languageCode"),
            "caption_name": track.get("name"),
            "caption_track_url": caption_url,
            "watch_page_sha256": hashlib.sha256(watch_payload).hexdigest(),
        },
    )


FETCHERS: dict[str, Callable[[SourceSpec], dict[str, Any]]] = {
    "html": _html,
    "pdf": _pdf,
    "youtube": _youtube,
}


def main() -> None:
    if REPORT.exists():
        raise FileExistsError(f"refusing to overwrite ingestion report: {REPORT}")
    rows: list[dict[str, Any]] = []
    for spec in SOURCES:
        try:
            row = FETCHERS[spec.fetcher](spec)
        except Exception as exc:
            row = {
                "id": spec.source_id,
                "title": spec.title,
                "canonical_url": spec.canonical_url,
                "retrieval_ref": spec.canonical_url,
                "retrieval_url": spec.retrieval_url,
                "identifiers": list(spec.expected_tokens),
                "status": "skipped",
                "ingest_scope": "none",
                "reliability": spec.reliability,
                "role": spec.role,
                "raw_path": None,
                "provenance_path": None,
                "source_path": None,
                "raw_sha256": None,
                "reason": f"{type(exc).__name__}: {exc}",
                "attempts": [
                    {
                        "retrieved_at": RETRIEVED_AT,
                        "ref": spec.retrieval_url,
                        "result": f"{type(exc).__name__}: {exc}",
                    }
                ],
            }
        rows.append(row)
        print(f"{row['status']}: {spec.source_id}")
    report = {
        "schema_version": "epr.covid-ingestion.v1",
        "retrieved_at": RETRIEVED_AT,
        "source_count": len(rows),
        "status_counts": {
            status: sum(row["status"] == status for row in rows)
            for status in sorted({row["status"] for row in rows})
        },
        "sources": rows,
    }
    REPORT.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    )
    print(json.dumps(report["status_counts"], sort_keys=True))


if __name__ == "__main__":
    main()
