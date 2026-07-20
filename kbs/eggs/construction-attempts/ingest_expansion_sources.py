"""Retrieve the living Eggs KB expansion through authoritative NCBI records.

This helper is intentionally one-shot by default. It refuses to overwrite
either a raw payload or its provenance sidecar, and it assigns the stable
PubMed/PMC source id only after finding the requested identifier in the
retrieved text. ``--resume`` retains an interrupted run's files only after
verifying their source id, retrieval URL, identifier, and checksum.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from pathlib import Path
from typing import Any

from epr import ingest as ingest_mod
from epr.kb import sanitize_source_id


RETRIEVED_AT = "2026-07-19"
KB = Path(__file__).resolve().parents[1]
REPORT = Path(__file__).with_name("expansion-ingestion-report.json")

PUBMED_IDS = (
    "27448949",  # PREDIMED: repeated diet measures and diabetes strata
    "29695709",  # Jackson Heart Study: diabetes interaction
    "29741558",  # DIABEGG randomized weight-loss and follow-up phase
    "32170624",  # Chinese cohort: U-shaped dose-response
)

PMC_IDS = (
    "PMC3419820",  # Mendelian randomization of HDL-C and myocardial infarction
    "PMC5837225",  # EAS LDL causality consensus
    "PMC6241631",  # China Kadoorie Biobank egg/CVD cohort
    "PMC6439941",  # pooled six-US-cohort egg/cholesterol analysis
    "PMC7138651",  # PURE/ONTARGET/TRANSCEND international cohorts
    "PMC7214271",  # egg versus high-carbohydrate breakfast crossover trial
)


def _paths(source_id: str) -> tuple[Path, Path]:
    stem = sanitize_source_id(source_id)
    raw = KB / "sources" / "raw" / f"{stem}.txt"
    return raw, raw.with_suffix(".provenance.json")


def _retrieve(
    database: str, record_id: str, *, resume: bool = False
) -> dict[str, Any]:
    source_id = f"{'pmc' if database == 'pmc' else 'pubmed'}:{record_id}"
    ref = (
        "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
        f"?db={database}&id={record_id}&retmode=xml"
    )
    raw_path, provenance_path = _paths(source_id)
    if raw_path.exists() or provenance_path.exists():
        if not resume or not raw_path.is_file() or not provenance_path.is_file():
            raise FileExistsError(f"refusing to overwrite pinned source {source_id}")
        provenance = json.loads(provenance_path.read_text())
        digest = hashlib.sha256(raw_path.read_bytes()).hexdigest()
        if (
            provenance.get("source_id") != source_id
            or provenance.get("ref") != ref
            or provenance.get("sha256") != digest
            or record_id not in raw_path.read_text()
        ):
            raise ValueError(f"cannot resume: existing binding failed for {source_id}")
        return {
            "source_id": source_id,
            "ref": ref,
            "retrieval_kind": f"ncbi-{database}-xml",
            "validated_identifiers": [record_id],
            "raw_path": raw_path.relative_to(KB).as_posix(),
            "provenance_path": provenance_path.relative_to(KB).as_posix(),
            "raw_sha256": digest,
            "raw_bytes": raw_path.stat().st_size,
            "resumed_after_verified_partial_run": True,
        }

    ingested = ingest_mod.ingest(ref, RETRIEVED_AT)
    if record_id not in ingested.raw_text:
        raise ValueError(
            f"refused {source_id}: retrieved text lacks identifier {record_id}"
        )
    ingested.source_id = source_id
    ingested.ref = ref
    ingested.title = f"Authoritative record for {source_id}"
    written = ingest_mod.save_raw(KB, ingested)
    time.sleep(0.5)
    if written != raw_path:
        raise RuntimeError(f"unexpected raw path for {source_id}: {written}")
    return {
        "source_id": source_id,
        "ref": ref,
        "retrieval_kind": f"ncbi-{database}-xml",
        "validated_identifiers": [record_id],
        "raw_path": raw_path.relative_to(KB).as_posix(),
        "provenance_path": provenance_path.relative_to(KB).as_posix(),
        "raw_sha256": hashlib.sha256(raw_path.read_bytes()).hexdigest(),
        "raw_bytes": raw_path.stat().st_size,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--resume",
        action="store_true",
        help="verify and retain records from an interrupted prior run",
    )
    args = parser.parse_args()
    if REPORT.exists():
        raise FileExistsError(f"refusing to overwrite ingestion report: {REPORT}")

    rows = [
        _retrieve("pubmed", pmid, resume=args.resume) for pmid in PUBMED_IDS
    ]
    rows.extend(
        _retrieve("pmc", pmcid, resume=args.resume) for pmcid in PMC_IDS
    )
    report = {
        "schema_version": "epr.eggs-expansion-ingestion.v1",
        "retrieved_at": RETRIEVED_AT,
        "source_count": len(rows),
        "sources": rows,
        "failed_attempts": [],
    }
    REPORT.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
