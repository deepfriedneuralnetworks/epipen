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
    """Everything a run needs; survives ManualPending interruption because the
    proposal is committed on the branch and stage outputs go to run_dir."""
    work_kb: Path
    run_dir: Path
    pr_id: str
    title: str
    trigger: Trigger
    effort: Effort
    base_commit: str
    runs: list[RunRecord] = field(default_factory=list)


def _record(ctx: PRContext, stage: str, role: str, runner: Runner,
            result: RunnerResult, prompt_name: str) -> dict:
    ctx.runs.append(RunRecord(stage=stage, role=role, runner=runner.kind,
                              model=result.model, usage=result.usage,
                              prompt_version=stages.prompt_version(prompt_name)))
    return result.output


def load_coverage(work_kb: Path) -> CoverageContract:
    f = work_kb / "coverage.yaml"
    if not f.exists():
        return CoverageContract()
    return CoverageContract.model_validate(yaml.safe_load(f.read_text()) or {})


def run_propose(ctx: PRContext, runner: Runner, *, challenge: bool = False,
                source_text: str | None = None,
                targets: list[tuple[str, str]] | None = None) -> stages.ProposeOutput:
    """Stage 1: model proposes deltas; code applies them and commits."""
    base_kb = kbmod.load(ctx.work_kb)
    target_entities = [e for k, i in (targets or []) if (e := base_kb.get(k, i))]
    neighbor_ids, _, _ = kbmod.neighborhood(
        base_kb, base_kb, targets or [], 1, ctx.effort.candidate_limit)
    neighbors = [e for n in neighbor_ids
                 if (e := base_kb.get(*n.target.split(":", 1)))]
    payload = stages.propose_payload(
        ctx.trigger.model_dump(mode="json"), source_text,
        target_entities, neighbors[:12],
        yaml.safe_load((ctx.work_kb / "coverage.yaml").read_text() or "{}") or {})
    prompt_name = "challenge" if challenge else "propose"
    result = runner.run("propose", "proposer", stages.prompt_text(prompt_name),
                        payload, stages.ProposeOutput)
    out = stages.ProposeOutput.model_validate(
        _record(ctx, "propose", "proposer", runner, result, prompt_name))
    if out.deltas or out.source_deltas:
        kbmod.apply(ctx.work_kb, out.deltas, out.source_deltas)
        gitops.commit_all(ctx.work_kb, f"epr: {ctx.title}")
    return out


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

    # stage 2: deterministic packet build
    explicit_n, candidate_n, truncated = kbmod.neighborhood(
        base_kb, head_kb, changed, ctx.effort.hop_limit, ctx.effort.candidate_limit)
    hard = C.run_hard_checks(head_kb, base_kb, proposal.deltas,
                             proposal.source_deltas, touched, coverage, raw_dir)
    dup_c = C.duplicate_candidates(head_kb, proposal.deltas)
    stale_c = C.stale_candidates(head_kb, proposal.source_deltas)
    lineage_c = C.lineage_candidates(head_kb, proposal.deltas)
    qual_d = {d.claim_id: q for d in proposal.deltas
              if (q := C.qualifier_diff(d.statement.before, d.statement.after))}

    scan = Scan(
        roots=[f"{k}:{i}" for k, i in changed],
        source_set=sorted({e.source_id for e in proposal.grounding} |
                          {d.source_id for d in proposal.source_deltas}),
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
    source_texts = _cited_source_texts(head_kb, proposal, raw_dir)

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
        attacks: list[Attack] = []
        strongest = ""
        for i in range(ctx.effort.adversary_passes):
            result = runner.run("adversary", f"adversary-{i+1}",
                                stages.prompt_text("adversary"), payload,
                                stages.AdversaryOutput, pass_index=i)
            out = stages.AdversaryOutput.model_validate(
                _record(ctx, "adversary", f"adversary-{i+1}", runner, result, "adversary"))
            attacks += out.attacks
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
                        raw_dir: Path | None) -> dict[str, str]:
    ids = {e.source for d in proposal.deltas for e in d.evidence}
    ids |= {g.source_id for g in proposal.grounding}
    ids |= {d.source_id for d in proposal.source_deltas}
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
    family_passers: dict[str, list[str]] = {}
    for role, f in raw:
        if f.status == "pass":
            family_passers.setdefault(f.family, []).append(role)
            continue
        key = (f.check, f.family, f.target)
        if key in concerns:
            existing = concerns[key]
            existing.corroboration.raised_by.append(role)
            sev_rank = {"blocking": 2, "material": 1, "minor": 0}
            if sev_rank[f.severity] > sev_rank[existing.severity]:
                existing.severity = f.severity
        else:
            concerns[key] = ModelFinding(
                check=f.check, family=f.family, target=f.target,
                status="concern" if f.status == "concern" else "insufficient",
                severity=f.severity, allegation=f.allegation,
                evidence_quote=f.evidence_quote, smallest_fix=f.smallest_fix,
                corroboration=Corroboration(raised_by=[role]))
    for finding in concerns.values():
        finding.corroboration.dissent = [
            r for r in family_passers.get(finding.family, [])
            if r not in finding.corroboration.raised_by]
    # clean families become explicit pass rows (silence is not a pass)
    out = list(concerns.values())
    flagged = {f.family for f in out}
    for family, passers in family_passers.items():
        if family not in flagged:
            out.append(ModelFinding(
                check="family-clean", family=family, target="packet",
                status="pass", severity="minor",
                allegation=f"no concerns from {len(passers)} pass(es)",
                corroboration=Corroboration(raised_by=passers)))
    return out


def _dedupe_attacks(attacks: list[Attack]) -> list[Attack]:
    grouped: dict[tuple, Attack] = {}
    for a in attacks:
        key = (a.target_delta, a.kind)
        if key in grouped:
            g = grouped[key]
            g.raised_by += 1
            worse = {"survived": 0, "weakened": 1, "refuted": 2}
            if worse[a.outcome] > worse[g.outcome]:
                g.outcome, g.argument, g.evidence_quote = a.outcome, a.argument, a.evidence_quote
        else:
            grouped[key] = a.model_copy(deep=True)
    return list(grouped.values())


def suggest_disposition(checks: Checks, adversary: Adversary,
                        impact: list[ImpactItem],
                        proposal: stages.ProposeOutput) -> str:
    """The deterministic ladder. Model findings never merge or veto on their
    own: promotion requires either a hard failure or independent corroboration
    (≥2 raises) — the anti-over-blocking rule learned from v1."""
    if proposal.no_change:
        return "merge"                    # nothing to merge; decision records the review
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
    unclear = [i for i in impact if i.affected == "unclear" and i.tier == "explicit"]
    if unclear or proposal.open_questions:
        return "open_issue"
    return "merge"
