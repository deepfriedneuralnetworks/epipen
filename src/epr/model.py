"""The Epistemic PR packet schema — the product contract.

One deliberately small schema. A Packet is an immutable projection of a real
git change: what changed epistemically, its exact grounding, its bounded local
impact, the checks it was subjected to, and what remains unresolved. It never
contains a verdict: `suggested_disposition` is advice from a deterministic
ladder; the durable human decision lives in a separate DecisionRecord bound to
the packet's hash.

Accepted means "reviewed under this recorded protocol" — not "proven true".
"""

from __future__ import annotations

import hashlib
import json
from typing import Annotated, Literal, Optional

from pydantic import BaseModel, ConfigDict, StringConstraints, model_validator

SCHEMA_VERSION = "epr.v1"

Stance = Literal["supports", "contradicts", "qualifies", "mentions"]
ClaimStatus = Literal["established", "contested", "open", "refuted", "emerging", "superseded"]
Disposition = Literal["merge", "narrow", "request_changes", "open_issue"]
CheckFamily = Literal[
    "evidence_fidelity",
    "scope_preservation",
    "defeaters_independence",
    "local_impact",
    "coverage_resilience",
]
NonBlankText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
ClaimId = Annotated[str, StringConstraints(
    max_length=128, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


# --- trigger / provenance ---------------------------------------------------

class Trigger(Strict):
    kind: Literal["new_source", "correction", "audit", "question"]
    ref: Optional[str] = None       # url, source id, claim id — whatever initiated this
    note: str = ""                  # the human's framing question, verbatim


class RepoBinding(Strict):
    base_commit: str
    branch: str


class Usage(Strict):
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    cost_usd: Optional[float] = None    # None means unknown — never 0-for-unknown


class RunRecord(Strict):
    stage: str                      # propose | impact | check | adversary
    role: str                       # e.g. general-reviewer, scope-skeptic
    runner: str                     # claude-code | codex | openrouter | fake | manual
    model: Optional[str] = None
    prompt_version: str
    usage: Optional[Usage] = None


class Effort(Strict):
    tier: Literal["focused", "thorough", "adversarial"]
    check_passes: int
    adversary_passes: int
    hop_limit: int
    candidate_limit: int


class Scan(Strict):
    """Per-packet locality/coverage contract: what was and wasn't inspected."""
    roots: list[str]                # changed/target files the scan started from
    source_set: list[str]           # source ids whose text was available to reviewers
    hop_limit: int
    candidate_limit: int
    network: Literal["off", "allowed"] = "off"
    exclusions: list[str] = []      # regions deliberately not scanned
    parse_failures: list[str] = []  # files we tried and failed to parse


# --- the semantic diff ------------------------------------------------------

class BeforeAfter(Strict):
    before: Optional[str] = None
    after: Optional[str] = None


class EvidenceDelta(Strict):
    op: Literal["add", "remove", "restance"]
    source: str                     # source id, e.g. arxiv:1902.10186
    stance: Stance
    quote: NonBlankText             # verbatim excerpt — hard-checked against the source
    note: str = ""


class ClaimDelta(Strict):
    op: Literal["add", "modify", "retire"]  # retire = status change, never deletion
    claim_id: ClaimId
    statement: BeforeAfter = BeforeAfter()
    status: BeforeAfter = BeforeAfter()
    topic: Optional[NonBlankText] = None  # topic id; topic prose is never model-edited
    evidence: list[EvidenceDelta] = []
    qualifiers_changed: list[str] = []      # hedges/scope terms added or dropped
    rationale: str                          # why, as claims and evidence — not edited lines

    @model_validator(mode="after")
    def _ops_make_sense(self) -> "ClaimDelta":
        if self.op == "add" and not self.statement.after:
            raise ValueError("add requires statement.after")
        if self.op == "add" and (
                self.statement.before is not None or self.status.before is not None):
            raise ValueError("add cannot have statement.before or status.before")
        if self.op == "retire" and self.status.after not in ("refuted", "superseded"):
            raise ValueError("retire requires status.after (refuted/superseded)")
        return self


class SourceDelta(Strict):
    op: Literal["add", "amend"]
    source_id: str
    reliability: Optional[str] = None
    title: Optional[str] = None
    summary: str = ""               # the faithful-extract body to write/append
    note: str = ""                  # what the amendment changes and why


class NoChange(Strict):
    is_no_change: bool = True
    reason: str                     # grounded explanation — a first-class outcome


# --- grounding / impact -----------------------------------------------------

class Locator(Strict):
    file: str
    heading: Optional[str] = None


class Excerpt(Strict):
    source_id: str
    reliability: Optional[str] = None
    quote: NonBlankText
    locator: Locator
    why_relevant: str


class Corroboration(Strict):
    raised_by: list[str] = []       # roles/passes that raised this
    dissent: list[str] = []         # roles/passes that disagreed


class ImpactItem(Strict):
    target: str                     # claim:… | source:… | topic:…
    tier: Literal["explicit", "suggested"]  # explicit = deterministic link; suggested = model, provisional
    affected: Literal["yes", "no", "unclear"]
    relationship: str               # cites | cited-by | shared-topic | shared-source | model-proposed
    rationale: str
    confidence: Literal["high", "medium", "low"]
    corroboration: Corroboration = Corroboration()


# --- checks -----------------------------------------------------------------

class HardCheck(Strict):
    check: str
    family: CheckFamily
    status: Literal["pass", "fail"]
    detail: str = ""
    locations: list[str] = []


class ModelFinding(Strict):
    check: str
    family: CheckFamily
    target: str
    status: Literal["pass", "concern", "insufficient"]
    severity: Literal["blocking", "material", "minor"]
    allegation: str
    evidence_quote: str = ""
    smallest_fix: str = ""
    corroboration: Corroboration = Corroboration()


class Checks(Strict):
    hard: list[HardCheck] = []
    model: list[ModelFinding] = []


class Attack(Strict):
    target_delta: str               # claim_id (or "packet" for whole-change attacks)
    kind: Literal["refute", "missed_impact", "gaming"]
    argument: str
    evidence_quote: str = ""
    outcome: Literal["survived", "weakened", "refuted"]  # outcome of the PROPOSAL under attack
    raised_by: int = 1              # independent passes raising it; 1 = minority report, still shown


class Adversary(Strict):
    passes: int = 0
    attacks: list[Attack] = []
    strongest_alternative: str = ""  # the best case against merging, in one paragraph


class OpenQuestion(Strict):
    question: str
    would_resolve: str = ""


# --- the packet ---------------------------------------------------------------

class Packet(Strict):
    schema_version: Literal["epr.v1"] = SCHEMA_VERSION
    pr_id: str
    title: str
    trigger: Trigger
    repo: RepoBinding
    effort: Effort
    runs: list[RunRecord] = []
    scan: Scan

    deltas: list[ClaimDelta] = []
    source_deltas: list[SourceDelta] = []
    no_change: Optional[NoChange] = None

    grounding: list[Excerpt] = []
    impact: list[ImpactItem] = []
    checks: Checks = Checks()
    adversary: Adversary = Adversary()
    open_questions: list[OpenQuestion] = []
    suggested_disposition: Disposition

    @model_validator(mode="after")
    def _change_xor_nochange(self) -> "Packet":
        has_change = bool(self.deltas or self.source_deltas)
        if has_change and self.no_change is not None:
            raise ValueError("a packet is either a change or a no_change, not both")
        if not has_change and self.no_change is None:
            raise ValueError("a packet with no deltas must carry an explicit no_change")
        return self

    def canonical_json(self) -> str:
        return json.dumps(self.model_dump(mode="json"), sort_keys=True, ensure_ascii=False)

    def sha256(self) -> str:
        return hashlib.sha256(self.canonical_json().encode()).hexdigest()


# --- separate, hash-bound records --------------------------------------------

class DecisionRecord(Strict):
    """The durable human decision. Lives beside the packet, never inside it."""
    schema_version: Literal["epr.v1"] = SCHEMA_VERSION
    pr_id: str
    packet_sha256: str
    decision: Disposition
    by: str
    at: str                         # ISO timestamp, supplied by caller
    rationale: str = ""
    merge_commit: Optional[str] = None


class IssueRecord(Strict):
    """Epistemic debt, promoted from a packet. Written as kb/issues/<id>.md."""
    schema_version: Literal["epr.v1"] = SCHEMA_VERSION
    issue_id: str
    opened_by: str                  # pr_id
    packet_sha256: str
    targets: list[str] = []
    question: str
    would_resolve: str = ""
    status: Literal["open", "closed"] = "open"


# --- KB coverage contract (kb/coverage.yaml) ----------------------------------

class CoverageRule(Strict):
    applies_to: str                 # e.g. "status=established"
    min_supporting: int = 1
    min_reliability: Optional[str] = None   # e.g. "peer-reviewed"


class CoverageContract(Strict):
    scope: list[str] = []           # topic ids this KB claims to cover
    rules: list[CoverageRule] = []
