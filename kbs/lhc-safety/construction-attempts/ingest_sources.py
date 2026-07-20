"""Retrieve the living LHC KB's two crux-extending sources.

The fixture payloads were copied in as immutable seed material.  This helper is
therefore deliberately limited to additions: it refuses to overwrite a raw
payload, provenance sidecar, or its own report.  A stable source ID is assigned
only after the requested arXiv identifier is present in the retrieved text.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from epr import ingest as ingest_mod
from epr.kb import sanitize_source_id


TODAY = "2026-07-19"
KB = Path(__file__).resolve().parents[1]
REPORT = Path(__file__).with_name("ingestion-report.json")

SOURCES = (
    {
        "source_id": "arxiv:astro-ph/0512204",
        "ref": "https://arxiv.org/pdf/astro-ph/0512204v2",
        "required_identifier": "astro-ph/0512204",
        "retrieval_kind": "arxiv-pdf-full-text",
    },
    {
        "source_id": "file:giddings-mangano-reply-fulltext",
        "ref": "https://arxiv.org/pdf/0808.4087v1",
        "required_identifier": "0808.4087",
        "retrieval_kind": "arxiv-pdf-full-text-artifact",
    },
)


def _paths(source_id: str) -> tuple[Path, Path]:
    stem = sanitize_source_id(source_id)
    raw = KB / "sources" / "raw" / f"{stem}.txt"
    return raw, raw.with_suffix(".provenance.json")


def _retrieve(spec: dict[str, str]) -> dict[str, Any]:
    raw_path, provenance_path = _paths(spec["source_id"])
    if raw_path.exists() or provenance_path.exists():
        raise FileExistsError(
            f"refusing to overwrite pinned source {spec['source_id']}"
        )

    ingested = ingest_mod.ingest(spec["ref"], TODAY)
    identifier = spec["required_identifier"]
    if identifier not in ingested.raw_text:
        raise ValueError(
            f"refused {spec['source_id']}: retrieved text lacks {identifier}"
        )

    ingested.source_id = spec["source_id"]
    ingested.ref = spec["ref"]
    written = ingest_mod.save_raw(KB, ingested)
    if written != raw_path:
        raise RuntimeError(f"unexpected raw path: {written}")

    return {
        "source_id": spec["source_id"],
        "ref": spec["ref"],
        "retrieval_kind": spec["retrieval_kind"],
        "validated_identifier": identifier,
        "raw_path": raw_path.relative_to(KB).as_posix(),
        "raw_sha256": hashlib.sha256(raw_path.read_bytes()).hexdigest(),
        "raw_bytes": raw_path.stat().st_size,
    }


def main() -> None:
    if REPORT.exists():
        raise FileExistsError(f"refusing to overwrite ingestion report: {REPORT}")

    rows = [_retrieve(spec) for spec in SOURCES]
    report = {
        "schema_version": "epr.lhc-ingestion.v1",
        "retrieved_at": TODAY,
        "source_count": len(rows),
        "sources": rows,
    }
    REPORT.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
