"""Export the public artifact contracts from their canonical Pydantic models."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import NamedTuple

from pydantic import BaseModel

from .model import DecisionRecord, IssueRecord, Packet


class SchemaArtifact(NamedTuple):
    path: Path
    model: type[BaseModel]
    schema_id: str


ARTIFACTS = (
    SchemaArtifact(
        Path("epr.v2/packet.schema.json"),
        Packet,
        "urn:epistemic-prs:schema:epr.v2:packet",
    ),
    SchemaArtifact(
        Path("epr.v1/decision-record.schema.json"),
        DecisionRecord,
        "urn:epistemic-prs:schema:epr.v1:decision-record",
    ),
    SchemaArtifact(
        Path("epr.v1/issue-record.schema.json"),
        IssueRecord,
        "urn:epistemic-prs:schema:epr.v1:issue-record",
    ),
)


def render_schema(artifact: SchemaArtifact) -> str:
    """Return one stable, self-identifying JSON Schema document."""
    schema = artifact.model.model_json_schema(mode="validation")
    schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
    schema["$id"] = artifact.schema_id
    return json.dumps(schema, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def sync_schemas(output_dir: Path, *, check: bool) -> list[Path]:
    """Write schemas, or return the missing/stale paths in check mode."""
    stale: list[Path] = []
    for artifact in ARTIFACTS:
        path = output_dir / artifact.path
        expected = render_schema(artifact)
        if check:
            if not path.is_file() or path.read_text() != expected:
                stale.append(path)
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(expected)
    return stale


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Export versioned JSON Schemas for public EPR artifacts.")
    parser.add_argument(
        "--output-dir", type=Path, default=Path("schemas"),
        help="schema root (default: ./schemas)")
    parser.add_argument(
        "--check", action="store_true",
        help="fail instead of writing when a committed schema has drifted")
    args = parser.parse_args(argv)

    stale = sync_schemas(args.output_dir, check=args.check)
    if stale:
        for path in stale:
            print(f"schema is missing or stale: {path}")
        return 1
    if args.check:
        print(f"{len(ARTIFACTS)} public schemas match the canonical models")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
