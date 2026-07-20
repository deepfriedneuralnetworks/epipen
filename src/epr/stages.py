"""Stage contracts: (prompt, input bundle, output schema) per pipeline stage.

The prompt files under src/epr/prompts/ are the single source of truth and
ship as package data, so an installed `epr` works from any directory. Prompt
versions are content hashes, so a packet's RunRecords pin exactly which
instructions produced each output.
"""

from __future__ import annotations

import hashlib
import os
import re
from importlib import resources
from pathlib import Path
from typing import Literal, Optional, get_args

from pydantic import model_validator

from .kb import KB, Entity, sanitize_source_id
from .model import (Attack, CheckFamily, ClaimDelta, ClaimStatus, CorpusSource,
                    Excerpt, FindingBasis, NoChange, NonBlankText, OpenQuestion,
                    ReviewContext, SourceDelta, Strict)

# The statuses a claim may carry, straight from the schema that enforces them.
# A reviewer that cannot see this list has two ways to go wrong, and we watched
# both happen: attn-2 invented a status the contract does not define, and
# attn-3 refused a correct status change because it concluded no valid status
# existed. The vocabulary was discoverable only from a comment on one line of
# one file, which is not a contract.
CLAIM_STATUSES = list(get_args(ClaimStatus))

_PROMPTS_ENV = os.environ.get("EPR_PROMPTS")
PROMPTS_DIR = (Path(_PROMPTS_ENV) if _PROMPTS_ENV
               else resources.files("epr").joinpath("prompts"))

CHECK_ROLES = ["general-reviewer", "evidence-verifier", "ripple-hunter",
               "scope-skeptic", "source-gaming-auditor"]
FAMILIES = ["evidence_fidelity", "scope_preservation", "defeaters_independence",
            "local_impact", "coverage_resilience"]


def prompt_text(name: str, role: str | None = None) -> str:
    """Load a stage prompt; for check.md, keep the shared contract and only
    the requested role's brief."""
    text = (PROMPTS_DIR / f"{name}.md").read_text()
    if role and "## Role briefs" in text:
        shared, _, briefs = text.partition("## Role briefs")
        m = re.search(rf"### {re.escape(role)}\n(.*?)(?=\n### |\Z)", briefs, re.DOTALL)
        if not m:
            raise ValueError(f"role {role!r} not found in {name}.md")
        text = f"{shared.rstrip()}\n\n## Your role: {role}\n\n{m.group(1).strip()}\n"
    return text


def prompt_version(name: str, role: str | None = None) -> str:
    return hashlib.sha256(prompt_text(name, role).encode()).hexdigest()[:8]


# --- stage output schemas -------------------------------------------------------

class ProposeOutput(Strict):
    deltas: list[ClaimDelta] = []
    source_deltas: list[SourceDelta] = []
    grounding: list[Excerpt] = []
    open_questions: list[OpenQuestion] = []
    no_change: Optional[NoChange] = None

    @model_validator(mode="after")
    def _change_xor_nochange(self) -> "ProposeOutput":
        if (self.deltas or self.source_deltas) and self.no_change:
            raise ValueError("either deltas or no_change, not both")
        if not (self.deltas or self.source_deltas) and not self.no_change:
            raise ValueError("no deltas requires an explicit no_change")
        return self


class ImpactJudgment(Strict):
    target: str
    affected: Literal["yes", "no", "unclear"]
    rationale: str
    confidence: Literal["high", "medium", "low"]


class SuggestedEdge(Strict):
    target: str
    rationale: str
    confidence: Literal["high", "medium", "low"]


class ImpactOutput(Strict):
    items: list[ImpactJudgment] = []
    suggested: list[SuggestedEdge] = []

    @model_validator(mode="after")
    def _suggested_cap(self) -> "ImpactOutput":
        if len(self.suggested) > 3:
            raise ValueError("impact may propose at most 3 suggested edges")
        return self


class FindingOut(Strict):
    check: str
    family: CheckFamily
    target: str
    status: Literal["pass", "concern", "insufficient"]
    severity: Literal["blocking", "material", "minor"] = "minor"
    allegation: str = ""
    evidence_quote: str = ""
    smallest_fix: str = ""
    basis: list[FindingBasis] = []


class CheckPassOutput(Strict):
    findings: list[FindingOut] = []
    requested_source_ids: list[str] = []

    @model_validator(mode="after")
    def _all_families_reported(self) -> "CheckPassOutput":
        seen = {f.family for f in self.findings}
        missing = [f for f in FAMILIES if f not in seen]
        if missing:
            raise ValueError(f"silence is not a pass — missing families: {missing}")
        return self


class AdversaryOutput(Strict):
    attacks: list[Attack] = []
    strongest_alternative: str = ""
    requested_source_ids: list[str] = []


class BaselineFinding(Strict):
    finding_key: str
    family: CheckFamily
    target: str
    severity: Literal["blocking", "material", "minor"]
    allegation: str
    evidence_quote: NonBlankText
    smallest_fix: str


class BaselineReview(Strict):
    review_markdown: str
    recommendation: Literal["merge", "request changes", "reject"]
    findings: list[BaselineFinding] = []


# --- payload builders ------------------------------------------------------------

MAX_NEIGHBOR_CHARS = 2500


def entity_text(e: Entity, full: bool = True) -> dict:
    body = e.body if full else e.body[:MAX_NEIGHBOR_CHARS]
    return {"kind": e.kind, "id": e.id, "path": e.path, "front": e.front, "body": body}


def corpus_manifest(kb: KB, raw_dir: Path | None = None) -> list[CorpusSource]:
    """Build the stable index, including whether pinned raw text is grantable."""
    def json_value(value):
        if isinstance(value, dict):
            return {str(key): json_value(item) for key, item in sorted(value.items())}
        if isinstance(value, (list, tuple, set)):
            return [json_value(item) for item in value]
        if value is None or isinstance(value, (str, int, float, bool)):
            return value
        return value.isoformat() if hasattr(value, "isoformat") else str(value)

    out = []
    raw_root = raw_dir or (kb.root / "sources" / "raw")
    for source in sorted(
            (entity for entity in kb.entities.values() if entity.kind == "source"),
            key=lambda entity: entity.id):
        front = source.front
        description = front.get("description") or front.get("summary") or ""
        if not description:
            match = re.search(
                r"(?ms)^## (?:Summary|Abstract)\s*\n+(.*?)(?=\n\s*\n|\n## |\Z)",
                source.body)
            description = match.group(1) if match else source.body
        description = re.sub(r"\s+", " ", str(description)).strip()[:280]

        perspectives = (front.get("perspective_tags") or
                        front.get("perspectives") or front.get("perspective") or
                        front.get("tags") or [])
        if isinstance(perspectives, str):
            perspectives = [perspectives]

        lineage = front.get("lineage") or {}
        if not isinstance(lineage, dict):
            lineage = {"label": lineage}
        else:
            lineage = dict(lineage)
        for key in ("group", "groups", "research_group", "dataset", "datasets"):
            if key in front and key not in lineage:
                lineage[key] = front[key]
        raw_path = raw_root / f"{sanitize_source_id(source.id)}.txt"
        raw_bytes = raw_path.read_bytes() if raw_path.is_file() else None
        out.append(CorpusSource(
            id=source.id, title=str(front.get("title") or source.id),
            description=description,
            perspective_tags=sorted({str(tag) for tag in perspectives}),
            lineage=json_value(lineage),
            raw_available=raw_bytes is not None,
            raw_sha256=(hashlib.sha256(raw_bytes).hexdigest()
                        if raw_bytes is not None else None),
        ))
    return out


def propose_payload(trigger: dict, source_text: str | None, targets: list[Entity],
                    neighbors: list[Entity], coverage: dict,
                    ingested_source_id: str | None = None,
                    accepted_locators: dict[str, list[str]] | None = None) -> dict:
    return {
        "trigger": trigger,
        "ingested_source_id": ingested_source_id,
        "triggering_source_text": source_text or "",
        "accepted_source_locators": accepted_locators or {},
        "target_files": [entity_text(t) for t in targets],
        "neighborhood": [entity_text(n, full=False) for n in neighbors],
        "coverage_contract": coverage,
        "claim_status_vocabulary": CLAIM_STATUSES,
    }


def impact_payload(deltas: list[dict], explicit: list[dict], candidates: list[dict],
                   neighbor_entities: dict[str, Entity]) -> dict:
    def with_excerpt(items: list[dict]) -> list[dict]:
        out = []
        for it in items:
            ent = neighbor_entities.get(it["target"])
            out.append({**it, "excerpt": entity_text(ent, full=False) if ent else None})
        return out
    return {"deltas": deltas, "explicit": with_excerpt(explicit),
            "candidates": with_excerpt(candidates)}


def check_payload(packet_draft: dict, source_texts: dict[str, str],
                  duplicate_cands: list[dict], stale_cands: list[dict],
                  lineage_cands: list[dict], qualifier_diffs: dict[str, list[str]],
                  coverage: dict, corpus: list[CorpusSource] | None = None,
                  granted_raw_source_texts: dict[str, str] | None = None,
                  context_entities: list[Entity] | None = None,
                  review_context: ReviewContext = "full-kb") -> dict:
    return {
        "review_context": review_context,
        "packet_draft": packet_draft,
        "cited_source_texts": source_texts,
        "corpus_manifest": [item.model_dump(mode="json") for item in (corpus or [])],
        "granted_raw_source_texts": granted_raw_source_texts or {},
        "duplicate_candidates": duplicate_cands,
        "stale_candidates": stale_cands,
        "lineage_candidates": lineage_cands,
        "context_entities": [
            entity_text(entity, full=False) for entity in (context_entities or [])],
        "qualifier_diffs": qualifier_diffs,
        "coverage_contract": coverage,
        "claim_status_vocabulary": CLAIM_STATUSES,
    }


def adversary_payload(packet_draft: dict, source_texts: dict[str, str],
                      neighbors: list[Entity],
                      corpus: list[CorpusSource] | None = None,
                      granted_raw_source_texts: dict[str, str] | None = None,
                      review_context: ReviewContext = "full-kb") -> dict:
    return {
        "review_context": review_context,
        "packet_draft": packet_draft,
        "cited_source_texts": source_texts,
        "corpus_manifest": [item.model_dump(mode="json") for item in (corpus or [])],
        "granted_raw_source_texts": granted_raw_source_texts or {},
        "context_entities": [entity_text(n, full=False) for n in neighbors],
    }


def project_candidate_payload(candidate: ProposeOutput) -> dict:
    return {"candidate": candidate.model_dump(mode="json")}
