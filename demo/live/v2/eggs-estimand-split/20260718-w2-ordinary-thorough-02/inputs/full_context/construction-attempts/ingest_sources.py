"""Retrieve the eggs fixture's pinned evidence through epr.ingest.

This construction helper is intentionally one-shot: it refuses to overwrite a
raw payload or provenance sidecar.  Stable source IDs are assigned only after
the requested PubMed/PMC/DOI identifier is found in the retrieved text.
"""

from __future__ import annotations

import hashlib
import json
import tempfile
from pathlib import Path
from typing import Any

from epr import ingest as ingest_mod
from epr.kb import sanitize_source_id


TODAY = "2026-07-18"
FIXTURE = Path(__file__).resolve().parents[1]
REPORT = Path(__file__).with_name("ingestion-report.json")

PUBMED_IDS = (
    "29111915",
    "32524644",
    "23676423",
    "32132002",
    "35524693",
    "31173548",
)
PMC_IDS = (
    "PMC7400894",
    "PMC8724703",
    "PMC10236519",
)
AHA_DOI = "10.1161/CIR.0000000000000743"
AHA_SOURCE_ID = "aha:dietary-cholesterol-cardiovascular-risk"
AHA_PDF_REFS = (
    f"https://www.ahajournals.org/doi/epdf/{AHA_DOI}",
    f"https://www.ahajournals.org/doi/pdf/{AHA_DOI}",
)
AHA_FALLBACK_REF = (
    "https://professional.heart.org/en/science-news/"
    "dietary-cholesterol-and-cardiovascular-risk/top-things-to-know"
)


def _paths(source_id: str) -> tuple[Path, Path]:
    stem = sanitize_source_id(source_id)
    raw = FIXTURE / "sources" / "raw" / f"{stem}.txt"
    return raw, raw.with_suffix(".provenance.json")


def _save(
    source_id: str,
    ref: str,
    expected_identifiers: tuple[str, ...],
    ing: ingest_mod.Ingested,
    *,
    retrieval_kind: str,
) -> dict[str, Any]:
    missing = [token for token in expected_identifiers if token not in ing.raw_text]
    if missing:
        raise ValueError(
            f"refused {source_id}: retrieved text lacks identifiers {missing}"
        )
    raw_path, provenance_path = _paths(source_id)
    if raw_path.exists() or provenance_path.exists():
        raise FileExistsError(f"refusing to overwrite pinned source {source_id}")

    ing.source_id = source_id
    ing.ref = ref
    ing.title = f"Authoritative record for {source_id}"
    written = ingest_mod.save_raw(FIXTURE, ing)
    if written != raw_path:
        raise RuntimeError(f"unexpected raw path for {source_id}: {written}")
    return {
        "source_id": source_id,
        "ref": ref,
        "retrieval_kind": retrieval_kind,
        "validated_identifiers": list(expected_identifiers),
        "raw_path": raw_path.relative_to(FIXTURE).as_posix(),
        "raw_sha256": hashlib.sha256(raw_path.read_bytes()).hexdigest(),
        "raw_bytes": raw_path.stat().st_size,
    }


def _ingest_xml(
    source_id: str, database: str, record_id: str
) -> dict[str, Any]:
    ref = (
        "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
        f"?db={database}&id={record_id}&retmode=xml"
    )
    ing = ingest_mod.ingest(ref, TODAY)
    return _save(
        source_id,
        ref,
        (record_id,),
        ing,
        retrieval_kind=f"ncbi-{database}-xml",
    )


def _ingest_aha(attempts: list[dict[str, Any]]) -> dict[str, Any]:
    for ref in AHA_PDF_REFS:
        try:
            pdf_bytes = ingest_mod._fetch_bytes(ref)
            if not pdf_bytes.startswith(b"%PDF"):
                raise ValueError("response was not a PDF")
            with tempfile.NamedTemporaryFile(suffix=".pdf") as handle:
                handle.write(pdf_bytes)
                handle.flush()
                ing = ingest_mod.ingest(handle.name, TODAY)
            return _save(
                AHA_SOURCE_ID,
                ref,
                (AHA_DOI,),
                ing,
                retrieval_kind="publisher-pdf",
            )
        except Exception as exc:
            attempts.append({
                "ref": ref,
                "status": "failed",
                "error": f"{type(exc).__name__}: {exc}",
            })

    ing = ingest_mod.ingest(AHA_FALLBACK_REF, TODAY)
    attempts.append({
        "ref": AHA_FALLBACK_REF,
        "status": "retrieved-authoritative-fallback",
    })
    return _save(
        AHA_SOURCE_ID,
        AHA_FALLBACK_REF,
        (AHA_DOI,),
        ing,
        retrieval_kind="aha-professional-heart-daily-summary",
    )


def main() -> None:
    if REPORT.exists():
        raise FileExistsError(f"refusing to overwrite ingestion report: {REPORT}")

    rows: list[dict[str, Any]] = []
    attempts: list[dict[str, Any]] = []
    for pmid in PUBMED_IDS:
        rows.append(_ingest_xml(f"pubmed:{pmid}", "pubmed", pmid))
    for pmcid in PMC_IDS:
        rows.append(_ingest_xml(f"pmc:{pmcid}", "pmc", pmcid))
    rows.append(_ingest_aha(attempts))

    report = {
        "schema_version": "epr.eggs-ingestion.v1",
        "retrieved_at": TODAY,
        "source_count": len(rows),
        "sources": rows,
        "publisher_pdf_attempts": attempts,
    }
    REPORT.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
