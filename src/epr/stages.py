"""Stage contracts: (prompt, input bundle, output schema) per pipeline stage.

The prompt files under prompts/ are the single source of truth — the Python
pipeline, the Claude Code skill, and the Codex AGENTS.md all reference the
same text. Prompt versions are content hashes, so a packet's RunRecords pin
exactly which instructions produced each output.
"""

from __future__ import annotations

import hashlib
import os
import re
from pathlib import Path
from typing import Literal, Optional

from pydantic import model_validator

from .kb import KB, Entity
from .model import (Attack, CheckFamily, ClaimDelta, Excerpt, NoChange,
                    OpenQuestion, SourceDelta, Strict)

PROMPTS_DIR = Path(os.environ.get("EPR_PROMPTS", Path(__file__).parents[2] / "prompts"))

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


class CheckPassOutput(Strict):
    findings: list[FindingOut] = []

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


class BaselineReview(Strict):
    review_markdown: str
    recommendation: Literal["merge", "request changes", "reject"]


# --- payload builders ------------------------------------------------------------

MAX_NEIGHBOR_CHARS = 2500


def entity_text(e: Entity, full: bool = True) -> dict:
    body = e.body if full else e.body[:MAX_NEIGHBOR_CHARS]
    return {"kind": e.kind, "id": e.id, "path": e.path, "front": e.front, "body": body}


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
                  coverage: dict) -> dict:
    return {
        "packet_draft": packet_draft,
        "cited_source_texts": source_texts,
        "duplicate_candidates": duplicate_cands,
        "stale_candidates": stale_cands,
        "lineage_candidates": lineage_cands,
        "qualifier_diffs": qualifier_diffs,
        "coverage_contract": coverage,
    }


def adversary_payload(packet_draft: dict, source_texts: dict[str, str],
                      neighbors: list[Entity]) -> dict:
    return {
        "packet_draft": packet_draft,
        "cited_source_texts": source_texts,
        "neighborhood": [entity_text(n, full=False) for n in neighbors],
    }
