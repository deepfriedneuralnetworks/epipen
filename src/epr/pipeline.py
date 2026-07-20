"""Pipeline orchestration: effort tiers, stage sequencing, finding grouping
with corroboration/dissent, adversary promotion, and the disposition ladder.

Aggregation is corroboration signal, never merge authority. Model findings can
suggest narrow/request-changes/open-issue — the deterministic ladder turns
them into a *suggestion*; only the human DecisionRecord is durable.
"""

from __future__ import annotations

import hashlib
import json
import yaml

from dataclasses import dataclass, field
from pathlib import Path

from pydantic import BaseModel

from . import checks as C
from . import gitops, kb as kbmod, stages
from .aggregation import (aggregate_outputs, dedupe_attacks as _dedupe_attacks,
                          group_findings as _group_findings,
                          majority_role_findings as _majority_role_findings,
                          suggest_disposition)
from .model import (Adversary, Checks, CoverageContract,
                    CorpusSource, Effort, ImpactItem, ModelFinding, Packet,
                    RepoBinding, ReviewContext, RunRecord, Scan, Trigger,
                    SourceRequestAudit, source_request_outcome)
from .runner import Runner, RunnerResult

EFFORT = {
    "focused":     Effort(tier="focused", check_passes=1, adversary_passes=0,
                          check_samples=1, source_request_cap=0,
                          hop_limit=1, candidate_limit=8),
    "thorough":    Effort(tier="thorough", check_passes=3, adversary_passes=1,
                          check_samples=3, source_request_cap=2,
                          hop_limit=1, candidate_limit=16),
    "adversarial": Effort(tier="adversarial", check_passes=5, adversary_passes=3,
                          check_samples=5, source_request_cap=4,
                          hop_limit=2, candidate_limit=32),
}

# Per-axis overrides layered on a preset: flag -> (Effort field, min, max).
# `roles` is bounded by the defined reviewer roles — it is a ceiling, not a
# slider. Adding a role is a code change, not a bigger number. The remaining
# axes are bounded only by patience and cost.
EFFORT_AXES = {
    "roles":      ("check_passes", 1, len(stages.CHECK_ROLES)),
    "samples":    ("check_samples", 1, 25),
    "adversary":  ("adversary_passes", 0, 25),
    "hops":       ("hop_limit", 0, 4),
    "candidates": ("candidate_limit", 1, 512),
}


def resolve_effort(tier: str, **overrides: int | None) -> Effort:
    """Layer per-axis overrides on a named preset.

    Presets are the defaults; a supplied axis replaces just that axis. Any
    override at all makes the run `custom` — an overridden run must never be
    recorded under a preset name whose settings it no longer has.
    """
    if tier not in EFFORT:
        raise ValueError(f"unknown effort tier {tier!r}; "
                         f"choose from {', '.join(EFFORT)}")
    unknown = sorted(set(overrides) - set(EFFORT_AXES))
    if unknown:
        raise ValueError(f"unknown effort axis {unknown[0]!r}")
    applied = {name: value for name, value in overrides.items() if value is not None}
    if not applied:
        return EFFORT[tier]
    values = EFFORT[tier].model_dump()
    for name, value in applied.items():
        field_name, low, high = EFFORT_AXES[name]
        if not low <= value <= high:
            hint = (f" ({len(stages.CHECK_ROLES)} reviewer roles are defined)"
                    if name == "roles" else "")
            raise ValueError(
                f"--{name} must be between {low} and {high}{hint}; got {value}")
        values[field_name] = value
    values["tier"] = "custom"
    return Effort(**values)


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
            result: RunnerResult, prompt_name: str, *,
            sample_index: int | None = None,
            phase: str | None = None, payload: dict | None = None) -> dict:
    traces = list(result.attempt_traces)
    if traces and len(traces) != result.attempts:
        raise ValueError("runner returned a partial attempt trace")
    record = {
        "stage": stage, "role": role, "runner": runner.kind,
        "model": result.model, "usage": result.usage,
        "prompt_version": stages.prompt_version(
            prompt_name, role if prompt_name == "check" else None),
        "attempts": result.attempts,
        "output_sha256": _json_hash(result.output),
        "normalized_output": result.output,
        "attempt_trace_status": ("complete" if traces else "unavailable"),
        "attempt_traces": traces,
    }
    if payload is not None:
        snapshot = _json_snapshot(payload)
        record.update(payload=snapshot, payload_sha256=_json_hash(snapshot))
    if sample_index is not None:
        if payload is None:
            raise ValueError("sampled run must record its exact payload")
        record.update(sample_index=sample_index, phase=phase or "initial")
    ctx.runs.append(RunRecord.model_validate(record))
    return result.output


def _json_hash(value: object) -> str:
    return hashlib.sha256(json.dumps(
        value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":")).encode()).hexdigest()


def _json_snapshot(value: object) -> object:
    """Normalize a runner payload to the exact JSON value assembled in its prompt."""
    def json_default(item):
        if hasattr(item, "isoformat"):
            return item.isoformat()
        if isinstance(item, Path):
            return str(item)
        raise TypeError(f"{type(item).__name__} is not JSON serializable")

    return json.loads(json.dumps(
        value, ensure_ascii=False, sort_keys=True, default=json_default))


def load_coverage(work_kb: Path) -> CoverageContract:
    f = work_kb / "coverage.yaml"
    if not f.exists():
        return CoverageContract()
    return CoverageContract.model_validate(yaml.safe_load(f.read_text()) or {})


def _require_complete_source_corpus(state: kbmod.KB) -> None:
    failures = [failure for failure in state.parse_failures
                if failure.startswith("sources/")]
    if failures:
        raise ValueError("cannot review an incomplete source corpus: " +
                         "; ".join(failures))


def _run_requestable(ctx: PRContext, runner: Runner, *, stage: str, role: str,
                     prompt: str, payload: dict, schema: type[BaseModel],
                     sample_index: int, source_request_cap: int,
                     corpus_manifest: list[CorpusSource],
                     available_raw_source_texts: dict[str, str],
                     ) -> BaseModel:
    """Run one isolated sample and, when granted, restart it exactly once."""
    result = runner.run(stage, role, prompt, payload, schema,
                        pass_index=sample_index)
    output = schema.model_validate(_record(
        ctx, stage, role, runner, result, stage,
        sample_index=sample_index, phase="initial", payload=payload))
    requested, granted, denied_reasons = source_request_outcome(
        output.requested_source_ids, corpus_manifest, source_request_cap)
    if requested:
        ctx.runs[-1] = _bind_source_request_audit(
            ctx.runs[-1], requested, granted, denied_reasons)
    corpus_by_id = {source.id: source for source in corpus_manifest}
    if any(source_id not in available_raw_source_texts for source_id in granted):
        raise ValueError("corpus manifest advertises unavailable raw source text")
    denied = sorted(denied_reasons)
    if granted:
        rerun_payload = dict(payload)
        rerun_payload["granted_raw_source_texts"] = {
            source_id: available_raw_source_texts[source_id] for source_id in granted}
        rerun_payload["source_grant"] = {
            "grant_kind": "pinned-raw-text",
            "requested_source_ids": requested,
            "granted_source_ids": granted,
            "denied_source_ids": denied,
            "denied_source_reasons": denied_reasons,
            "granted_raw_sha256": {
                source_id: corpus_by_id[source_id].raw_sha256
                for source_id in granted},
            "round": 1,
        }
        result = runner.run(stage, role, prompt, rerun_payload, schema,
                            pass_index=sample_index)
        output = schema.model_validate(_record(
            ctx, stage, role, runner, result, stage,
            sample_index=sample_index, phase="source-grant", payload=rerun_payload))
        rerun_requested = sorted(set(output.requested_source_ids))
        if rerun_requested:
            ctx.runs[-1] = _bind_source_request_audit(
                ctx.runs[-1], rerun_requested, [], {
                    source_id: "no-third-phase"
                    for source_id in rerun_requested
                })
    return output


def _bind_source_request_audit(
        run: RunRecord, requested: list[str], granted: list[str],
        denied_reasons: dict[str, str]) -> RunRecord:
    """Bind the deterministic request outcome without changing the model run."""
    value = run.model_dump(mode="json")
    value["source_request_audit"] = SourceRequestAudit(
        requested_source_ids=requested,
        granted_source_ids=granted,
        denied_source_reasons=denied_reasons,
    ).model_dump(mode="json")
    return RunRecord.model_validate(value)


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
        _record(
            ctx, "propose", "proposer", runner, result, prompt_name,
            payload=payload,
        ))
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


def run_project_candidate(
        ctx: PRContext, runner: Runner, candidate: stages.ProposeOutput,
) -> stages.ProposeOutput:
    """Live-project a fixed candidate, then apply only an exact semantic match."""
    base_kb = kbmod.load(ctx.work_kb)
    payload = stages.project_candidate_payload(candidate)
    result = runner.run(
        "propose", "proposer", stages.prompt_text("project_candidate"), payload,
        stages.ProposeOutput)
    projected = stages.ProposeOutput.model_validate(_record(
        ctx, "propose", "proposer", runner, result, "project_candidate",
        payload=payload))
    if projected.model_dump(mode="json") != candidate.model_dump(mode="json"):
        raise ValueError("live projected proposal does not exactly match fixed candidate")

    raw_dir = ctx.work_kb / "sources" / "raw"
    unbound = sorted(
        delta.source_id for delta in projected.source_deltas
        if delta.op == "add" and not base_kb.get("source", delta.source_id)
        and not (raw_dir / f"{kbmod.sanitize_source_id(delta.source_id)}.txt").is_file())
    if unbound:
        raise ValueError("new source(s) lack raw bytes: " + ", ".join(unbound))
    projected = projected.model_copy(update={
        "deltas": kbmod.hydrate_claim_befores(base_kb, projected.deltas),
    })
    if projected.deltas or projected.source_deltas:
        kbmod.apply(ctx.work_kb, projected.deltas, projected.source_deltas)
        gitops.commit_all(ctx.work_kb, f"epr: {ctx.title}")
    return projected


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


# How much knowledge base a reviewer may be shown, in characters of entity
# text. Entity bodies are truncated at MAX_NEIGHBOR_CHARS before they count, so
# this is a bound on the assembled payload rather than on the KB.
CONTEXT_BUDGET_CHARS = 300_000


def _bounded_context_entities(head_kb: kbmod.KB, explicit, candidates,
                              limit: int) -> list[kbmod.Entity]:
    """The count-bounded neighbourhood the recorded W3 study inputs were built with.

    Superseded as the live default by `_review_context_entities`, and retained
    because the committed study inputs are hash-bound to the bytes this
    produced. Verifying a frozen artifact requires the code path that wrote it;
    rebuilding it under today's rule would check the wrong thing.
    """
    ordered = sorted(explicit, key=lambda item: (
        not item.target.startswith("claim:"), item.hops, item.target,
        item.relationship)) + list(candidates)
    out: list[kbmod.Entity] = []
    seen: set[str] = set()
    for neighbor in ordered:
        if neighbor.target in seen or len(out) >= max(0, limit):
            continue
        seen.add(neighbor.target)
        entity = head_kb.get(*neighbor.target.split(":", 1))
        if entity:
            out.append(entity)
    return out


def _review_context_entities(head_kb: kbmod.KB, explicit, candidates,
                             budget: int = CONTEXT_BUDGET_CHARS
                             ) -> list[kbmod.Entity]:
    """Scan-ranked neighbours first, then the rest of the KB while it fits.

    What the *impact* stage enumerates and what a *reviewer* should see are two
    different questions, and binding both to candidate_limit conflated them. A
    ripple scan is deliberately bounded because its candidate list is an output
    — the record of what was considered. A reviewer's context is bounded only
    by how much there is room for.

    Conflating them cost a real finding: on a 71-entity knowledge base the
    reviewer saw 16 truncated neighbours, missed that the KB already used a
    status it needed, and refused a correct change because it concluded that
    status did not exist. An unstructured baseline holding the whole KB found
    it immediately.

    Ranked neighbours still come first, so the ordering the scan earns is the
    ordering the reviewer reads; the remainder follows deterministically and
    stops at the budget. On a KB too large to fit, this degrades to exactly the
    old behaviour — the ranked neighbourhood, and nothing that did not fit.
    """
    ordered = sorted(explicit, key=lambda item: (
        not item.target.startswith("claim:"), item.hops, item.target,
        item.relationship)) + list(candidates)
    out: list[kbmod.Entity] = []
    seen: set[str] = set()
    used = 0

    def take(entity: kbmod.Entity) -> bool:
        nonlocal used
        cost = min(len(entity.body), stages.MAX_NEIGHBOR_CHARS)
        if out and used + cost > max(0, budget):
            return False
        out.append(entity)
        used += cost
        return True

    for neighbor in ordered:
        if neighbor.target in seen:
            continue
        seen.add(neighbor.target)
        entity = head_kb.get(*neighbor.target.split(":", 1))
        if entity and not take(entity):
            return out
    for key in sorted(head_kb.entities):
        if f"{key[0]}:{key[1]}" in seen:
            continue
        if not take(head_kb.entities[key]):
            break
    return out


def run_review(ctx: PRContext, runner: Runner, proposal: stages.ProposeOutput,
               raw_dir: Path | None = None,
               review_context: ReviewContext = "full-kb") -> Packet:
    """Stages 2–6: deterministic build, impact, model checks, adversary,
    aggregation + disposition. Returns the final (unwritten) packet."""
    work = ctx.work_kb
    base_kb = kbmod.load_at(work, ctx.base_commit)
    head_kb = kbmod.load(work)
    if review_context not in {"full-kb", "diff-cited"}:
        raise ValueError(f"unsupported review context {review_context!r}")
    full_context = review_context == "full-kb"
    _require_complete_source_corpus(head_kb)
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
    corpus = stages.corpus_manifest(head_kb, raw_dir) if full_context else []
    available_raw_source_texts = {
        item.id: raw_text for item in corpus
        if item.raw_available
        if (raw_text := _raw_source_text(head_kb, item.id, raw_dir)) is not None}
    scan = Scan(
        roots=[f"{k}:{i}" for k, i in review_roots],
        source_set=sorted(source_texts),
        hop_limit=ctx.effort.hop_limit, candidate_limit=ctx.effort.candidate_limit,
        network="off",
        exclusions=([f"{truncated} ranked candidates beyond limit"] if truncated else []),
        parse_failures=head_kb.parse_failures,
    )
    context_entities = _review_context_entities(
        head_kb, explicit_n, candidate_n
    ) if full_context else []
    scan.context_entities = len(context_entities)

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
            ([{"target": n.target, "relationship": n.relationship}
              for n in explicit_n] if full_context else []),
            ([{"target": n.target, "relationship": n.relationship}
              for n in candidate_n] if full_context else []),
            ents if full_context else {})
        result = runner.run("impact", "impact", stages.prompt_text("impact"),
                            payload, stages.ImpactOutput)
        out = stages.ImpactOutput.model_validate(
            _record(ctx, "impact", "impact", runner, result, "impact",
                    payload=payload))
        impact_items = _merge_impact(explicit_n, candidate_n, out)

    # stage 4: N fresh samples per enabled role; only a within-role majority
    # becomes that role's raise. Distinct-role promotion remains unchanged.
    roles = stages.CHECK_ROLES[:max(1, ctx.effort.check_passes)]
    payload = stages.check_payload(
        draft, source_texts, dup_c if full_context else [],
        stale_c if full_context else [], lineage_c if full_context else [], qual_d,
        coverage.model_dump(mode="json") if full_context else {}, corpus,
        context_entities=context_entities, review_context=review_context)
    for role in roles:
        prompt = stages.prompt_text("check", role=role)
        for sample_index in range(ctx.effort.check_samples):
            _run_requestable(
                ctx, runner, stage="check", role=role, prompt=prompt,
                payload=payload, schema=stages.CheckPassOutput,
                sample_index=sample_index,
                source_request_cap=ctx.effort.source_request_cap,
                corpus_manifest=corpus,
                available_raw_source_texts=available_raw_source_texts)

    # stage 5: adversary passes
    if ctx.effort.adversary_passes and changed:
        payload = stages.adversary_payload(
            draft, source_texts, context_entities, corpus,
            review_context=review_context)
        for i in range(ctx.effort.adversary_passes):
            role = f"adversary-{i+1}"
            _run_requestable(
                ctx, runner, stage="adversary", role=role,
                prompt=stages.prompt_text("adversary"), payload=payload,
                schema=stages.AdversaryOutput, sample_index=i,
                source_request_cap=ctx.effort.source_request_cap,
                corpus_manifest=corpus,
                available_raw_source_texts=available_raw_source_texts)

    # stage 6: aggregate + suggested disposition
    model_findings, adversary = aggregate_outputs(
        ctx.runs, ctx.effort, bool(changed))
    checks = Checks(hard=hard, model=model_findings)
    disposition = suggest_disposition(checks, adversary, impact_items, proposal)
    scan.source_set = sorted(set(scan.source_set) | {
        source_id
        for run in ctx.runs if run.phase == "source-grant"
        for source_id in (run.payload or {})["source_grant"]["granted_source_ids"]})

    return Packet(
        pr_id=ctx.pr_id, title=ctx.title, trigger=ctx.trigger,
        repo=RepoBinding(base_commit=ctx.base_commit, branch=f"epr/{ctx.pr_id}"),
        effort=ctx.effort, review_context=review_context,
        runs=ctx.runs, scan=scan, corpus_manifest=corpus,
        deltas=proposal.deltas, source_deltas=proposal.source_deltas,
        no_change=proposal.no_change, grounding=proposal.grounding,
        impact=impact_items, checks=checks, adversary=adversary,
        open_questions=proposal.open_questions,
        suggested_disposition=disposition,
    )


def cited_source_ids(head_kb: kbmod.KB, proposal: stages.ProposeOutput,
                     claim_ids: list[str] | None = None) -> list[str]:
    """Return the exact cited set review hydrates from the post-apply KB.

    A modified claim carries forward evidence that need not appear as an
    explicit evidence delta.  Input preparation and live review must share this
    projection or the recorder can archive fewer sources than workers receive.
    """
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
    return sorted(ids)


def _cited_source_texts(head_kb: kbmod.KB, proposal: stages.ProposeOutput,
                        raw_dir: Path | None,
                        claim_ids: list[str] | None = None) -> dict[str, str]:
    return {
        source_id: _source_text(head_kb, source_id, raw_dir)
        for source_id in cited_source_ids(head_kb, proposal, claim_ids)
    }


def _source_text(head_kb: kbmod.KB, source_id: str,
                 raw_dir: Path | None) -> str:
    raw_text = _raw_source_text(head_kb, source_id, raw_dir)
    if raw_text is not None:
        return raw_text
    entity = head_kb.get("source", source_id)
    return entity.body if entity else ""


def _raw_source_text(head_kb: kbmod.KB, source_id: str,
                     raw_dir: Path | None) -> str | None:
    raw_root = raw_dir or (head_kb.root / "sources" / "raw")
    raw_path = raw_root / f"{kbmod.sanitize_source_id(source_id)}.txt"
    if raw_path.is_file():
        return raw_path.read_bytes().decode("utf-8")
    return None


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
