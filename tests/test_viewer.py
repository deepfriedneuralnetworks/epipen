"""The baked viewer is deterministic, offline, and safe around source text."""

import hashlib
import json
import re
import runpy
import shutil
from pathlib import Path

import pytest

from epr import pipeline, stages
from epr.model import (
    Checks, CorpusSource, ImpactItem, Packet, RunAttempt, RunRecord,
)
from epr.runner import build_prompt


ROOT = Path(__file__).parent.parent
BUILDER = runpy.run_path(str(ROOT / "viewer" / "build.py"))
BuildError = BUILDER["BuildError"]
build = BUILDER["build"]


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


def packet_for(tier="thorough", pr_id="viewer-fixture", *,
               finding_status="concern", hard_failure=False) -> Packet:
    effort = pipeline.EFFORT[tier]
    trigger = {
        "kind": "correction", "ref": "claim:old", "note": "Check the scope.",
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
        "status": "pass", "detail": "1 quote verified", "locations": [],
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
    (fixture / "topics" / "foundations" / "test.md").write_text(
        "---\ntitle: Test foundations\n---\n\nThe bounded topic body.\n"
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
    assert data["schema_version"] == "epr.viewer.v1"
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
        "case-rail", "effort-switch", "Epistemic diff", "File diff",
        "Start here", "What changed", "Evidence", "Concerns", "Details",
        "Request changes", "Download request changes decision record",
        "Read full bundled source", "found no concerns.",
    ):
        assert label in html
    assert "if (tiers.length > 1)" in html
    assert "Provenance matters" not in html
    assert "Bounded locality" not in html
    data = viewer_data(html)
    assert MALICIOUS in data["cases"][0]["sources"]["source:a"]["text"]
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


def test_header_uses_trigger_note_and_rail_uses_narrative_purpose(tmp_path):
    manifest, _ = write_demo(tmp_path)
    html = build(manifest).read_text()
    header_source = html.split("function renderHeader", 1)[1].split(
        "function sectionHeading", 1
    )[0]
    rail_source = html.split("function casePurpose", 1)[1].split(
        "function renderLanding", 1
    )[0]
    assert 'text: packet.trigger.note || demoCase.summary ||' in header_source
    assert 'text: demoCase.summary || packet.trigger.note ||' not in header_source
    assert "Check the scope." in html
    assert "Clean control — the protocol must not block good changes." in rail_source
    assert "const purpose = casePurpose(item);" in rail_source
    assert 'className: "case-why", text: purpose' in rail_source
    assert "white-space: nowrap" in html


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
    data = viewer_data(build(manifest).read_text())
    assert "DO NOT BAKE THIS SECRET" not in data["cases"][0]["sources"]["source:a"]["text"]


def test_source_symlink_cannot_escape_allowlisted_root(tmp_path):
    manifest, packet_path = write_demo(tmp_path)
    secret = tmp_path / "secret.txt"
    secret.write_text("DO NOT FOLLOW THIS LINK")
    link = tmp_path / "demo" / "sources" / "escape.md"
    link.symlink_to(secret)
    set_untrusted_packet_locator(manifest, packet_path, "sources/escape.md")
    data = viewer_data(build(manifest).read_text())
    assert "DO NOT FOLLOW THIS LINK" not in data["cases"][0]["sources"]["source:a"]["text"]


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
    assert "Every packet is labeled by provenance" in html
    assert "row.evidence_label || row.evidence" in html
    assert "evidence-label evidence-" in html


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
