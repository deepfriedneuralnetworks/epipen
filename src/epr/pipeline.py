"""Pipeline orchestration: effort tiers, stage sequencing, finding grouping
with corroboration/dissent, adversary promotion, and the disposition ladder.

Aggregation is corroboration signal, never merge authority. Model findings can
suggest narrow/request-changes/open-issue — the deterministic ladder turns
them into a *suggestion*; only the human DecisionRecord is durable.
"""

from __future__ import annotations

import yaml

from dataclasses import dataclass, field
from pathlib import Path

from . import checks as C
from . import gitops, kb as kbmod, stages
from .model import (Adversary, Attack, Checks, Corroboration, CoverageContract,
                    Effort, ImpactItem, ModelFinding, Packet, RepoBinding,
                    RunRecord, Scan, Trigger)
from .runner import Runner, RunnerResult

EFFORT = {
    "focused":     Effort(tier="focused", check_passes=1, adversary_passes=0,
                          hop_limit=1, candidate_limit=8),
    "thorough":    Effort(tier="thorough", check_passes=3, adversary_passes=1,
                          hop_limit=1, candidate_limit=16),
    "adversarial": Effort(tier="adversarial", check_passes=5, adversary_passes=3,
                          hop_limit=2, candidate_limit=32),
}


@dataclass
class PRContext:
    """Everything needed to bind one pipeline run to its branch and artifacts."""
    work_kb: Path
    run_dir: Path
    pr_id: str
    title: str
    trigger: Trigger
    effort: Effort
    base_commit: str
    runs: list[RunRecord] = field(default_factory=list)
    target_refs: list[tuple[str, str]] = field(default_factory=list)


def _record(ctx: PRContext, stage: str, role: str, runner: Runner,
            result: RunnerResult, prompt_name: str) -> dict:
    ctx.runs.append(RunRecord(stage=stage, role=role, runner=runner.kind,
                              model=result.model, usage=result.usage,
                              prompt_version=stages.prompt_version(
                                  prompt_name,
                                  role if prompt_name == "check" else None)))
    return result.output


def load_coverage(work_kb: Path) -> CoverageContract:
    f = work_kb / "coverage.yaml"
    if not f.exists():
        return CoverageContract()
    return CoverageContract.model_validate(yaml.safe_load(f.read_text()) or {})


def run_propose(ctx: PRContext, runner: Runner, *, challenge: bool = False,
                source_text: str | None = None,
                targets: list[tuple[str, str]] | None = None,
                expected_source_id: str | None = None,
                raw_source_ids: set[str] | None = None) -> stages.ProposeOutput:
    """Stage 1: model proposes deltas; code applies them and commits."""
    base_kb = kbmod.load(ctx.work_kb)
    target_entities = [e for k, i in (targets or []) if (e := base_kb.get(k, i))]
    ctx.target_refs = [(entity.kind, entity.id) for entity in target_entities]
    neighbor_ids, _, _ = kbmod.neighborhood(
        base_kb, base_kb, targets or [], 1, ctx.effort.candidate_limit)
    neighbors = [e for n in neighbor_ids
                 if (e := base_kb.get(*n.target.split(":", 1)))]
    locator_ids = set(raw_source_ids or ())
    if expected_source_id:
        locator_ids.add(expected_source_id)
    accepted_locators: dict[str, list[str]] = {}
    for entity in [*target_entities, *neighbors]:
        if entity.kind != "source":
            continue
        locators = [entity.path]
        raw_path = f"sources/raw/{kbmod.sanitize_source_id(entity.id)}.txt"
        if (ctx.work_kb / raw_path).is_file():
            locators.append(raw_path)
        accepted_locators[entity.id] = locators
    for source_id in sorted(locator_ids):
        stem = kbmod.sanitize_source_id(source_id)
        accepted_locators[source_id] = [
            f"sources/{stem}.md", f"sources/raw/{stem}.txt"]
    payload = stages.propose_payload(
        ctx.trigger.model_dump(mode="json"), source_text,
        target_entities, neighbors[:12],
        yaml.safe_load((ctx.work_kb / "coverage.yaml").read_text() or "{}") or {},
        ingested_source_id=expected_source_id,
        accepted_locators=accepted_locators)
    prompt_name = "challenge" if challenge else "propose"
    result = runner.run("propose", "proposer", stages.prompt_text(prompt_name),
                        payload, stages.ProposeOutput)
    out = stages.ProposeOutput.model_validate(
        _record(ctx, "propose", "proposer", runner, result, prompt_name))
    raw_dir = ctx.work_kb / "sources" / "raw"
    unbound = sorted(
        d.source_id for d in out.source_deltas
        if d.op == "add" and not base_kb.get("source", d.source_id)
        and not (raw_dir / f"{kbmod.sanitize_source_id(d.source_id)}.txt").is_file())
    if unbound:
        raise ValueError("new source(s) lack raw bytes: " + ", ".join(unbound))
    if expected_source_id:
        _validate_source_binding(base_kb, out, expected_source_id)
    out = out.model_copy(update={
        "deltas": kbmod.hydrate_claim_befores(base_kb, out.deltas),
    })
    if out.deltas or out.source_deltas:
        kbmod.apply(ctx.work_kb, out.deltas, out.source_deltas)
        gitops.commit_all(ctx.work_kb, f"epr: {ctx.title}")
    return out


def _validate_source_binding(base_kb: kbmod.KB, out: stages.ProposeOutput,
                             expected_source_id: str) -> None:
    """Keep the new-evidence door bound to the bytes it actually ingested.
    Other new sources must enter through their own ingestion event.
    """
    referenced = {g.source_id for g in out.grounding}
    referenced |= {e.source for d in out.deltas for e in d.evidence}
    referenced |= {d.source_id for d in out.source_deltas}
    if expected_source_id not in referenced:
        raise ValueError(
            f"proposal is not bound to ingested source {expected_source_id!r}")

    unexpected_new = sorted(
        d.source_id for d in out.source_deltas
        if d.source_id != expected_source_id
        and base_kb.get("source", d.source_id) is None)
    if unexpected_new:
        raise ValueError(
            "proposal adds source(s) without ingested raw bytes: "
            + ", ".join(unexpected_new))

    has_change = bool(out.deltas or out.source_deltas)
    expected_exists = base_kb.get("source", expected_source_id) is not None
    has_expected_delta = any(
        d.source_id == expected_source_id for d in out.source_deltas)
    if has_change and not expected_exists and not has_expected_delta:
        raise ValueError(
            f"new source {expected_source_id!r} needs a source_delta before use")


def run_review(ctx: PRContext, runner: Runner, proposal: stages.ProposeOutput,
               raw_dir: Path | None = None) -> Packet:
    """Stages 2–6: deterministic build, impact, model checks, adversary,
    aggregation + disposition. Returns the final (unwritten) packet."""
    work = ctx.work_kb
    base_kb = kbmod.load_at(work, ctx.base_commit)
    head_kb = kbmod.load(work)
    touched = gitops.changed_paths(work, ctx.base_commit)
    coverage = load_coverage(work)

    changed = [("claim", d.claim_id) for d in proposal.deltas] + \
              [("source", d.source_id) for d in proposal.source_deltas]
    review_roots = changed or ctx.target_refs

    # stage 2: deterministic packet build
    explicit_n, candidate_n, truncated = kbmod.neighborhood(
        base_kb, head_kb, review_roots,
        ctx.effort.hop_limit, ctx.effort.candidate_limit)
    hard = C.run_hard_checks(head_kb, base_kb, proposal.deltas,
                             proposal.source_deltas, touched, coverage, raw_dir,
                             grounding=proposal.grounding)
    dup_c = C.duplicate_candidates(head_kb, proposal.deltas)
    stale_c = C.stale_candidates(head_kb, proposal.source_deltas)
    lineage_c = C.lineage_candidates(head_kb, proposal.deltas)
    qual_d = {d.claim_id: q for d in proposal.deltas
              if (q := C.qualifier_diff(d.statement.before, d.statement.after))}
    source_texts = _cited_source_texts(
        head_kb, proposal, raw_dir,
        claim_ids=[entity_id for kind, entity_id in review_roots if kind == "claim"])

    scan = Scan(
        roots=[f"{k}:{i}" for k, i in review_roots],
        source_set=sorted(source_texts),
        hop_limit=ctx.effort.hop_limit, candidate_limit=ctx.effort.candidate_limit,
        network="off",
        exclusions=([f"{truncated} ranked candidates beyond limit"] if truncated else []),
        parse_failures=head_kb.parse_failures,
    )

    draft = {
        "deltas": [d.model_dump(mode="json") for d in proposal.deltas],
        "source_deltas": [d.model_dump(mode="json") for d in proposal.source_deltas],
        "grounding": [g.model_dump(mode="json") for g in proposal.grounding],
        "no_change": proposal.no_change.model_dump(mode="json") if proposal.no_change else None,
        "trigger": ctx.trigger.model_dump(mode="json"),
    }
    if not changed:
        draft["targets"] = [
            stages.entity_text(entity)
            for kind, entity_id in ctx.target_refs
            if (entity := head_kb.get(kind, entity_id))
        ]
    # stage 3: impact adjudication (skip when nothing changed)
    impact_items: list[ImpactItem] = []
    if changed:
        ents = {f"{e.kind}:{e.id}": e for e in head_kb.entities.values()}
        payload = stages.impact_payload(
            draft["deltas"],
            [{"target": n.target, "relationship": n.relationship} for n in explicit_n],
            [{"target": n.target, "relationship": n.relationship} for n in candidate_n],
            ents)
        result = runner.run("impact", "impact", stages.prompt_text("impact"),
                            payload, stages.ImpactOutput)
        out = stages.ImpactOutput.model_validate(
            _record(ctx, "impact", "impact", runner, result, "impact"))
        impact_items = _merge_impact(explicit_n, candidate_n, out)

    # stage 4: N independent model-check passes with distinct roles
    findings_raw: list[tuple[str, stages.FindingOut]] = []
    roles = stages.CHECK_ROLES[:max(1, ctx.effort.check_passes)]
    payload = stages.check_payload(draft, source_texts, dup_c, stale_c,
                                   lineage_c, qual_d,
                                   coverage.model_dump(mode="json"))
    for i, role in enumerate(roles):
        result = runner.run("check", role, stages.prompt_text("check", role=role),
                            payload, stages.CheckPassOutput, pass_index=i)
        out = stages.CheckPassOutput.model_validate(
            _record(ctx, "check", role, runner, result, "check"))
        findings_raw += [(role, f) for f in out.findings]
    model_findings = _group_findings(findings_raw, len(roles))

    # stage 5: adversary passes
    adversary = Adversary()
    if ctx.effort.adversary_passes and changed:
        neighbors = [head_kb.get(*n.target.split(":", 1)) for n in explicit_n]
        payload = stages.adversary_payload(draft, source_texts,
                                           [n for n in neighbors if n][:12])
        attacks: list[tuple[str, Attack]] = []
        strongest = ""
        for i in range(ctx.effort.adversary_passes):
            role = f"adversary-{i+1}"
            result = runner.run("adversary", role,
                                stages.prompt_text("adversary"), payload,
                                stages.AdversaryOutput, pass_index=i)
            out = stages.AdversaryOutput.model_validate(
                _record(ctx, "adversary", role, runner, result, "adversary"))
            attacks += [(role, attack) for attack in out.attacks]
            strongest = strongest or out.strongest_alternative
        adversary = Adversary(passes=ctx.effort.adversary_passes,
                              attacks=_dedupe_attacks(attacks),
                              strongest_alternative=strongest)

    # stage 6: aggregate + suggested disposition
    checks = Checks(hard=hard, model=model_findings)
    disposition = suggest_disposition(checks, adversary, impact_items, proposal)

    return Packet(
        pr_id=ctx.pr_id, title=ctx.title, trigger=ctx.trigger,
        repo=RepoBinding(base_commit=ctx.base_commit, branch=f"epr/{ctx.pr_id}"),
        effort=ctx.effort, runs=ctx.runs, scan=scan,
        deltas=proposal.deltas, source_deltas=proposal.source_deltas,
        no_change=proposal.no_change, grounding=proposal.grounding,
        impact=impact_items, checks=checks, adversary=adversary,
        open_questions=proposal.open_questions,
        suggested_disposition=disposition,
    )


def _cited_source_texts(head_kb: kbmod.KB, proposal: stages.ProposeOutput,
                        raw_dir: Path | None,
                        claim_ids: list[str] | None = None) -> dict[str, str]:
    ids = {e.source for d in proposal.deltas for e in d.evidence}
    ids |= {g.source_id for g in proposal.grounding}
    ids |= {d.source_id for d in proposal.source_deltas}
    changed_claim_ids = {delta.claim_id for delta in proposal.deltas}
    changed_claim_ids.update(claim_ids or [])
    for claim_id in changed_claim_ids:
        claim = head_kb.get("claim", claim_id)
        if claim:
            ids |= {
                str(edge["source"])
                for edge in claim.front.get("evidence", [])
                if edge.get("source")
            }
    out = {}
    for sid in sorted(ids):
        text = ""
        if raw_dir and (raw_dir / f"{kbmod.sanitize_source_id(sid)}.txt").exists():
            text = (raw_dir / f"{kbmod.sanitize_source_id(sid)}.txt").read_text()
        elif (ent := head_kb.get("source", sid)):
            text = ent.body
        out[sid] = text
    return out


def _merge_impact(explicit, candidates, out: stages.ImpactOutput) -> list[ImpactItem]:
    judged = {j.target: j for j in out.items}
    items: list[ImpactItem] = []
    for tier, pool in (("explicit", explicit), ("suggested", candidates)):
        for n in pool:
            j = judged.get(n.target)
            items.append(ImpactItem(
                target=n.target, tier=tier,
                affected=(j.affected if j and j.affected in ("yes", "no", "unclear")
                          else "unclear"),
                relationship=n.relationship,
                rationale=(j.rationale if j else "not adjudicated by the model pass"),
                confidence=(j.confidence if j and j.confidence in ("high", "medium", "low")
                            else "low"),
            ))
    for s in out.suggested:
        items.append(ImpactItem(
            target=s.target, tier="suggested", affected="unclear",
            relationship="model-proposed", rationale=s.rationale,
            confidence=s.confidence if s.confidence in ("high", "medium", "low") else "low"))
    # affected first, then unclear, then the visible "no" boundary
    order = {"yes": 0, "unclear": 1, "no": 2}
    items.sort(key=lambda i: (order[i.affected], i.tier != "explicit"))
    return items


def _group_findings(raw: list[tuple[str, stages.FindingOut]],
                    n_passes: int) -> list[ModelFinding]:
    """Group by (check, family, target). Corroboration = who raised a concern;
    dissent = who examined the same family and reported pass. Majority is a
    signal shown to the human — never authority."""
    concerns: dict[tuple, ModelFinding] = {}
    family_passers: dict[str, set[str]] = {}
    for role, f in raw:
        if f.status == "pass":
            family_passers.setdefault(f.family, set()).add(role)
            continue
        key = (f.check, f.family, f.target)
        if key in concerns:
            existing = concerns[key]
            if role not in existing.corroboration.raised_by:
                existing.corroboration.raised_by.append(role)
            sev_rank = {"blocking": 2, "material": 1, "minor": 0}
            if sev_rank[f.severity] > sev_rank[existing.severity]:
                existing.severity = f.severity
                existing.allegation = f.allegation
                existing.evidence_quote = f.evidence_quote
                existing.smallest_fix = f.smallest_fix
            if f.status == "concern":
                existing.status = "concern"
        else:
            concerns[key] = ModelFinding(
                check=f.check, family=f.family, target=f.target,
                status="concern" if f.status == "concern" else "insufficient",
                severity=f.severity, allegation=f.allegation,
                evidence_quote=f.evidence_quote, smallest_fix=f.smallest_fix,
                corroboration=Corroboration(raised_by=[role]))
    for finding in concerns.values():
        finding.corroboration.raised_by = sorted(set(finding.corroboration.raised_by))
        finding.corroboration.dissent = sorted(
            family_passers.get(finding.family, set()) -
            set(finding.corroboration.raised_by))
    # clean families become explicit pass rows (silence is not a pass)
    out = sorted(concerns.values(), key=lambda f: (f.family, f.target, f.check))
    flagged = {f.family for f in out}
    for family, passers in sorted(family_passers.items()):
        if family not in flagged:
            passers_sorted = sorted(passers)
            out.append(ModelFinding(
                check="family-clean", family=family, target="packet",
                status="pass", severity="minor",
                allegation=f"no concerns from {len(passers_sorted)} pass(es)",
                corroboration=Corroboration(raised_by=passers_sorted)))
    return out


def _dedupe_attacks(attacks: list[tuple[str, Attack]]) -> list[Attack]:
    """Count at most one matching outcome per independent adversary pass.

    ``raised_by`` is an aggregate owned by code; any count emitted by a model
    is discarded. A pass that says an attack survived cannot corroborate a
    different pass's refutation of the proposal.
    """
    worse = {"survived": 0, "weakened": 1, "refuted": 2}
    grouped: dict[tuple[str, str], dict[str, Attack]] = {}
    for role, attack in attacks:
        key = (attack.target_delta, attack.kind)
        by_role = grouped.setdefault(key, {})
        clean = attack.model_copy(deep=True, update={"raised_by": 1})
        previous = by_role.get(role)
        if previous is None or worse[clean.outcome] > worse[previous.outcome]:
            by_role[role] = clean

    out: list[Attack] = []
    for key in sorted(grouped):
        by_role = grouped[key]
        worst_rank = max(worse[a.outcome] for a in by_role.values())
        supporters = sorted(role for role, a in by_role.items()
                            if worse[a.outcome] == worst_rank)
        representative = by_role[supporters[0]].model_copy(
            deep=True, update={"raised_by": len(supporters)})
        out.append(representative)
    return out


def suggest_disposition(checks: Checks, adversary: Adversary,
                        impact: list[ImpactItem],
                        proposal: stages.ProposeOutput) -> str:
    """The deterministic ladder. Model findings never merge or veto on their
    own: promotion requires either a hard failure or independent corroboration
    (≥2 raises) — the anti-over-blocking rule learned from v1."""
    if any(h.status == "fail" for h in checks.hard):
        return "request_changes"
    promoted_attacks = [a for a in adversary.attacks
                        if a.raised_by >= 2 and a.outcome == "refuted"]
    corroborated_blockers = [
        f for f in checks.model
        if f.status == "concern" and f.severity == "blocking"
        and len(f.corroboration.raised_by) >= 2]
    if promoted_attacks or corroborated_blockers:
        return "request_changes"
    weakened = [a for a in adversary.attacks if a.raised_by >= 2 and a.outcome == "weakened"]
    material = [f for f in checks.model
                if f.status == "concern" and f.severity in ("blocking", "material")
                and len(f.corroboration.raised_by) >= 2]
    if weakened or material:
        return "narrow"
    if proposal.no_change:
        return "open_issue" if proposal.open_questions else "merge"
    unclear = [i for i in impact if i.affected == "unclear" and i.tier == "explicit"]
    if unclear:
        return "open_issue"
    return "merge"
