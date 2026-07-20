"""Deterministic checks — pure functions from KB state to findings.

Code owns recall and arithmetic; models own judgment. Everything here is
reproducible from bytes: quote verification, link resolution, lint rules,
duplicate/stale CANDIDATE generation (adjudicated later by model passes), and
coverage-contract arithmetic. No model call ever happens in this module.
"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path
from typing import get_args

from . import kb as kbmod
from .kb import KB
from .model import (ClaimDelta, ClaimStatus, CoverageContract, Excerpt,
                    HardCheck, SourceDelta)

# The claim statuses this contract defines. Anything else is not a status.
CLAIM_STATUSES = frozenset(get_args(ClaimStatus))

# Ranked weakest to strongest for coverage arithmetic. `institutional` and
# `institutional-review` sit above preprint and below peer-reviewed: an expert
# committee document (an AHA scientific advisory, a CERN SPC safety review) is
# stronger than an unreviewed preprint but is a synthesis rather than an
# independently refereed result. Ordering only ever enters `check_coverage` as a
# relative comparison, so inserting a tier below `peer-reviewed` leaves every
# committed rule (all of which require `peer-reviewed`) deciding exactly as before.
RELIABILITY_ORDER = [
    "anecdotal", "blog", "vendor", "model-card", "preprint",
    "institutional", "institutional-review", "peer-reviewed",
]


def _norm(text: str) -> str:
    """Whitespace/markup-normalize for quote matching: markdown emphasis,
    smart quotes, and line wrapping must not defeat a faithful quote."""
    text = re.sub(r"[*_`]", "", text)
    text = text.replace("“", '"').replace("”", '"').replace("’", "'")
    text = text.replace("—", "-").replace("–", "-")
    return re.sub(r"\s+", " ", text).strip().lower()


def run_hard_checks(head: KB, base: KB, claim_deltas: list[ClaimDelta],
                    source_deltas: list[SourceDelta], touched_paths: list[str],
                    coverage: CoverageContract | None,
                    raw_dir: Path | None = None,
                    grounding: list[Excerpt] | None = None) -> list[HardCheck]:
    """All deterministic checks against the head (post-apply) KB state.
    Every check reports explicitly — pass rows are kept, silence is nothing."""
    out: list[HardCheck] = []
    out += check_schema_valid(head, touched_paths)
    out += check_links_resolve(head, base, claim_deltas)
    out += check_quotes_verbatim(head, claim_deltas, raw_dir, grounding, base=base)
    out += check_status_lints(head, claim_deltas)
    out += check_diff_hygiene(touched_paths, claim_deltas, source_deltas)
    out += check_coverage(head, claim_deltas, coverage)
    return out


# --- family: evidence_fidelity -----------------------------------------------

def check_schema_valid(head: KB, touched: list[str]) -> list[HardCheck]:
    bad = [p for p in head.parse_failures if p in touched]
    return [HardCheck(
        check="frontmatter-valid", family="evidence_fidelity",
        status="fail" if bad else "pass",
        detail=f"unparseable frontmatter: {', '.join(bad)}" if bad else
               f"{len(touched)} touched file(s) parse cleanly",
        locations=bad,
    )]


def check_links_resolve(head: KB, base: KB, deltas: list[ClaimDelta]) -> list[HardCheck]:
    """Fail only on dangling references INTRODUCED by this change. Pre-existing
    dangling refs are the KB's standing debt — reported, never blocking (a PR
    that touches an old claim must not inherit its neighborhood's problems)."""
    introduced: list[str] = []
    inherited: list[str] = []
    for d in deltas:
        ent = head.get("claim", d.claim_id)
        if not ent:
            introduced.append(f"claim:{d.claim_id} (missing after apply)")
            continue
        base_ent = base.get("claim", d.claim_id)
        base_links = base_ent.links() if base_ent else set()
        for kind, ref in ent.links():
            if kind == "topic":
                continue  # topic stubs may legitimately lag; impact covers them
            if head.get(kind, ref):
                continue
            label = f"{ent.path} -> {kind}:{ref}"
            if (kind, ref) in base_links and not base.get(kind, ref):
                inherited.append(label)
            else:
                introduced.append(label)
    detail = (f"introduced dangling references: {'; '.join(introduced)}" if introduced
              else "all non-topic references introduced by this change resolve")
    if inherited:
        detail += f" (pre-existing debt, not blocking: {'; '.join(inherited)})"
    return [HardCheck(
        check="links-resolve", family="evidence_fidelity",
        status="fail" if introduced else "pass",
        detail=detail,
        locations=introduced,
    )]


def _source_material(head: KB, source_id: str,
                     raw_dir: Path | None) -> tuple[str, set[str]]:
    """Return the strongest available source bytes and valid locator paths."""
    ent = head.get("source", source_id)
    accepted = {ent.path} if ent else set()
    raw = raw_dir / f"{kbmod.sanitize_source_id(source_id)}.txt" if raw_dir else None
    if raw and raw.exists():
        try:
            accepted.add(raw.relative_to(head.root).as_posix())
        except ValueError:
            accepted.add(raw.name)
        return raw.read_text(), accepted
    if ent:
        return ent.body + "\n" + str(ent.front), accepted
    return "", accepted


def _locator_matches(locator: str, accepted: set[str]) -> bool:
    locator = locator.removeprefix("./")
    return locator in accepted


def check_quotes_verbatim(head: KB, deltas: list[ClaimDelta],
                          raw_dir: Path | None,
                          grounding: list[Excerpt] | None = None, *,
                          base: KB | None = None) -> list[HardCheck]:
    """Bind added/restanced quotes to sources and removals to base claim edges.

    Raw ingested bytes take precedence over the model-authored source record.
    Grounding locators must also name that source's record or raw-text file.
    """
    misses: list[str] = []
    bad_bindings: list[str] = []
    checked = 0
    for d in deltas:
        for e in d.evidence:
            checked += 1
            if e.op == "remove":
                existing = base.get("claim", d.claim_id) if base else None
                edges = (existing.front.get("evidence") or []) if existing else []
                hay = "\n".join(
                    str(edge.get("quote", "")) for edge in edges
                    if edge.get("source") == e.source)
            else:
                hay, _ = _source_material(head, e.source, raw_dir)
            if _norm(e.quote) not in _norm(hay):
                relation = "base claim edge" if e.op == "remove" else "cited source"
                misses.append(
                    f"{d.claim_id} <- {e.source} ({relation}): \"{e.quote[:60]}…\"")
    for excerpt in grounding or []:
        checked += 1
        hay, accepted = _source_material(head, excerpt.source_id, raw_dir)
        if _norm(excerpt.quote) not in _norm(hay):
            misses.append(
                f"grounding <- {excerpt.source_id}: \"{excerpt.quote[:60]}…\"")
        if not _locator_matches(excerpt.locator.file, accepted):
            bad_bindings.append(
                f"{excerpt.source_id} located at {excerpt.locator.file!r}; "
                f"expected one of {sorted(accepted) or ['<missing source>']}")
    problems = misses + bad_bindings
    return [HardCheck(
        check="quote-verbatim", family="evidence_fidelity",
        status="fail" if problems else "pass",
        detail=("; ".join(
            ([f"quote not found in cited source: {'; '.join(misses)}"] if misses else []) +
            ([f"grounding locator/source mismatch: {'; '.join(bad_bindings)}"]
             if bad_bindings else [])) if problems else
                f"{checked} evidence/grounding quote(s) verified against bound material"),
        locations=problems,
    )]


# --- family: coverage_resilience (lints + arithmetic + hygiene) ----------------

def check_status_lints(head: KB, deltas: list[ClaimDelta]) -> list[HardCheck]:
    problems: list[str] = []
    for d in deltas:
        ent = head.get("claim", d.claim_id)
        if not ent:
            continue
        evidence = ent.front.get("evidence") or []
        status = ent.front.get("status")
        stances = [e.get("stance") for e in evidence]
        # The status vocabulary is recall, not judgment, so code owns it. A live
        # review proposed `contested` -> `provisional`, which is not a status
        # this contract defines; nothing caught it, and merging would have
        # written a seventh status into the knowledge base — one that every
        # coverage rule keyed on `status=established` would then silently skip.
        if status is not None and str(status) not in CLAIM_STATUSES:
            problems.append(
                f"{d.claim_id}: status {str(status)!r} is not one of "
                f"{', '.join(sorted(CLAIM_STATUSES))}")
        if status == "established" and "supports" not in stances:
            problems.append(f"{d.claim_id}: established without supporting evidence")
        if "contradicts" in stances:
            res = ent.front.get("resolution") or {}
            if status not in ("contested", "refuted") and not (res.get("summary") or "").strip():
                problems.append(f"{d.claim_id}: contradicting evidence but no resolution text")
    return [HardCheck(
        check="status-evidence-lint", family="coverage_resilience",
        status="fail" if problems else "pass",
        detail="; ".join(problems) if problems else "status fields consistent with evidence stances",
        locations=problems,
    )]


def check_diff_hygiene(touched: list[str], claim_deltas: list[ClaimDelta],
                       source_deltas: list[SourceDelta]) -> list[HardCheck]:
    """Semantic paths must match the deltas; raw-source inputs are allowed."""
    expected = {f"claims/{d.claim_id}.md" for d in claim_deltas}
    expected |= {f"sources/{kbmod.sanitize_source_id(d.source_id)}.md" for d in source_deltas}
    extra = [p for p in touched if p not in expected and not p.startswith("sources/raw/")]
    missing = [p for p in sorted(expected) if p not in touched]
    bad = [f"undeclared: {p}" for p in extra] + [f"declared but untouched: {p}" for p in missing]
    return [HardCheck(
        check="diff-hygiene", family="coverage_resilience",
        status="fail" if bad else "pass",
        detail="; ".join(bad) if bad else
               "semantic paths match deltas; any extra paths are raw source inputs",
        locations=bad,
    )]


def check_coverage(head: KB, deltas: list[ClaimDelta],
                   contract: CoverageContract | None) -> list[HardCheck]:
    floor = {r: i for i, r in enumerate(RELIABILITY_ORDER)}
    rules = contract.rules if contract else []
    violations: list[str] = []
    for d in deltas:
        ent = head.get("claim", d.claim_id)
        if not ent:
            continue
        status = str(ent.front.get("status"))
        evidence = ent.front.get("evidence") or []
        counts = Counter(str(edge.get("source", "")) for edge in evidence)
        duplicates = sorted(s for s, count in counts.items() if s and count > 1)
        by_source = {str(edge["source"]): edge for edge in evidence if edge.get("source")}
        if duplicates:
            violations.append(f"{d.claim_id}: duplicate evidence edge(s): {', '.join(duplicates)}")
        for rule in rules:
            key, _, val = rule.applies_to.partition("=")
            if key.strip() != "status" or val.strip() != status:
                continue
            supporting = [e for e in by_source.values() if e.get("stance") == "supports"]
            if len(supporting) < rule.min_supporting:
                violations.append(
                    f"{d.claim_id}: {status} needs ≥{rule.min_supporting} supporting "
                    f"source(s), has {len(supporting)}")
            if rule.min_reliability:
                need = floor.get(rule.min_reliability, 0)
                ok = any(
                    floor.get(str((head.get("source", e.get("source")) or _none()).front.get(
                        "reliability", "anecdotal")), 0) >= need
                    for e in supporting)
                if supporting and not ok:
                    violations.append(
                        f"{d.claim_id}: {status} needs a source ≥{rule.min_reliability}")
    return [HardCheck(
        check="coverage-contract", family="coverage_resilience",
        status="fail" if violations else "pass",
        detail="; ".join(violations) if violations else
               ("declared evidence-standard rules satisfied" if rules else
                "no coverage contract declared; evidence edges are unique"),
        locations=violations,
    )]


class _none:
    front: dict = {}


# --- candidate generators (model adjudicates; these never fail on their own) ---

def duplicate_candidates(head: KB, deltas: list[ClaimDelta], threshold: float = 0.5) -> list[dict]:
    """Token-overlap near-duplicate candidates for added/modified statements."""
    stop = {"the", "a", "an", "of", "to", "in", "is", "are", "and", "or", "for", "with", "on", "not", "it"}
    out = []
    for d in deltas:
        stmt = d.statement.after or ""
        toks = {t for t in re.findall(r"[a-z0-9-]+", stmt.lower()) if t not in stop}
        if not toks:
            continue
        for other in head.claims():
            if other.id == d.claim_id:
                continue
            otoks = {t for t in re.findall(r"[a-z0-9-]+", str(other.front.get("statement", "")).lower())
                     if t not in stop}
            if not otoks:
                continue
            overlap = len(toks & otoks) / len(toks | otoks)
            if overlap >= threshold:
                out.append({"claim_id": d.claim_id, "duplicate_of": other.id,
                            "overlap": round(overlap, 2),
                            "other_statement": other.front.get("statement", "")})
    return out


def stale_candidates(head: KB, source_deltas: list[SourceDelta]) -> list[dict]:
    """Amended/weakened source -> downstream claims citing it are stale candidates."""
    out = []
    for d in source_deltas:
        if d.op != "amend":
            continue
        for ent in head.backlinks("source", d.source_id):
            if ent.kind == "claim":
                out.append({"source_id": d.source_id, "claim_id": ent.id,
                            "claim_status": ent.front.get("status"),
                            "amendment": d.note or d.summary})
    return out


def lineage_candidates(head: KB, deltas: list[ClaimDelta]) -> list[dict]:
    """Pairs of cited sources that share lineage signals (cross-references or
    overlapping authors) — candidates for the independence check."""
    out = []
    for d in deltas:
        ent = head.get("claim", d.claim_id)
        if not ent:
            continue
        cited = [e.get("source") for e in (ent.front.get("evidence") or [])]
        srcs = [(sid, head.get("source", sid)) for sid in cited]
        for i, (id_a, a) in enumerate(srcs):
            for id_b, b in srcs[i + 1:]:
                # a missing record can still be implicated by the other's metadata
                fa = a.front if a else {}
                fb = b.front if b else {}
                if not fa and not fb:
                    continue
                signals = []
                if id_b in (fa.get("references_relevant") or []) or \
                   id_a in (fb.get("references_relevant") or []):
                    signals.append("cross-referenced")
                authors_a = {x.split(",")[0].strip() for x in (fa.get("authors") or [])}
                authors_b = {x.split(",")[0].strip() for x in (fb.get("authors") or [])}
                if authors_a & authors_b:
                    signals.append(f"shared-authors:{','.join(sorted(authors_a & authors_b))}")
                if signals:
                    out.append({"claim_id": d.claim_id, "source_a": id_a, "source_b": id_b,
                                "signals": signals})
    return out


def qualifier_diff(before: str | None, after: str | None) -> list[str]:
    """Hedge/scope tokens present in before but dropped in after (and vice
    versa) — a hard assist for the scope-preservation model check."""
    hedges = {"may", "might", "can", "could", "some", "often", "typically", "up",
              "approximately", "about", "estimated", "in-principle", "suggests",
              "likely", "partially", "sometimes", "generally", "roughly", "~"}
    b = {t for t in re.findall(r"~|[\w×%-]+", (before or "").lower()) if t in hedges}
    a = {t for t in re.findall(r"~|[\w×%-]+", (after or "").lower()) if t in hedges}
    out = [f"dropped:{t}" for t in sorted(b - a)] + [f"added:{t}" for t in sorted(a - b)]
    return out
