"""Pure audited-output aggregation shared by the pipeline and packet verifier."""

from __future__ import annotations

from . import stages
from .model import (Adversary, Attack, Checks, Corroboration, Effort,
                    ImpactItem, ModelFinding, RunRecord, SampleAudit)


def _preferred_finding(findings: list[stages.FindingOut]) -> stages.FindingOut:
    severity = {"blocking": 2, "material": 1, "minor": 0}
    return min(findings, key=lambda finding: (
        -severity[finding.severity], finding.check, finding.allegation,
        finding.evidence_quote, finding.smallest_fix))


def majority_role_findings(
        samples: list[stages.CheckPassOutput]) -> list[stages.FindingOut]:
    """Reduce samples to one role vote per (family, target), never by union."""
    if not samples:
        return []
    threshold = len(samples) // 2 + 1
    statuses: dict[str, dict[tuple[str, str], list[stages.FindingOut]]] = {
        "concern": {}, "insufficient": {}}
    for sample in samples:
        for status in statuses:
            local: dict[tuple[str, str], list[stages.FindingOut]] = {}
            for finding in sample.findings:
                if finding.status == status:
                    local.setdefault((finding.family, finding.target), []).append(finding)
            for key, findings in local.items():
                statuses[status].setdefault(key, []).append(
                    _preferred_finding(findings))

    out = []
    for key in sorted(set(statuses["concern"]) | set(statuses["insufficient"])):
        concerns = statuses["concern"].get(key, [])
        insufficient = statuses["insufficient"].get(key, [])
        if len(concerns) >= threshold:
            out.append(_preferred_finding(concerns))
        elif len(insufficient) >= threshold:
            out.append(_preferred_finding(insufficient))
    flagged = {finding.family for finding in out}
    for family in stages.FAMILIES:
        if family not in flagged:
            out.append(stages.FindingOut(
                check="sample-majority-clean", family=family, target="packet",
                status="pass", severity="minor",
                allegation=(f"no concern replicated in {threshold}/{len(samples)} "
                            "independent samples")))
    return out


def group_findings(raw: list[tuple[str, stages.FindingOut]],
                   n_passes: int) -> list[ModelFinding]:
    """Corroborate role votes by (family, target), independent of wording."""
    grouped: dict[tuple[str, str], dict[str, stages.FindingOut]] = {}
    family_passers: dict[str, set[str]] = {}
    for role, finding in raw:
        if finding.status == "pass":
            family_passers.setdefault(finding.family, set()).add(role)
            continue
        key = (finding.family, finding.target)
        previous = grouped.setdefault(key, {}).get(role)
        if previous is None or (finding.status == "concern" and
                                previous.status != "concern"):
            grouped[key][role] = finding
        elif finding.status == previous.status:
            grouped[key][role] = _preferred_finding([previous, finding])

    concerns: list[ModelFinding] = []
    for (family, target), by_role in sorted(grouped.items()):
        concern_roles = {role: finding for role, finding in by_role.items()
                         if finding.status == "concern"}
        voters = concern_roles or by_role
        representative = _preferred_finding(list(voters.values()))
        raised_by = sorted(voters)
        concerns.append(ModelFinding(
            check=representative.check, family=family, target=target,
            status=("concern" if concern_roles else "insufficient"),
            severity=representative.severity, allegation=representative.allegation,
            evidence_quote=representative.evidence_quote,
            smallest_fix=representative.smallest_fix,
            corroboration=Corroboration(
                raised_by=raised_by,
                dissent=sorted(family_passers.get(family, set()) - set(raised_by)))))
    out = sorted(concerns, key=lambda finding: (
        finding.family, finding.target, finding.check))
    flagged = {finding.family for finding in out}
    for family, passers in sorted(family_passers.items()):
        if family not in flagged:
            passers_sorted = sorted(passers)
            out.append(ModelFinding(
                check="family-clean", family=family, target="packet", status="pass",
                severity="minor",
                allegation=f"no concerns from {len(passers_sorted)} pass(es)",
                corroboration=Corroboration(raised_by=passers_sorted)))
    return out


def dedupe_attacks(attacks: list[tuple[str, Attack]]) -> list[Attack]:
    """Count at most one matching outcome per independent adversary pass."""
    worse = {"survived": 0, "weakened": 1, "refuted": 2}
    grouped: dict[tuple[str, str], dict[str, Attack]] = {}
    for role, attack in attacks:
        by_role = grouped.setdefault((attack.target_delta, attack.kind), {})
        clean = attack.model_copy(deep=True, update={"raised_by": 1})
        previous = by_role.get(role)
        if previous is None or worse[clean.outcome] > worse[previous.outcome]:
            by_role[role] = clean
    out: list[Attack] = []
    for key in sorted(grouped):
        by_role = grouped[key]
        worst_rank = max(worse[attack.outcome] for attack in by_role.values())
        supporters = sorted(role for role, attack in by_role.items()
                            if worse[attack.outcome] == worst_rank)
        out.append(by_role[supporters[0]].model_copy(
            deep=True, update={"raised_by": len(supporters)}))
    return out


def aggregate_outputs(runs: list[RunRecord], audits: list[SampleAudit],
                      effort: Effort, has_change: bool
                      ) -> tuple[list[ModelFinding], Adversary]:
    """Recompute model checks/adversary solely from audited effective outputs."""
    check_audits = {(audit.role, audit.sample_index): audit for audit in audits
                    if audit.stage == "check"}
    roles = stages.CHECK_ROLES[:max(1, effort.check_passes)]
    expected_checks = {(role, sample) for role in roles
                       for sample in range(effort.check_samples)}
    if set(check_audits) != expected_checks or len(check_audits) != len(
            [audit for audit in audits if audit.stage == "check"]):
        raise ValueError("audited check role/sample matrix mismatch")
    raw_findings: list[tuple[str, stages.FindingOut]] = []
    for role in roles:
        samples = [stages.CheckPassOutput.model_validate(
            runs[check_audits[(role, sample)].phases[-1].run_index].normalized_output)
            for sample in range(effort.check_samples)]
        raw_findings.extend((role, finding)
                            for finding in majority_role_findings(samples))
    model_findings = group_findings(raw_findings, len(roles))

    adversary_audits = {(audit.role, audit.sample_index): audit for audit in audits
                        if audit.stage == "adversary"}
    adversary_count = effort.adversary_passes if has_change else 0
    expected_adversaries = {(f"adversary-{index + 1}", index)
                            for index in range(adversary_count)}
    if set(adversary_audits) != expected_adversaries or len(adversary_audits) != len(
            [audit for audit in audits if audit.stage == "adversary"]):
        raise ValueError("audited adversary role/sample matrix mismatch")
    attacks: list[tuple[str, Attack]] = []
    strongest = ""
    for index in range(adversary_count):
        role = f"adversary-{index + 1}"
        output = stages.AdversaryOutput.model_validate(
            runs[adversary_audits[(role, index)].phases[-1].run_index].normalized_output)
        attacks.extend((role, attack) for attack in output.attacks)
        strongest = strongest or output.strongest_alternative
    return model_findings, Adversary(
        passes=adversary_count, attacks=dedupe_attacks(attacks),
        strongest_alternative=strongest)


def suggest_disposition(checks: Checks, adversary: Adversary,
                        impact: list[ImpactItem], proposal: stages.ProposeOutput) -> str:
    if any(check.status == "fail" for check in checks.hard):
        return "request_changes"
    if (any(attack.raised_by >= 2 and attack.outcome == "refuted"
            for attack in adversary.attacks) or
            any(finding.status == "concern" and finding.severity == "blocking" and
                len(finding.corroboration.raised_by) >= 2
                for finding in checks.model)):
        return "request_changes"
    if (any(attack.raised_by >= 2 and attack.outcome == "weakened"
            for attack in adversary.attacks) or
            any(finding.status == "concern" and
                finding.severity in {"blocking", "material"} and
                len(finding.corroboration.raised_by) >= 2
                for finding in checks.model)):
        return "narrow"
    if proposal.no_change:
        return "open_issue" if proposal.open_questions else "merge"
    return ("open_issue" if any(item.affected == "unclear" and
                                item.tier == "explicit" for item in impact)
            else "merge")


def verify_packet_aggregation(packet) -> None:
    model_findings, adversary = aggregate_outputs(
        packet.runs, packet.sample_audit, packet.effort,
        bool(packet.deltas or packet.source_deltas))
    if model_findings != packet.checks.model:
        raise ValueError("packet model findings do not match audited outputs")
    if adversary != packet.adversary:
        raise ValueError("packet adversary does not match audited outputs")
    proposal = stages.ProposeOutput(
        deltas=packet.deltas, source_deltas=packet.source_deltas,
        grounding=packet.grounding, open_questions=packet.open_questions,
        no_change=packet.no_change)
    expected = suggest_disposition(packet.checks, adversary, packet.impact, proposal)
    if packet.suggested_disposition != expected:
        raise ValueError("packet suggested disposition does not match audited outputs")
