"""The baked viewer is deterministic, offline, and safe around source text."""

import hashlib
import json
import re
import runpy
import shutil
import subprocess
from pathlib import Path

import pytest

from epr import kb, pipeline, stages
from epr.model import (
    Checks, CorpusSource, ImpactItem, Packet, RunAttempt, RunRecord,
)
from epr.runner import build_prompt


ROOT = Path(__file__).parent.parent
BUILDER = runpy.run_path(str(ROOT / "viewer" / "build.py"))
BuildError = BUILDER["BuildError"]
build = BUILDER["build"]
bound_path_hash = BUILDER["_bound_path_hash"]
LIVE_SUMMARY = runpy.run_path(str(ROOT / "demo" / "summarize_live.py"))
DEMO_BUILDER = runpy.run_path(str(ROOT / "demo" / "build.py"))
STRICT_LIVE_HELPERS = runpy.run_path(str(ROOT / "tests" / "test_live_results.py"))


MALICIOUS = "Evidence stays text. </script><img src=x onerror=alert(1)>"


def audited_review_run(
    stage: str, role: str, sample: int, payload: dict, output: dict,
) -> RunRecord:
    schema = (
        stages.CheckPassOutput if stage == "check" else stages.AdversaryOutput
    )
    prompt_role = role if stage == "check" else None
    prompt = stages.prompt_text(stage, role=prompt_role)
    assembled = build_prompt(prompt, payload, schema)
    raw_output = json.dumps(output, ensure_ascii=False, sort_keys=True)
    output_hash = pipeline._json_hash(output)
    trace = RunAttempt(
        assembled_input=assembled,
        assembled_input_sha256=hashlib.sha256(assembled.encode()).hexdigest(),
        raw_output=raw_output,
        raw_output_sha256=hashlib.sha256(raw_output.encode()).hexdigest(),
        normalized_output_sha256=output_hash,
    )
    return RunRecord(
        stage=stage,
        role=role,
        runner="fake",
        model="fixture",
        prompt_version=stages.prompt_version(stage, role=prompt_role),
        sample_index=sample,
        phase="initial",
        payload=payload,
        payload_sha256=pipeline._json_hash(payload),
        output_sha256=output_hash,
        normalized_output=output,
        attempt_trace_status="complete",
        attempt_traces=[trace],
    )


def packet_for(tier="thorough", pr_id="viewer-fixture", *, effort=None,
               finding_status="concern", hard_failure=False,
               trigger_ref="claim:old", hard_location="") -> Packet:
    effort = effort or pipeline.EFFORT[tier]
    trigger = {
        "kind": "correction", "ref": trigger_ref, "note": "Check the scope.",
    }
    delta = {
        "op": "modify", "claim_id": "old",
        "statement": {"before": "All systems work.", "after": "Some systems work."},
        "status": {"before": "established", "after": "contested"},
        "topic": "foundations/test",
        "evidence": [{"op": "add", "source": "source:a", "stance": "qualifies",
                      "quote": "Some systems work.",
                      "note": "Narrows the population."}],
        "qualifiers_changed": ["added:some"],
        "rationale": "The source supports a narrower population.",
    }
    grounding = [{
        "source_id": "source:a", "reliability": "peer-reviewed",
        "quote": "Some systems work.",
        "locator": {"file": "sources/source-a.md", "heading": "Result"},
        "why_relevant": "This is the load-bearing scope statement.",
    }]
    open_questions = [{
        "question": "Which systems were sampled?",
        "would_resolve": "A population table.",
    }]
    proposal = stages.ProposeOutput(
        deltas=[delta], grounding=grounding, open_questions=open_questions)
    packet_draft = {
        "deltas": [item.model_dump(mode="json") for item in proposal.deltas],
        "source_deltas": [],
        "grounding": [item.model_dump(mode="json") for item in proposal.grounding],
        "no_change": None,
        "trigger": trigger,
    }
    manifest = [CorpusSource(
        id="source:a", title="Source A", description="Bounded result.",
    )]
    cited_source_texts = {"source:a": "Some systems work."}
    check_payload = stages.check_payload(
        packet_draft,
        cited_source_texts,
        duplicate_cands=[],
        stale_cands=[],
        lineage_cands=[],
        qualifier_diffs={},
        coverage={},
        corpus=manifest,
        context_entities=[],
        review_context="full-kb",
    )
    adversary_payload = stages.adversary_payload(
        packet_draft,
        cited_source_texts,
        [],
        corpus=manifest,
        review_context="full-kb",
    )
    runs: list[RunRecord] = []
    roles = stages.CHECK_ROLES[:effort.check_passes]
    raised_roles = set(roles[:min(2, len(roles))])
    for role in roles:
        for sample in range(effort.check_samples):
            findings = []
            for family in stages.FAMILIES:
                flagged = family == "scope_preservation" and role in raised_roles
                findings.append({
                    "check": "scope-narrowing" if flagged else "clean",
                    "family": family, "target": "claim:old" if flagged else "packet",
                    "status": finding_status if flagged else "pass",
                    "severity": "material" if flagged else "minor",
                    "allegation": ("The old universal scope is unsupported."
                                   if flagged else "No grounded concern."),
                    "evidence_quote": "Some systems work." if flagged else "",
                    "smallest_fix": "Keep the qualifier." if flagged else "",
                    "basis": ([{"channel": "cited_source", "ref": "source:a"}]
                              if flagged else []),
                })
            output = stages.CheckPassOutput(
                findings=findings).model_dump(mode="json")
            runs.append(audited_review_run(
                "check", role, sample, check_payload, output))
    for sample in range(effort.adversary_passes):
        role = f"adversary-{sample + 1}"
        output = stages.AdversaryOutput(
            attacks=[{
                "target_delta": "old", "kind": "refute",
                "argument": "Could be too narrow.",
                "evidence_quote": "Some systems work.", "outcome": "survived",
                "basis": [{"channel": "cited_source", "ref": "source:a"}],
            }],
            strongest_alternative=(
                "Retain the old claim until the population is measured."),
        ).model_dump(mode="json")
        runs.append(audited_review_run(
            "adversary", role, sample, adversary_payload, output))

    model_findings, adversary = pipeline.aggregate_outputs(
        runs, effort, True)
    hard = [{
        "check": "quote-verbatim", "family": "evidence_fidelity",
        "status": "pass", "detail": "1 quote verified",
        "locations": [hard_location] if hard_location else [],
    }]
    if hard_failure:
        hard.append({
            "check": "coverage-contract", "family": "coverage_resilience",
            "status": "fail",
            "detail": "Established status needs two independent supporting sources.",
            "locations": ["claim:old"],
        })
    checks = Checks(hard=hard, model=model_findings)
    impact = [ImpactItem(
        target="topic:foundations/test", tier="explicit", affected="yes",
        relationship="cited-by", rationale="The synthesis repeats the old scope.",
        confidence="high")]
    disposition = pipeline.suggest_disposition(
        checks, adversary, impact, proposal)
    return Packet(
        pr_id=pr_id, title="A bounded claim update",
        trigger=trigger,
        repo={"base_commit": "abc123", "branch": f"epr/{pr_id}"},
        effort=effort, review_context="full-kb", runs=runs,
        scan={"roots": ["claim:old"], "source_set": ["source:a"],
              "hop_limit": effort.hop_limit, "candidate_limit": effort.candidate_limit,
              "network": "off", "exclusions": ["beyond declared scope"],
              "parse_failures": []},
        corpus_manifest=manifest,
        deltas=[delta], grounding=grounding,
        impact=impact,
        checks=checks, adversary=adversary, open_questions=open_questions,
        suggested_disposition=disposition)


def packet_with_hard_failure_and_insufficient() -> Packet:
    return packet_for(finding_status="insufficient", hard_failure=True)


def packet_with_complete_trace() -> Packet:
    return packet_for()


def write_demo(tmp_path: Path, packet: Packet | None = None) -> tuple[Path, Path]:
    packet = packet or packet_for()
    demo = tmp_path / "demo"
    for directory in ("packets", "baselines", "diffs", "sources"):
        (demo / directory).mkdir(parents=True, exist_ok=True)
    packet_path = demo / "packets" / f"{packet.pr_id}.json"
    packet_path.write_text(json.dumps(packet.artifact_dict(), indent=2))
    (demo / "baselines" / "case.json").write_text(json.dumps({
        "schema_version": "epr.baseline.v1",
        "review_markdown": "Ordinary review text.", "recommendation": "merge",
        "runner": "codex", "model": None, "prompt_version": "cafebabe",
        "input_sha256": "0" * 64, "usage": None, "attempts": 2,
        "provenance_note": "Recorded live on the exact matched input.",
    }))
    fixture = tmp_path / "fixtures" / "test-wiki"
    (fixture / "claims").mkdir(parents=True)
    (fixture / "topics" / "foundations").mkdir(parents=True)
    (fixture / "claims" / "old.md").write_text(
        "---\nid: old\nstatement: All systems work.\n---\n\nBase discussion.\n"
    )
    (fixture / "claims" / "trigger-only.md").write_text(
        "---\nid: trigger-only\nstatement: Trigger context.\n---\n\nTrigger-only entity.\n"
    )
    (fixture / "topics" / "foundations" / "test.md").write_text(
        "---\ntitle: Test foundations\n---\n\nThe bounded topic body.\n"
    )
    (fixture / "topics" / "foundations" / "hard-only.md").write_text(
        "---\ntitle: Hard-check context\n---\n\nHard-check-only entity.\n"
    )
    (demo / "diffs" / "case.diff").write_text(
        "diff --git a/claims/old.md b/claims/old.md\n"
        "index 1111111..2222222 100644\n"
        "--- a/claims/old.md\n"
        "+++ b/claims/old.md\n"
        "@@ -1,6 +1,6 @@\n"
        " ---\n"
        " id: old\n"
        "-statement: All systems work.\n"
        "+statement: Some systems work.\n"
        " ---\n"
        " \n"
        " Base discussion.\n"
    )
    (demo / "sources" / "source-a.md").write_text(
        "---\nid: source:a\n---\n\n## Result\n\nSome systems work.\n" + MALICIOUS
    )
    (demo / "results.json").write_text(json.dumps({
        "schema_version": "epr.results.v1",
        "rows": [{
            "case_id": "case", "tier": packet.effort.tier, "method": "epr",
            "defect_id": "scope", "caught": True, "unsupported_blocker": False,
            "suggested_disposition": "narrow",
        }],
    }))
    manifest = {
        "schema_version": "epr.demo.v1", "default_case": "case",
        "results": "results.json",
        "cases": [{
            "id": "case", "label": "Synthetic case", "kind": "seeded_defect",
            "description": "A minimal viewer fixture.", "diff": "diffs/case.diff",
            "fixture": "fixtures/test-wiki",
            "baseline": "baselines/case.json",
            "sources": {"source:a": "sources/source-a.md"},
            "packets": {packet.effort.tier: {
                "path": f"packets/{packet.pr_id}.json", "sha256": packet.sha256(),
            }},
        }],
    }
    manifest_path = demo / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2))
    return manifest_path, packet_path


def viewer_data(html: str) -> dict:
    match = re.search(
        r'<script id="epr-data" type="application/json">(.*?)</script>',
        html, re.DOTALL,
    )
    assert match
    return json.loads(match.group(1))


@pytest.fixture(scope="module")
def committed_viewer_data(tmp_path_factory) -> dict:
    output = tmp_path_factory.mktemp("committed-viewer") / "index.html"
    return viewer_data(build(
        ROOT / "demo" / "manifest.json", output_path=output,
    ).read_text())


def displayed_entity_refs(packet: dict) -> set[str]:
    refs = {
        f"claim:{delta['claim_id']}"
        for delta in packet.get("deltas", [])
    }
    refs.update(
        f"topic:{delta['topic']}"
        for delta in packet.get("deltas", [])
        if delta.get("topic")
    )
    refs.update(packet.get("scan", {}).get("roots", []))
    refs.update(
        item.get("target", "") for item in packet.get("impact", [])
    )
    refs.update(
        item.get("target", "")
        for item in packet.get("checks", {}).get("model", [])
    )
    refs.update(
        location
        for item in packet.get("checks", {}).get("hard", [])
        for location in item.get("locations", [])
    )
    trigger_ref = packet.get("trigger", {}).get("ref")
    if trigger_ref:
        refs.add(trigger_ref)
    return {
        ref for ref in refs
        if ref.startswith(("claim:", "topic:"))
    }


def test_canonical_displayed_entity_references_have_bundled_text(
    committed_viewer_data,
):
    missing = {}
    noncanonical = {}
    for case in committed_viewer_data["cases"]:
        entities = case["entities"]
        refs = set()
        for tier in case["tiers"].values():
            refs.update(displayed_entity_refs(tier["packet"]))
        malformed = sorted(
            ref for ref in refs
            if not re.fullmatch(
                r"(?:claim:[a-z0-9][a-z0-9-]*|"
                r"topic:[a-z0-9][a-z0-9/-]*)",
                ref,
            )
        )
        if malformed:
            assert all(not entities.get(ref) for ref in malformed)
            noncanonical[case["id"]] = malformed
        unresolved = sorted(
            ref for ref in refs
            if re.fullmatch(
                r"(?:claim:[a-z0-9][a-z0-9-]*|"
                r"topic:[a-z0-9][a-z0-9/-]*)",
                ref,
            )
            if not entities.get(ref, {}).get("text", "").strip()
        )
        if unresolved:
            missing[case["id"]] = unresolved

    # A CLAIM reference must always bundle its text: that is the object under
    # review. A TOPIC reference may dangle, because `check_links_resolve`
    # deliberately exempts topics ("topic stubs may legitimately lag") — so a
    # review can file a new claim under a topic page that does not exist yet,
    # and the viewer shows that reference as unresolved rather than inventing it.
    unresolved_claims = {
        case_id: [ref for ref in refs if ref.startswith("claim:")]
        for case_id, refs in missing.items()
        if any(ref.startswith("claim:") for ref in refs)
    }
    assert unresolved_claims == {}
    assert missing == {
        "kbrun-attn-1": ["topic:interpretability/attention-explanations"],
    }
    # Preserve the immutable model-emitted pseudo-reference as visibly
    # unresolved; do not silently promote it into a canonical KB identity.
    assert noncanonical == {
        "s2-omitted-undercutter": [
            "claim:neutron-star-survival-constrains-above-lhc-collisions "
            "rationale",
        ],
    }


def test_only_living_knowledge_bases_are_browsable(committed_viewer_data):
    """Fixtures are experiment inputs, not knowledge to browse.

    Every fixture byte is hash-bound into the recorded study, so a fixture can
    never change; presenting one as a knowledge base alongside its living
    successor put six near-duplicate names in front of a reader and invited the
    idea that the pinned snapshot was somewhere to work. The study still binds
    the fixtures — they are simply no longer a destination.
    """
    categories = {
        kb["id"]: kb["category"] for kb in committed_viewer_data["kbs"]
    }
    assert categories == {
        "covid-origins": "living",
        "lhc-safety": "living",
        "attention": "living",
        "eggs": "living",
    }
    assert [kb["id"] for kb in committed_viewer_data["kbs"]] == [
        "lhc-safety", "eggs", "covid-origins", "attention",
    ]


def test_a_review_filed_under_a_successor_names_the_snapshot_it_read(
    committed_viewer_data,
):
    """A case that ran against a pinned fixture is filed under that fixture's
    living successor. Filing is not a claim about where the review ran, so the
    case has to say which snapshot it actually read."""
    read_a_fixture = [
        case for case in committed_viewer_data["cases"]
        if str(case.get("reviewed_against", "")).startswith("fixtures/")
    ]
    assert read_a_fixture

    for case in read_a_fixture:
        if case["kb"] is None:
            # The constructed study scenarios ran against synthetic w3 fixtures
            # that have no living successor. They remain audit data rather than
            # being filed under a living knowledge base.
            assert case["section"] == "Context-only study"
            assert "w3-" in case["reviewed_against"]
        else:
            assert case["kb"] in {"attention", "lhc-safety", "eggs"}

    # The live runs ran against the living KBs themselves and carry no such note.
    for case in committed_viewer_data["cases"]:
        if case["id"].startswith("kbrun-"):
            assert case["reviewed_against"].startswith("kbs/")


def test_every_live_kb_run_is_filed_under_its_knowledge_base(
    committed_viewer_data,
):
    runs = [
        case for case in committed_viewer_data["cases"]
        if case["id"].startswith("kbrun-")
    ]
    kb_ids = {kb["id"] for kb in committed_viewer_data["kbs"]}

    assert len(runs) >= 9
    for case in runs:
        assert case["kb"] in kb_ids
        # Each run ships exactly one packet, at the effort it actually ran.
        assert len(case["tiers"]) == 1
        packet = next(iter(case["tiers"].values()))["packet"]
        assert packet["suggested_disposition"] in {
            "merge", "narrow", "request_changes", "open_issue",
        }
    # No decision is claimed for any of them.
    assert not any(
        case["id"].startswith("kbrun-")
        and case["tiers"] and
        next(iter(case["tiers"].values()))["packet"]["pr_id"]
        in (committed_viewer_data.get("decisions") or {})
        for case in runs
    )


def test_full_text_lhc_sources_bundle_the_pinned_raw_payload(
    committed_viewer_data,
):
    fixture = ROOT / "fixtures" / "lhc-wiki"
    state = kb.load(fixture)
    full_text_ids = {
        entity.id for entity in state.entities.values()
        if entity.kind == "source"
        and entity.front.get("ingest_scope") == "full_text"
    }
    assert full_text_ids == {"arxiv:0806.3381", "arxiv:0808.1415"}
    case = next(
        item for item in committed_viewer_data["cases"]
        if item["id"] == "lhc-transport-gap"
    )
    for source_id in full_text_ids:
        raw_path = fixture / "sources" / "raw" / (
            f"{kb.sanitize_source_id(source_id)}.txt"
        )
        bundled = case["sources"][source_id]
        assert bundled["path"] == raw_path.relative_to(ROOT).as_posix()
        # Source text is deduplicated into one shared map keyed by content hash;
        # the case holds the key. The pinned bytes must still resolve exactly.
        text = committed_viewer_data["source_texts"][bundled["text_key"]]
        assert text == raw_path.read_text()
        assert len(text) > 40_000


def test_identical_source_text_is_embedded_exactly_once(committed_viewer_data):
    """The payload diet must not cost reachability: every key resolves."""
    texts = committed_viewer_data["source_texts"]
    keys = [
        bundle["text_key"]
        for case in committed_viewer_data["cases"]
        for bundle in case["sources"].values()
        if bundle.get("text_key")
    ]
    assert keys
    assert all(key in texts for key in keys)
    # The same paper cited by several cases is stored once, not once per case.
    assert len(set(keys)) < len(keys)
    assert len(texts) == len(set(keys))
    assert len(set(texts.values())) == len(texts)


def test_live_attempt_receipts_are_embedded_once(committed_viewer_data):
    """Receipts used to be serialized twice: globally and inside each case."""
    assert committed_viewer_data["results"]["live_attempts"]
    assert all("live_attempts" not in case for case in committed_viewer_data["cases"])


def add_complete_live_matrix(manifest: Path) -> tuple[Path, Path]:
    demo = manifest.parent
    live_root = demo / "live" / "v2"
    comparison_sha = None
    final_paths: list[Path] = []
    observation = STRICT_LIVE_HELPERS["_comparison"](
        "scope", caught=True, caught_via="diff_or_cited"
    )
    common_inputs = {"viewer": "strict-live-matrix"}
    for method in ("ordinary-live", "epr-live"):
        run_id = method + "-01"
        path, final = STRICT_LIVE_HELPERS["_write_final"](
            live_root,
            "case",
            run_id,
            status="recorded",
            eligible=True,
            method=method,
            effort_tier="thorough",
            comparisons=[observation],
            outcome="request_changes",
            inputs=common_inputs,
        )
        if comparison_sha is None:
            comparison_sha = final["inputs"]["comparison"]["sha256"]
        else:
            assert comparison_sha == final["inputs"]["comparison"]["sha256"]
        final_paths.append(path)

    plan = {
        "schema_version": LIVE_SUMMARY["STUDY_PLAN_SCHEMA"],
        "head_to_head_methods": ["ordinary-live", "epr-live"],
        "matrix_requirements": [{
            "case_id": "case", "effort_tier": "thorough",
            "input_version": "v1", "input_contract_status": "bound",
            "expected_comparison_sha256": comparison_sha,
            "minimum_runs_per_arm": 1,
            "required_methods": ["ordinary-live", "epr-live"],
            "study": "viewer-test",
        }],
        "scaling_plan": [],
    }
    plan_path = demo / "live-study-plan.json"
    bind_publication_quarantine(plan_path, plan)
    plan_path.write_text(json.dumps(plan, indent=2, sort_keys=True) + "\n")
    ledger = LIVE_SUMMARY["summarize_live"](live_root, plan_path)
    ledger_path = demo / "live-results.json"
    ledger_path.write_text(json.dumps(ledger, indent=2, sort_keys=True) + "\n")
    ledger_sha = hashlib.sha256(ledger_path.read_bytes()).hexdigest()
    result_rows = DEMO_BUILDER["_published_live_rows"](
        ledger, ledger_sha256=ledger_sha, known_cases={"case"}
    )
    results_path = demo / "results.json"
    results = json.loads(results_path.read_text())
    results["rows"].extend(result_rows)
    results_path.write_text(json.dumps(results, indent=2, sort_keys=True) + "\n")
    raw_manifest = json.loads(manifest.read_text())
    raw_manifest["live_results"] = "live-results.json"
    manifest.write_text(json.dumps(raw_manifest, indent=2, sort_keys=True) + "\n")
    return ledger_path, final_paths[0]


def refresh_live_ledger(manifest: Path) -> dict:
    demo = manifest.parent
    ledger = LIVE_SUMMARY["summarize_live"](
        demo / "live" / "v2", demo / "live-study-plan.json"
    )
    ledger_path = demo / "live-results.json"
    ledger_path.write_text(json.dumps(ledger, indent=2, sort_keys=True) + "\n")
    ledger_sha = hashlib.sha256(ledger_path.read_bytes()).hexdigest()
    results_path = demo / "results.json"
    results = json.loads(results_path.read_text())
    for row in results["rows"]:
        if row.get("provenance_kind") == "live_matrix_row":
            row["provenance_ledger_sha256"] = ledger_sha
    results_path.write_text(json.dumps(results, indent=2, sort_keys=True) + "\n")
    return ledger


def bind_scaling_adjudication(plan_path: Path, plan: dict) -> None:
    artifact = {
        "cells": [
            {
                field: item.get(field)
                for field in LIVE_SUMMARY[
                    "SCALING_ADJUDICATION_CELL_FIELDS"
                ]
            }
            for item in plan["scaling_plan"]
        ],
        "finding_adjudications": [],
        "schema_version": LIVE_SUMMARY["SCALING_ADJUDICATION_SCHEMA"],
        "scoring_policy": LIVE_SUMMARY["SCALING_ADJUDICATION_POLICY"],
    }
    artifact_path = plan_path.with_name("live-scaling-adjudication.json")
    artifact_path.write_text(json.dumps(artifact, indent=2, sort_keys=True) + "\n")
    plan["scaling_adjudication"] = {
        "algorithm": "sha256",
        "path": artifact_path.name,
        "path_scope": "study-plan",
        "schema_version": LIVE_SUMMARY["SCALING_ADJUDICATION_SCHEMA"],
        "sha256": hashlib.sha256(artifact_path.read_bytes()).hexdigest(),
    }


def bind_publication_quarantine(plan_path: Path, plan: dict) -> None:
    source = ROOT / "demo" / "live-publication-quarantine.json"
    artifact_path = plan_path.with_name("live-publication-quarantine.json")
    shutil.copyfile(source, artifact_path)
    plan["publication_quarantine"] = {
        "algorithm": "sha256",
        "path": artifact_path.name,
        "path_scope": "study-plan",
        "schema_version": LIVE_SUMMARY["PUBLICATION_QUARANTINE_SCHEMA"],
        "sha256": hashlib.sha256(artifact_path.read_bytes()).hexdigest(),
    }


def set_untrusted_packet_locator(manifest: Path, packet_path: Path, locator: str) -> None:
    packet_raw = json.loads(packet_path.read_text())
    packet_raw["grounding"][0]["locator"]["file"] = locator
    for index, run in enumerate(packet_raw["runs"]):
        payload = run["payload"]
        payload["packet_draft"]["grounding"] = packet_raw["grounding"]
        packet_raw["runs"][index] = audited_review_run(
            run["stage"], run["role"], run["sample_index"], payload,
            run["normalized_output"],
        ).model_dump(mode="json")
    packet = Packet.model_validate(packet_raw)
    packet_path.write_text(json.dumps(packet.artifact_dict()))
    raw = json.loads(manifest.read_text())
    raw["cases"][0]["sources"] = {}
    raw["cases"][0]["packets"]["thorough"]["sha256"] = packet.sha256()
    manifest.write_text(json.dumps(raw))
    (manifest.parent / "sources" / "source-a.md").unlink()


def test_build_is_deterministic_and_emits_only_index(tmp_path):
    manifest, _ = write_demo(tmp_path)
    output = build(manifest)
    first = output.read_bytes()
    assert build(manifest).read_bytes() == first
    assert [path.relative_to(tmp_path).as_posix()
            for path in tmp_path.rglob("*") if path.is_file() and "dist" in path.parts] == [
                "dist/index.html"
            ]
    data = viewer_data(first.decode())
    assert data["schema_version"] == "epr.viewer.v2"
    assert data["cases"][0]["tiers"]["thorough"]["packet_sha256"] == packet_for().sha256()
    baseline = data["cases"][0]["baseline"]
    assert baseline["attempts"] == 2
    assert baseline["provenance_note"].startswith("Recorded live")
    assert baseline["input_sha256"] == "0" * 64
    assert "shortHash(demoCase.baseline.input_sha256)" in first.decode()
    entities = data["cases"][0]["entities"]
    assert entities["claim:old"]["version"] == "proposed"
    assert "statement: Some systems work." in entities["claim:old"]["text"]
    assert entities["topic:foundations/test"]["version"] == "current"
    assert "The bounded topic body." in entities["topic:foundations/test"]["text"]


def test_viewer_renders_a_custom_effort_tier(tmp_path):
    """An overridden run is a first-class packet, not a build error."""
    effort = pipeline.resolve_effort("thorough", samples=5, roles=5)
    assert effort.tier == "custom"
    packet = packet_for(effort=effort)
    manifest_path, _ = write_demo(tmp_path, packet)

    data = viewer_data(
        build(manifest_path, output_path=tmp_path / "index.html").read_text())
    case = data["cases"][0]
    assert set(case["tiers"]) == {"custom"}
    assert case["tiers"]["custom"]["packet"]["effort"]["check_samples"] == 5


def test_tier_picker_lists_presets_first_then_any_custom_tier():
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node is optional; browser execution remains a separate gate")
    shell = (ROOT / "src" / "epr" / "viewer_shell.html").read_text()
    function = re.search(
        r"function availableTiers\(demoCase\) \{[\s\S]*?\n    \}", shell)
    assert function, "the tier picker must stay a named function"

    program = (
        'const EFFORT = ["focused", "thorough", "adversarial"];\n'
        + function.group(0)
        + "\nconsole.log(JSON.stringify(availableTiers({tiers: "
          '{custom: 1, thorough: 1, focused: 1}})));'
    )
    completed = subprocess.run(
        [node, "-"], input=program, text=True, check=True, capture_output=True)
    assert json.loads(completed.stdout) == ["focused", "thorough", "custom"]


def test_inline_viewer_javascript_parses_when_node_is_available():
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node is optional; browser execution remains a separate gate")
    shell = (ROOT / "src" / "epr" / "viewer_shell.html").read_text()
    scripts = re.findall(
        r"<script(?: [^>]*)?>([\s\S]*?)</script>", shell
    )

    assert len(scripts) == 2
    subprocess.run(
        [node, "--check", "-"], input=scripts[-1], text=True,
        check=True, capture_output=True,
    )


def test_primary_enum_labels_use_the_explicit_vocabulary():
    shell = (ROOT / "src" / "epr" / "viewer_shell.html").read_text()

    # Enum values route through the explicit LABELS vocabulary with a plain
    # humanization fallback; data strings (titles, labels, summaries) render
    # verbatim from the manifest and packets.
    assert "const LABELS = {" in shell
    for binding in (
        "text: labelFor(name)",
        "text: labelFor(packet.trigger.kind)",
        'text: "Suggested: " + labelFor(packet.suggested_disposition)',
        "const status = labelFor(attempt.status",
        "const method = labelFor(attempt.method",
        "const tier = labelFor(attempt.effort_tier",
        "text: labelFor(row.method)",
        "text: labelFor(row.suggested_disposition)",
        "row.caught_via ? labelFor(row.caught_via)",
    ):
        assert binding in shell

    # Identifiers and hashes may remain verbatim in secondary mono/path rows,
    # but enum-like values must not be wired straight into primary labels.
    for direct_binding in (
        "text: packet.trigger.kind",
        "text: packet.suggested_disposition",
        "text: attempt.status",
        "text: attempt.method",
        "text: attempt.effort_tier",
        "text: row.method",
        "text: row.suggested_disposition",
    ):
        assert direct_binding not in shell

    # The old runtime normalizer and its acronym patch-ups are gone: casing
    # is fixed in the data, not repaired at render time.
    assert "function sentence(" not in shell
    assert "function casePurpose(" not in shell
    assert '.replace(/\\bEpr\\b/g' not in shell
    assert '.replace(/\\bKb\\b/g' not in shell


def test_embedded_packet_is_a_hash_only_audit_projection(tmp_path):
    manifest, _ = write_demo(tmp_path, packet_with_complete_trace())
    packet = viewer_data(build(manifest).read_text())["cases"][0]["tiers"][
        "thorough"]["packet"]
    run = packet["runs"][0]
    assert "normalized_output" not in run
    assert run["attempts"] == 1
    assert run["output_sha256"]
    assert set(run["attempt_traces"][0]) == {
        "assembled_input_sha256", "raw_output_sha256",
        "normalized_output_sha256", "validation_error_present",
    }
    assert not run["attempt_traces"][0]["validation_error_present"]
    assert "payload" not in run
    assert run["payload_sha256"]


def test_viewer_rejects_a_downgraded_current_packet(tmp_path):
    manifest, packet_path = write_demo(tmp_path)
    raw = json.loads(packet_path.read_text())
    raw["schema_version"] = "epr.v1"
    packet_path.write_text(json.dumps(raw))
    with pytest.raises(BuildError, match="invalid Packet"):
        build(manifest)


def test_source_text_cannot_escape_json_and_core_controls_are_baked(tmp_path):
    manifest, _ = write_demo(tmp_path)
    html = build(manifest).read_text()
    assert "</script><img" not in html
    assert "\\u003c/script\\u003e\\u003cimg" in html
    assert html.count('<script id="epr-data"') == 1
    assert "innerHTML" not in html
    for label in (
        "case-rail", "effort-switch", "Raw file diff",
        "Epistemic Version Control", "Knowledge bases",
        "What changed", "Evidence", "Concerns", "Details",
        "Request changes", "Download request changes decision record",
        "Read full bundled source", "found no concerns.",
        "Caught via",
    ):
        assert label in html
    assert "if (tiers.length > 1)" in html
    assert "Provenance matters" not in html
    assert "Bounded locality" not in html
    data = viewer_data(html)
    assert MALICIOUS in data["source_texts"][
        data["cases"][0]["sources"]["source:a"]["text_key"]
    ]
    assert 'makeDecision("open_issue"' in html
    assert '"Disposition"' in html
    assert "row.caught == null" in html


def test_primary_concerns_include_hard_failures_but_not_insufficient_rows(tmp_path):
    manifest, _ = write_demo(tmp_path, packet_with_hard_failure_and_insufficient())
    html = build(manifest).read_text()
    findings_source = html.split("function renderFindings", 1)[1].split(
        "function renderFileDiff", 1
    )[0]
    assert 'hardRows.filter(item => item.status === "fail")' in findings_source
    assert 'modelRows.filter(item => item.status === "concern")' in findings_source
    assert 'modelRows.filter(item => item.status === "insufficient")' in findings_source
    assert 'item.status !== "pass"' not in findings_source
    assert "Deterministic gate failed" in findings_source
    assert "returned insufficient evidence to judge." in findings_source
    assert "Established status needs two independent supporting sources." in html


def test_header_uses_trigger_note_and_register_uses_manifest_labels(tmp_path):
    manifest, _ = write_demo(tmp_path)
    html = build(manifest).read_text()
    header_source = html.split("function renderHeader", 1)[1].split(
        "function renderCaseResult", 1
    )[0]
    register_source = html.split("function prRow", 1)[1].split(
        "function matchesQuery", 1
    )[0]
    assert 'text: packet.trigger.note || demoCase.summary ||' in header_source
    assert 'text: demoCase.summary || packet.trigger.note ||' not in header_source
    assert "Check the scope." in html
    # Register rows show the manifest label and summary verbatim — there is
    # no hardcoded narrative map in the shell.
    assert 'text: demoCase.label' in register_source
    assert "demoCase.summary" in register_source
    assert "function casePurpose" not in html
    # Navigation is KB-centric: rail groups, not a case list.
    assert '"Knowledge bases"' in html
    rail_source = html.split("function renderRail", 1)[1].split(
        "function renderKbCard", 1
    )[0]
    assert 'text: "Evidence"' not in rail_source
    assert '"Controlled study"' not in rail_source
    assert 'dispositionChip("Suggested", packet.suggested_disposition)' in html
    case_why_css = html.split(".case-why {", 1)[1].split("}", 1)[0]
    assert "text-overflow" not in case_why_css
    assert "white-space" not in case_why_css


def test_mobile_breakpoints_and_full_rail_purposes_are_static_invariants(tmp_path):
    manifest, _ = write_demo(tmp_path)
    html = build(manifest).read_text()
    tablet = html.split("@media (max-width: 900px)", 1)[1].split(
        "@media (max-width: 520px)", 1
    )[0]
    phone = html.split("@media (max-width: 520px)", 1)[1].split("</style>", 1)[0]
    assert ".app-shell { display: block; }" in tablet
    assert ".case-rail" in tablet and "display: flex" in tablet
    assert "overflow-x: auto" in tablet
    assert ".case-list { display: flex; flex: 0 0 auto;" in tablet
    assert ".case-button { width: 220px; }" in tablet
    assert ".case-why { display: none; }" in tablet
    assert ".workspace { padding-inline: 10px; }" in phone
    assert "grid-template-columns: 1fr" in phone


def test_case_comparisons_use_only_complete_live_matrix_rows(tmp_path):
    output = tmp_path / "committed-viewer.html"
    rendered = build(
        ROOT / "demo" / "manifest.json", output_path=output
    ).read_text()
    data = viewer_data(rendered)
    rows = [
        row for row in data["results"]["rows"]
        if row.get("provenance_kind") == "live_matrix_row"
        and row["case_id"].startswith(("s1-", "s2-", "s3-"))
    ]

    actual = {}
    for case_id in (
        "s1-correlated-independence",
        "s2-omitted-undercutter",
        "s3-transport-bridge-memory",
    ):
        actual[case_id] = {}
        for method in ("ordinary-live", "context-ablation", "epr-live"):
            arm = [
                row for row in rows
                if row["case_id"] == case_id and row["method"] == method
            ]
            actual[case_id][method] = (
                sum(row["caught"] is True for row in arm), len(arm)
            )

    assert len(rows) == 27
    assert actual == {
        "s1-correlated-independence": {
            "ordinary-live": (0, 3),
            "context-ablation": (0, 3),
            "epr-live": (0, 3),
        },
        "s2-omitted-undercutter": {
            "ordinary-live": (0, 3),
            "context-ablation": (0, 3),
            "epr-live": (1, 3),
        },
        "s3-transport-bridge-memory": {
            "ordinary-live": (0, 3),
            "context-ablation": (0, 3),
            "epr-live": (3, 3),
        },
    }
    comparison_source = rendered.split("function liveMatrixRows", 1)[1].split(
        "function renderChanges", 1
    )[0]
    assert 'row.provenance_kind === "live_matrix_row"' in comparison_source
    assert "Live comparison · matched" in comparison_source
    assert "full KB context" in comparison_source


def test_raw_file_diff_is_reachable_in_details_not_a_primary_mode():
    shell = (ROOT / "src" / "epr" / "viewer_shell.html").read_text()
    header_source = shell.split("function renderHeader", 1)[1].split(
        "function renderCaseResult", 1
    )[0]
    details_source = shell.split("function renderDetails", 1)[1].split(
        "function safeFilename", 1
    )[0]

    assert "state.mode" not in shell
    assert "Review object" not in header_source
    assert "diff-switch" not in header_source
    assert "demoCase.diff ? renderFileDiff(demoCase) : null" in details_source
    assert "Raw file diff" in shell


def test_trigger_and_hard_check_kb_references_are_bundled(tmp_path):
    packet = packet_for(
        trigger_ref="claim:trigger-only",
        hard_location="topic:foundations/hard-only",
    )
    manifest, _ = write_demo(tmp_path, packet)
    entities = viewer_data(build(manifest).read_text())["cases"][0]["entities"]
    assert "Trigger-only entity." in entities["claim:trigger-only"]["text"]
    assert "Hard-check-only entity." in entities[
        "topic:foundations/hard-only"
    ]["text"]


@pytest.mark.parametrize("locator_kind", ["absolute", "traversal", "repo_file"])
def test_untrusted_source_locator_cannot_read_outside_source_roots(tmp_path, locator_kind):
    manifest, packet_path = write_demo(tmp_path)
    secret = tmp_path / "secret.txt"
    secret.write_text("DO NOT BAKE THIS SECRET")
    locators = {
        "absolute": str(secret),
        "traversal": "sources/../../secret.txt",
        "repo_file": "secret.txt",
    }
    set_untrusted_packet_locator(manifest, packet_path, locators[locator_kind])
    html = build(manifest).read_text()
    # Assert against the whole baked file, not one field: the allow-list must
    # keep the secret out of the artifact entirely, wherever text is embedded.
    assert "DO NOT BAKE THIS SECRET" not in html


def test_source_symlink_cannot_escape_allowlisted_root(tmp_path):
    manifest, packet_path = write_demo(tmp_path)
    secret = tmp_path / "secret.txt"
    secret.write_text("DO NOT FOLLOW THIS LINK")
    link = tmp_path / "demo" / "sources" / "escape.md"
    link.symlink_to(secret)
    set_untrusted_packet_locator(manifest, packet_path, "sources/escape.md")
    assert "DO NOT FOLLOW THIS LINK" not in build(manifest).read_text()


def test_kb_entity_symlink_cannot_escape_allowlisted_root(tmp_path):
    manifest, _ = write_demo(tmp_path)
    secret = tmp_path / "secret-topic.md"
    secret.write_text("DO NOT BUNDLE THIS ENTITY")
    topic = tmp_path / "fixtures" / "test-wiki" / "topics" / "foundations" / "test.md"
    topic.unlink()
    topic.symlink_to(secret)
    entity = viewer_data(build(manifest).read_text())["cases"][0]["entities"][
        "topic:foundations/test"
    ]
    assert entity["text"] == ""
    assert "DO NOT BUNDLE THIS ENTITY" not in entity["text"]


def test_proposed_entity_diff_must_match_allowlisted_base(tmp_path):
    manifest, _ = write_demo(tmp_path)
    claim = tmp_path / "fixtures" / "test-wiki" / "claims" / "old.md"
    claim.write_text(claim.read_text().replace("All systems", "Different systems"))
    with pytest.raises(BuildError, match="diff does not match allow-listed base"):
        build(manifest)


def test_aggregate_quotes_are_stably_deduplicated(tmp_path):
    thorough = packet_for("thorough")
    manifest, _ = write_demo(tmp_path, thorough)
    focused = packet_for("focused", "focused-fixture")
    focused_path = tmp_path / "demo" / "packets" / "focused.json"
    focused_path.write_text(json.dumps(focused.artifact_dict()))
    raw = json.loads(manifest.read_text())
    raw["cases"][0]["packets"]["focused"] = {
        "path": "packets/focused.json", "sha256": focused.sha256(),
    }
    manifest.write_text(json.dumps(raw))
    source = viewer_data(build(manifest).read_text())["cases"][0]["sources"]["source:a"]
    assert len(source["quotes"]) == 1


def test_hash_mismatch_is_rejected(tmp_path):
    manifest, _ = write_demo(tmp_path)
    data = json.loads(manifest.read_text())
    data["cases"][0]["packets"]["thorough"]["sha256"] = "0" * 64
    manifest.write_text(json.dumps(data))
    with pytest.raises(BuildError, match="packet hash mismatch"):
        build(manifest)


def test_extra_fake_packet_is_never_labeled_live(tmp_path):
    manifest, _ = write_demo(tmp_path)
    designed = packet_for("focused", "designed-question")
    designed_path = tmp_path / "designed.json"
    designed_path.write_text(json.dumps(designed.artifact_dict(), indent=2))
    html = build(manifest, extra_packets=[designed_path]).read_text()
    data = viewer_data(html)
    case = next(
        item for item in data["cases"]
        if item["id"] == "designed-designed-question"
    )
    assert case["section"] == "Designed packets"
    assert case["kind"] == "designed_run"
    assert case["evidence_label"] == "Designed FakeRunner example"
    assert case["tiers"]["focused"]["packet_sha256"] == designed.sha256()
    assert case["diff"] == ""
    assert all(item["section"] != "Live runs" for item in data["cases"])


@pytest.mark.parametrize("runner", ["codex", "manual", "unknown-adapter"])
def test_unbound_non_fake_packet_is_never_labeled_live(tmp_path, runner):
    manifest, _ = write_demo(tmp_path)
    value = packet_for("focused", "live-question").artifact_dict()
    for run in value["runs"]:
        run["runner"] = runner
        run["model"] = "unbound-model"
    local = Packet.model_validate(value)
    local_path = tmp_path / "local.json"
    local_path.write_text(json.dumps(local.artifact_dict(), indent=2))

    data = viewer_data(build(manifest, extra_packets=[local_path]).read_text())
    case = next(item for item in data["cases"] if item["id"] == "local-live-question")

    assert case["section"] == "Local packets"
    assert case["kind"] == "local_run"
    assert case["evidence_label"] == "Validated local packet"
    assert case["tiers"]["focused"]["packet_sha256"] == local.sha256()
    assert all(item["section"] != "Live runs" for item in data["cases"])


def test_mixed_manifest_tiers_keep_tier_specific_evidence_labels(tmp_path):
    thorough = packet_for("thorough")
    manifest, _ = write_demo(tmp_path, thorough)
    focused = packet_for("focused", "focused-fixture")
    focused_path = tmp_path / "demo" / "packets" / "focused.json"
    focused_path.write_text(json.dumps(focused.artifact_dict()))
    value = thorough.artifact_dict()
    for run in value["runs"]:
        run["runner"] = "codex"
    local_thorough = Packet.model_validate(value)
    thorough_path = tmp_path / "demo" / "packets" / "thorough.json"
    thorough_path.write_text(json.dumps(local_thorough.artifact_dict()))
    raw = json.loads(manifest.read_text())
    raw["cases"][0]["packets"] = {
        "focused": {"path": "packets/focused.json", "sha256": focused.sha256()},
        "thorough": {
            "path": "packets/thorough.json",
            "sha256": local_thorough.sha256(),
        },
    }
    manifest.write_text(json.dumps(raw))

    case = viewer_data(build(manifest).read_text())["cases"][0]

    assert case["evidence_label"] == "Mixed packet provenance"
    assert case["tiers"]["focused"]["evidence_label"] == (
        "Designed FakeRunner example"
    )
    assert case["tiers"]["thorough"]["evidence_label"] == (
        "Validated local packet"
    )


def test_manifest_fake_packets_have_primary_designed_labels(tmp_path):
    manifest, _ = write_demo(tmp_path)
    html = build(manifest).read_text()
    data = viewer_data(html)

    assert data["cases"][0]["evidence_class"] == "designed"
    assert data["cases"][0]["evidence_label"] == "Designed FakeRunner example"
    assert "row.evidence_label || row.evidence" in html
    assert "evidence-label evidence-" in html
    assert "entry.evidence_label || demoCase.evidence_label" in html


def test_results_cannot_self_assert_live_provenance(tmp_path):
    manifest, _ = write_demo(tmp_path)
    results_path = tmp_path / "demo" / "results.json"
    raw = json.loads(results_path.read_text())
    raw["rows"][0]["evidence_class"] = "historical_live"
    raw["rows"][0]["evidence_label"] = "Forged live result"
    results_path.write_text(json.dumps(raw))

    row = viewer_data(build(manifest).read_text())["results"]["rows"][0]

    assert row["evidence_class"] == "designed"
    assert row["evidence_label"] == "Designed FakeRunner example"


def test_complete_live_matrix_is_receipt_bound_and_reachable(tmp_path):
    manifest, _ = write_demo(tmp_path)
    ledger_path, _ = add_complete_live_matrix(manifest)
    results_path = tmp_path / "demo" / "results.json"
    results = json.loads(results_path.read_text())
    for row in results["rows"]:
        if row.get("provenance_kind") == "live_matrix_row":
            row.update({
                "case_id": "forged-case",
                "caught": False,
                "caught_via": "forged-channel",
                "evidence_label": "Forged live label",
                "note": "Forged interpretation",
            })
    results_path.write_text(json.dumps(results, indent=2, sort_keys=True) + "\n")

    html = build(manifest).read_text()
    data = viewer_data(html)
    live_rows = [
        row for row in data["results"]["rows"]
        if row.get("provenance_kind") == "live_matrix_row"
    ]

    assert ledger_path.is_file()
    assert len(live_rows) == 2
    assert {row["case_id"] for row in live_rows} == {"case"}
    assert {row["caught"] for row in live_rows} == {True}
    assert {row["caught_via"] for row in live_rows} == {"diff_or_cited"}
    assert {row["evidence_label"] for row in live_rows} == {
        "Recorded live ordinary review", "Recorded live Epistemic PR",
    }
    assert all("Forged" not in row["note"] for row in live_rows)
    attempts = [
        item for item in data["results"]["live_attempts"]
        if item["case_id"] == "case"
    ]
    assert len(attempts) == 2
    assert {attempt["method"] for attempt in attempts} == {
        "ordinary-live", "epr-live",
    }
    assert all('"eligible_for_live_claim": true' in attempt["receipt_text"]
               for attempt in attempts)
    assert "Live attempt receipts for this tier" in html
    assert "attempt.effort_tier === tier" in html


def test_live_matrix_pointer_must_match_ledger_hash(tmp_path):
    manifest, _ = write_demo(tmp_path)
    add_complete_live_matrix(manifest)
    results_path = tmp_path / "demo" / "results.json"
    results = json.loads(results_path.read_text())
    live_row = next(
        row for row in results["rows"]
        if row.get("provenance_kind") == "live_matrix_row"
    )
    live_row["provenance_ledger_sha256"] = "0" * 64
    results_path.write_text(json.dumps(results))

    with pytest.raises(BuildError, match="live result ledger hash mismatch"):
        build(manifest)


def test_live_matrix_final_bytes_must_match_ledger_and_pointer(tmp_path):
    manifest, _ = write_demo(tmp_path)
    _, final_path = add_complete_live_matrix(manifest)
    final_path.write_text(final_path.read_text() + "\n")

    with pytest.raises(BuildError, match="live-results ledger is stale"):
        build(manifest)


def test_live_matrix_results_cannot_selectively_omit_a_ledger_row(tmp_path):
    manifest, _ = write_demo(tmp_path)
    add_complete_live_matrix(manifest)
    results_path = tmp_path / "demo" / "results.json"
    results = json.loads(results_path.read_text())
    removed = False
    kept = []
    for row in results["rows"]:
        if row.get("provenance_kind") == "live_matrix_row" and not removed:
            removed = True
            continue
        kept.append(row)
    results["rows"] = kept
    results_path.write_text(json.dumps(results, indent=2, sort_keys=True) + "\n")

    with pytest.raises(BuildError, match="do not exactly cover"):
        build(manifest)


def test_forged_live_matrix_interpretation_is_not_accepted(tmp_path):
    manifest, _ = write_demo(tmp_path)
    ledger_path, _ = add_complete_live_matrix(manifest)
    ledger = json.loads(ledger_path.read_text())
    matrix = ledger["matrix_status"][0]
    matrix["minimum_runs_per_arm"] = 999
    matrix["interpretation"]["paragraph"] = "Forged causal uplift claim."
    ledger_path.write_text(json.dumps(ledger, indent=2, sort_keys=True) + "\n")
    forged_sha = hashlib.sha256(ledger_path.read_bytes()).hexdigest()
    results_path = tmp_path / "demo" / "results.json"
    results = json.loads(results_path.read_text())
    for row in results["rows"]:
        if row.get("provenance_kind") == "live_matrix_row":
            row["provenance_ledger_sha256"] = forged_sha
    results_path.write_text(json.dumps(results, indent=2, sort_keys=True) + "\n")

    with pytest.raises(BuildError, match="not derivable from the canonical study plan"):
        build(manifest)


@pytest.mark.parametrize("mode", ["incomplete", "scaling-only"])
def test_nonpublished_recorded_attempts_remain_reachable(tmp_path, mode):
    manifest, _ = write_demo(tmp_path)
    add_complete_live_matrix(manifest)
    plan_path = tmp_path / "demo" / "live-study-plan.json"
    plan = json.loads(plan_path.read_text())
    requirement = plan["matrix_requirements"][0]
    if mode == "incomplete":
        requirement["required_methods"] = [
            "ordinary-live", "context-ablation", "epr-live",
        ]
    else:
        plan["matrix_requirements"] = []
        plan["scaling_plan"] = [{
            "case_id": "case",
            "effort_tier": "thorough",
            "input_version": "v1",
            "input_contract_status": "bound",
            "expected_comparison_sha256": requirement[
                "expected_comparison_sha256"
            ],
            "minimum_runs_per_arm": 1,
            "planned_role_sample_count": 3,
            "required_methods": ["ordinary-live", "epr-live"],
            "scenario": "viewer-scaling-test",
        }]
        bind_scaling_adjudication(plan_path, plan)
    plan_path.write_text(json.dumps(plan, indent=2, sort_keys=True) + "\n")
    ledger = refresh_live_ledger(manifest)
    if mode == "scaling-only":
        assert [
            (
                row["method"],
                row["supported_target_catch_count"],
                row["unmatched_non_merge_run_count"],
                row["supported_non_target_finding_count"],
                row["unsupported_objection_count"],
                row["indeterminate_finding_count"],
                row["finding_adjudication_status"],
            )
            for row in ledger["scaling_rows"]
        ] == [
            ("ordinary-live", 1, 0, 0, 0, 0, "complete"),
            ("epr-live", 1, 0, 0, 0, 0, "complete"),
        ]
    assert ledger["head_to_head_rows"] == []
    results_path = tmp_path / "demo" / "results.json"
    results = json.loads(results_path.read_text())
    results["rows"] = [
        row for row in results["rows"]
        if row.get("provenance_kind") != "live_matrix_row"
    ]
    results_path.write_text(json.dumps(results, indent=2, sort_keys=True) + "\n")

    rendered = build(manifest).read_text()
    data = viewer_data(rendered)
    attempts = data["results"]["live_attempts"]

    assert len(attempts) == 2
    assert {item["claim_status"] for item in attempts} == {
        "not-published-incomplete-or-scaling"
    }
    assert all("not a published head-to-head result" in item["claim_label"]
               for item in attempts)
    if mode == "incomplete":
        assert {item["matrix_status"] for item in attempts} == {"incomplete"}
    else:
        assert {item["scaling_status"] for item in attempts} == {"complete"}
        scaling_rows = data["results"]["scaling_rows"]
        assert [row["method"] for row in scaling_rows] == [
            "ordinary-live", "epr-live"
        ]
        assert [row["supported_target_catch_count"] for row in scaling_rows] == [
            1, 1
        ]
        assert [row["unmatched_non_merge_run_count"] for row in scaling_rows] == [
            0, 0
        ]
        assert [row["promoted_finding_count"] for row in scaling_rows] == [1, 1]
        assert [row["adjudication_required_count"] for row in scaling_rows] == [
            0, 0
        ]
        assert data["results"]["completed_scaling_rows"] == scaling_rows
        assert "Live attempt receipts for this tier" in rendered
        assert "renderStudyPage" not in rendered


def test_committed_scaling_rows_render_all_six_complete_cells(
    tmp_path,
):
    output = tmp_path / "committed-viewer.html"
    rendered = build(
        ROOT / "demo" / "manifest.json", output_path=output
    ).read_text()
    data = viewer_data(rendered)

    assert len(data["results"]["scaling_rows"]) == 12
    assert sum(
        row["complete"] is True
        for row in data["results"]["scaling_rows"]
    ) == 12
    assert len(data["results"]["completed_scaling_rows"]) == 12
    assert {
        (row["scenario"], row["effort_tier"], row["method"])
        for row in data["results"]["completed_scaling_rows"]
    } == {
        (scenario, tier, method)
        for scenario in ("clean-control", "transport-bridge-memory")
        for tier in ("focused", "thorough", "adversarial")
        for method in ("ordinary-live", "epr-live")
    }
    completed = data["results"]["completed_scaling_rows"]
    assert all(
        row["adjudication_schema_version"]
        == "epr.live-scaling-adjudication.v2"
        and row["finding_adjudication_status"] == "complete"
        for row in completed
    )
    for tier in ("focused", "thorough", "adversarial"):
        cell = [
            row for row in completed
            if row["scenario"] == "clean-control"
            and row["effort_tier"] == tier
        ]
        assert len(cell) == 2
        assert sum(row["supported_target_catch_count"] for row in cell) == 0
        assert sum(row["promoted_finding_count"] for row in cell) == 1
        assert sum(row["adjudication_required_count"] for row in cell) == 1
        assert sum(row["supported_non_target_finding_count"] for row in cell) == 1
        assert sum(row["unsupported_objection_count"] for row in cell) == 0
        assert sum(row["indeterminate_finding_count"] for row in cell) == 0

    s3_expected = {
        "focused": (0, 1, 1, 1),
        "thorough": (3, 8, 5, 5),
        "adversarial": (1, 5, 4, 4),
    }
    for tier, expected in s3_expected.items():
        cell = [
            row for row in completed
            if row["scenario"] == "transport-bridge-memory"
            and row["effort_tier"] == tier
        ]
        assert len(cell) == 2
        assert (
            sum(row["supported_target_catch_count"] for row in cell),
            sum(row["promoted_finding_count"] for row in cell),
            sum(row["adjudication_required_count"] for row in cell),
            sum(row["supported_non_target_finding_count"] for row in cell),
        ) == expected
        assert sum(row["unsupported_objection_count"] for row in cell) == 0
        assert sum(row["indeterminate_finding_count"] for row in cell) == 0

    s3_rows = [
        row for row in data["results"]["scaling_rows"]
        if row["scenario"] == "transport-bridge-memory"
    ]
    assert len(s3_rows) == 6
    assert all(
        row["complete"] is True
        and row["unsupported_objection_count"] == 0
        and row["indeterminate_finding_count"] == 0
        and row["finding_adjudication_status"] == "complete"
        for row in s3_rows
    )
    assert "renderStudyPage" not in rendered
    assert "scaling-track" not in rendered


def test_failed_final_for_an_unlisted_case_is_reachable_without_a_claim(tmp_path):
    manifest, _ = write_demo(tmp_path)
    add_complete_live_matrix(manifest)
    failed_path = (
        tmp_path / "demo" / "live" / "v2" /
        "unlisted-case" / "failed-01" / "final.json"
    )
    failed_path.parent.mkdir(parents=True)
    failed_path.write_text(json.dumps({
        "schema_version": "epr.live-attempt.v2",
        "case_id": "unlisted-case",
        "run_id": "failed-01",
        "method": "epr-live",
        "effort_tier": "thorough",
        "status": "failed",
        "phase": "complete",
        "eligible_for_live_claim": False,
        "exit_code": 1,
        "error": "provider unavailable",
    }, indent=2, sort_keys=True) + "\n")
    refresh_live_ledger(manifest)

    data = viewer_data(build(manifest).read_text())
    failed = next(
        item for item in data["results"]["live_attempts"]
        if item["run_id"] == "failed-01"
    )

    assert failed["case_id"] == "unlisted-case"
    assert failed["claim_status"] == "not-eligible"
    assert failed["claim_label"] == "Not eligible for a live result claim"
    assert "provider unavailable" in failed["receipt_text"]


@pytest.mark.parametrize("mode", ["absolute", "traversal", "symlink"])
def test_live_results_ledger_path_is_repo_confined(tmp_path, mode):
    manifest, _ = write_demo(tmp_path)
    ledger_path, _ = add_complete_live_matrix(manifest)
    raw = json.loads(manifest.read_text())
    if mode == "absolute":
        raw["live_results"] = str(ledger_path)
    elif mode == "traversal":
        raw["live_results"] = "../demo/live-results.json"
    else:
        alias = ledger_path.with_name("live-results-alias.json")
        try:
            alias.symlink_to(ledger_path.name)
        except OSError:
            pytest.skip("symlinks are unavailable on this platform")
        raw["live_results"] = alias.name
    manifest.write_text(json.dumps(raw, indent=2, sort_keys=True) + "\n")

    with pytest.raises(BuildError, match="relative path|cannot use symlinks"):
        build(manifest)


@pytest.mark.parametrize("boundary", ["study-plan", "live-root"])
def test_live_evidence_boundaries_cannot_be_symlinks(tmp_path, boundary):
    manifest, _ = write_demo(tmp_path)
    add_complete_live_matrix(manifest)
    if boundary == "study-plan":
        path = tmp_path / "demo" / "live-study-plan.json"
        target = path.with_name("live-study-plan-real.json")
    else:
        path = tmp_path / "demo" / "live" / "v2"
        target = path.with_name("v2-real")
    path.rename(target)
    try:
        path.symlink_to(target.name, target_is_directory=target.is_dir())
    except OSError:
        pytest.skip("symlinks are unavailable on this platform")

    with pytest.raises(BuildError, match="cannot use symlinks"):
        build(manifest)


def test_clean_control_row_is_fully_derived_from_bound_receipt(tmp_path):
    manifest, _ = write_demo(tmp_path)
    raw_manifest = json.loads(manifest.read_text())
    raw_manifest["default_case"] = "pr32-clean"
    raw_manifest["cases"][0]["id"] = "pr32-clean"
    manifest.write_text(json.dumps(raw_manifest))
    clean_dir = tmp_path / "demo" / "live" / "clean-control"
    shutil.copytree(ROOT / "demo" / "live" / "clean-control", clean_dir)
    committed = json.loads((ROOT / "demo" / "results.json").read_text())
    row = next(
        item for item in committed["rows"]
        if item.get("provenance_kind") == "clean_control"
    )
    row.update({
        "case_id": "forged-case",
        "method": "forged live aggregate",
        "suggested_disposition": "request_changes 99/5",
        "unsupported_blocker": True,
        "note": "Forged note",
    })
    (tmp_path / "demo" / "results.json").write_text(json.dumps({
        "schema_version": "epr.results.v1",
        "rows": [row],
    }))

    derived = viewer_data(build(manifest).read_text())["results"]["rows"][0]

    assert derived["case_id"] == "pr32-clean"
    assert derived["method"] == "codex review passes (n=5)"
    assert derived["suggested_disposition"] == "merge 5/5"
    assert derived["unsupported_blocker"] is False
    assert "Forged" not in derived["note"]


def test_clean_control_receipt_alias_cannot_duplicate_aggregate(tmp_path):
    manifest, _ = write_demo(tmp_path)
    raw_manifest = json.loads(manifest.read_text())
    raw_manifest["default_case"] = "pr32-clean"
    raw_manifest["cases"][0]["id"] = "pr32-clean"
    manifest.write_text(json.dumps(raw_manifest))
    clean_dir = tmp_path / "demo" / "live" / "clean-control"
    shutil.copytree(ROOT / "demo" / "live" / "clean-control", clean_dir)
    committed = json.loads((ROOT / "demo" / "results.json").read_text())
    row = next(
        item for item in committed["rows"]
        if item.get("provenance_kind") == "clean_control"
    )
    alias = {**row, "provenance_artifact": "demo/live/clean-control/./summary.json"}
    (tmp_path / "demo" / "results.json").write_text(json.dumps({
        "schema_version": "epr.results.v1",
        "rows": [row, alias],
    }))

    with pytest.raises(BuildError, match="duplicates a provenance receipt"):
        build(manifest)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("kind", "live_run"),
        ("kind", "live-run"),
        ("section", "Live runs"),
        ("section", " Live runs "),
    ],
)
def test_manifest_cannot_label_unbound_packet_live(tmp_path, field, value):
    manifest, _ = write_demo(tmp_path)
    raw = json.loads(manifest.read_text())
    raw["cases"][0][field] = value
    manifest.write_text(json.dumps(raw))

    with pytest.raises(BuildError, match="cannot label an unbound packet live"):
        build(manifest)


# --- the judge report, parsed at build time ------------------------------------

parse_report = BUILDER["_parse_report_markdown"]
inline_spans = BUILDER["_inline_spans"]
REPO_BLOB = BUILDER["REPO_BLOB"]


def test_report_markdown_parses_the_restricted_subset():
    routes = set()
    title, blocks = parse_report(
        "# The title\n"
        "\n"
        "A paragraph with **strong**, *em*, `code`, and\n"
        "a wrapped continuation line.\n"
        "\n"
        "> A pull quote.\n"
        "\n"
        "## A heading\n"
        "\n"
        "- first item\n"
        "- second item\n"
        "\n"
        "1. ordered one\n"
        "\n"
        "| Axis | Knob |\n"
        "|---|---|\n"
        "| Roles | `--roles` |\n"
        "\n"
        "```bash\n"
        "make demo\n"
        "```\n"
        "\n"
        "---\n",
        routes,
    )

    assert title == "The title"
    kinds = [block["kind"] for block in blocks]
    assert kinds == [
        "paragraph", "quote", "heading", "list", "list", "table", "code", "rule",
    ]
    paragraph = blocks[0]["spans"]
    assert {"kind": "strong", "text": "strong"} in paragraph
    assert {"kind": "em", "text": "em"} in paragraph
    assert {"kind": "code", "text": "code"} in paragraph
    # A wrapped source line is one paragraph, not two.
    assert "".join(
        span["text"] for span in paragraph
    ).endswith("a wrapped continuation line.")
    assert blocks[3]["ordered"] is False
    assert len(blocks[3]["items"]) == 2
    assert blocks[4]["ordered"] is True
    assert blocks[5]["head"][0][0]["text"] == "Axis"
    assert blocks[5]["rows"][0][1][0] == {"kind": "code", "text": "--roles"}
    assert blocks[6]["text"] == "make demo"


def test_report_links_are_typed_by_target():
    routes = set()
    spans = inline_spans(
        "[a case](#/case/x) [the web](https://example.com/p) [a file](../demo/x.json)",
        routes,
    )

    assert {"kind": "link", "text": "a case", "route": "#/case/x"} in spans
    assert {"kind": "link", "text": "the web", "href": "https://example.com/p"} in spans
    assert routes == {"#/case/x"}
    # A repo-relative path cannot resolve inside one baked file, but it does
    # resolve on the public repository, so it becomes a link there. Targets are
    # written relative to the report, which lives in docs/.
    assert {
        "kind": "link", "text": "a file", "code": False,
        "href": f"{REPO_BLOB}demo/x.json",
    } in spans
    # A path label keeps its monospace once it becomes clickable.
    only_label = inline_spans("[`docs/kb_contract.md`](kb_contract.md)", set())
    assert only_label == [{
        "kind": "link", "text": "docs/kb_contract.md", "code": True,
        "href": f"{REPO_BLOB}docs/kb_contract.md",
    }]
    # The raw, unresolved target never survives into a span.
    assert not any(
        span.get("route") == "../demo/x.json" or span.get("href") == "../demo/x.json"
        for span in spans
    )


def test_committed_report_is_reachable_and_links_into_the_artifact(
    committed_viewer_data,
):
    report = committed_viewer_data["report"]
    assert report["path"] == "docs/judge_report.md"
    assert report["title"] and report["summary"]
    assert len(report["blocks"]) > 40

    case_ids = {case["id"] for case in committed_viewer_data["cases"]}
    kb_ids = {kb["id"] for kb in committed_viewer_data["kbs"]}
    routes = set()

    def walk(spans):
        for span in spans or []:
            if isinstance(span, dict) and span.get("route"):
                routes.add(span["route"])

    for block in report["blocks"]:
        walk(block.get("spans"))
        for item in block.get("items") or []:
            walk(item)
        for cell in block.get("head") or []:
            walk(cell)
        for row in block.get("rows") or []:
            for cell in row:
                walk(cell)

    assert routes
    for route in routes:
        parts = route.split("/")
        if parts[1] == "case":
            assert parts[2] in case_ids
        elif parts[1] == "kb":
            assert parts[2] in kb_ids
        else:
            assert route == "#/"


def test_report_route_to_a_missing_case_fails_the_build(tmp_path):
    manifest, _ = write_demo(tmp_path)
    report = tmp_path / "docs" / "judge_report.md"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text("# R\n\nSee [the ghost](#/case/no-such-case).\n")
    raw = json.loads(manifest.read_text())
    raw["report"] = {"path": "docs/judge_report.md"}
    manifest.write_text(json.dumps(raw))

    with pytest.raises(BuildError, match="unknown viewer routes"):
        build(manifest)


def test_report_deep_link_to_a_missing_claim_fails_the_build(tmp_path):
    """A renamed claim must break the build, not ship a dead button."""
    manifest, _ = write_demo(tmp_path)
    report = tmp_path / "docs" / "judge_report.md"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text("# R\n\nSee [it](#/kb/test-wiki/claims/no-such-claim).\n")
    raw = json.loads(manifest.read_text())
    raw["report"] = {"path": "docs/judge_report.md"}
    raw["kbs"] = [{
        "id": "test-wiki", "path": "fixtures/test-wiki", "title": "Test wiki",
    }]
    manifest.write_text(json.dumps(raw))

    with pytest.raises(BuildError, match="unknown viewer routes"):
        build(manifest)

    # The same link to a claim that does exist builds cleanly.
    report.write_text("# R\n\nSee [it](#/kb/test-wiki/claims/old).\n")
    assert build(manifest).is_file()
