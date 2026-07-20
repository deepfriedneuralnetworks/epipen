"""One-shot addendum for sources discovered after the initial retrieval pass.

The first pass and its four failures remain immutable in ingestion-report.json.
This helper pins only the two subsequently selected adversarial-balance papers
and writes a separate report, so no construction failure is rewritten away.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path


HERE = Path(__file__).resolve().parent
REPORT = HERE / "supplemental-ingestion-report.json"
MODULE_PATH = HERE / "ingest_sources.py"
SOURCE_IDS = {"pmc:PMC9220909", "pmc:PMC10134824"}


def main() -> None:
    if REPORT.exists():
        raise FileExistsError(f"refusing to overwrite ingestion report: {REPORT}")
    spec = importlib.util.spec_from_file_location("covid_ingest_sources", MODULE_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"could not load {MODULE_PATH}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    selected = [item for item in module.SOURCES if item.source_id in SOURCE_IDS]
    if {item.source_id for item in selected} != SOURCE_IDS:
        raise RuntimeError("supplement source registry is incomplete")

    rows = []
    for source in selected:
        try:
            row = module.FETCHERS[source.fetcher](source)
        except Exception as exc:
            row = {
                "id": source.source_id,
                "title": source.title,
                "canonical_url": source.canonical_url,
                "retrieval_ref": source.canonical_url,
                "retrieval_url": source.retrieval_url,
                "identifiers": list(source.expected_tokens),
                "status": "skipped",
                "ingest_scope": "none",
                "reliability": source.reliability,
                "role": source.role,
                "raw_path": None,
                "provenance_path": None,
                "source_path": None,
                "raw_sha256": None,
                "reason": f"{type(exc).__name__}: {exc}",
                "attempts": [{
                    "retrieved_at": module.RETRIEVED_AT,
                    "ref": source.retrieval_url,
                    "result": f"{type(exc).__name__}: {exc}",
                }],
            }
        rows.append(row)
        print(f"{row['status']}: {source.source_id}")
    report = {
        "schema_version": "epr.covid-ingestion-supplement.v1",
        "retrieved_at": module.RETRIEVED_AT,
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
