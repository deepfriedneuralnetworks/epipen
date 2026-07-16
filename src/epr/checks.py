"""Deterministic checks — pure functions from KB state to findings.

Code owns recall and arithmetic; models own judgment. Everything here is
reproducible from bytes: quote verification, link resolution, lint rules,
duplicate/stale CANDIDATE generation (adjudicated later by model passes), and
coverage-contract arithmetic. No model call ever happens in this module.
"""

from __future__ import annotations

import re
from pathlib import Path

from . import kb as kbmod
from .kb import KB
from .model import ClaimDelta, CoverageContract, HardCheck, SourceDelta

RELIABILITY_ORDER = ["anecdotal", "blog", "vendor", "model-card", "preprint", "peer-reviewed"]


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
                    raw_dir: Path | None = None) -> list[HardCheck]:
    """All deterministic checks against the head (post-apply) KB state.
    Every check reports explicitly — pass rows are kept, silence is nothing."""
    out: list[HardCheck] = []
    out += check_schema_valid(head, touched_paths)
    out += check_links_resolve(head, base, claim_deltas)
    out += check_quotes_verbatim(head, claim_deltas, raw_dir)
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
              else "all references introduced by this change resolve")
    if inherited:
        detail += f" (pre-existing debt, not blocking: {'; '.join(inherited)})"
    return [HardCheck(
        check="links-resolve", family="evidence_fidelity",
        status="fail" if introduced else "pass",
        detail=detail,
        locations=introduced,
    )]


def check_quotes_verbatim(head: KB, deltas: list[ClaimDelta],
                          raw_dir: Path | None) -> list[HardCheck]:
    """Every evidence quote must appear (normalized) in the cited source —
    the raw ingested text when available, else the source record."""
    misses: list[str] = []
    checked = 0
    for d in deltas:
        for e in d.evidence:
            if e.op == "remove":
                continue
            checked += 1
            hay = ""
            if raw_dir:
                raw = raw_dir / f"{kbmod.sanitize_source_id(e.source)}.txt"
                if raw.exists():
                    hay = raw.read_text()
            if not hay:
                src = head.get("source", e.source)
                hay = (src.body + "\n" + str(src.front)) if src else ""
            if _norm(e.quote) not in _norm(hay):
                misses.append(f"{d.claim_id} <- {e.source}: \"{e.quote[:60]}…\"")
    return [HardCheck(
        check="quote-verbatim", family="evidence_fidelity",
        status="fail" if misses else "pass",
        detail=f"quote not found in cited source: {'; '.join(misses)}" if misses else
               f"{checked} quote(s) verified against cited sources",
        locations=misses,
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
    """Files changed on the branch must be exactly the files derivable from
    the deltas — the semantic diff and the file diff can never disagree."""
    expected = {f"claims/{d.claim_id}.md" for d in claim_deltas}
    expected |= {f"sources/{kbmod.sanitize_source_id(d.source_id)}.md" for d in source_deltas}
    extra = [p for p in touched if p not in expected and not p.startswith("sources/raw/")]
    missing = [p for p in sorted(expected) if p not in touched]
    bad = [f"undeclared: {p}" for p in extra] + [f"declared but untouched: {p}" for p in missing]
    return [HardCheck(
        check="diff-hygiene", family="coverage_resilience",
        status="fail" if bad else "pass",
        detail="; ".join(bad) if bad else "file diff exactly matches the semantic deltas",
        locations=bad,
    )]


def check_coverage(head: KB, deltas: list[ClaimDelta],
                   contract: CoverageContract | None) -> list[HardCheck]:
    if not contract or not contract.rules:
        return [HardCheck(check="coverage-contract", family="coverage_resilience",
                          status="pass", detail="no coverage contract declared")]
    floor = {r: i for i, r in enumerate(RELIABILITY_ORDER)}
    violations: list[str] = []
    for d in deltas:
        ent = head.get("claim", d.claim_id)
        if not ent:
            continue
        status = str(ent.front.get("status"))
        for rule in contract.rules:
            key, _, val = rule.applies_to.partition("=")
            if key.strip() != "status" or val.strip() != status:
                continue
            supporting = [e for e in (ent.front.get("evidence") or [])
                          if e.get("stance") == "supports"]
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
               "declared evidence-standard rules satisfied",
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
    b = {t for t in re.findall(r"[\w~×%-]+", (before or "").lower()) if t in hedges}
    a = {t for t in re.findall(r"[\w~×%-]+", (after or "").lower()) if t in hedges}
    out = [f"dropped:{t}" for t in sorted(b - a)] + [f"added:{t}" for t in sorted(a - b)]
    return out
