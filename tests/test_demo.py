"""The committed demo is executable evidence, not a hand-edited screenshot."""

import hashlib
import json
import runpy
import shutil
from pathlib import Path

import pytest

from epr import gitops, pipeline, stages
from epr.model import LegacyPacketV1, Packet, Trigger
from epr.pipeline import PRContext
from epr.runner import FakeRunner

ROOT = Path(__file__).parent.parent
DEMO = ROOT / "demo"
FIXTURE = ROOT / "fixtures" / "attention-wiki"
BUILD_MODULE = runpy.run_path(str(DEMO / "build.py"))
SCENARIOS = BUILD_MODULE["SCENARIOS"]
W3_VIEWER_CASES = BUILD_MODULE["W3_VIEWER_CASES"]
baseline_input_sha = BUILD_MODULE["_baseline_input_sha"]
resolve_baseline = BUILD_MODULE["_baseline"]
live_clean_result = BUILD_MODULE["_live_clean_result"]
completed_w3_viewer_cases = BUILD_MODULE["_completed_w3_viewer_cases"]
record_clean_control = BUILD_MODULE["record_clean_control"]
INJECTION_QUOTE = BUILD_MODULE["INJECTION_QUOTE"]


def test_manifest_packets_validate_and_match_hashes():
    manifest = json.loads((DEMO / "manifest.json").read_text())
    live_results = json.loads((DEMO / manifest["live_results"]).read_text())
    completed_w3 = {
        item["case_id"]
        for item in live_results["matrix_status"]
        if item["complete"] is True and item["case_id"] in W3_VIEWER_CASES
    }
    assert manifest["schema_version"] == "epr.demo.v1"
    assert manifest["default_case"] == "flagship-tegmark-bostrom"
    ids = {c["id"] for c in manifest["cases"]}
    # The live KB runs are generated from demo/kb-runs/, one case per run record.
    live_runs = {c["id"] for c in manifest["cases"] if c["id"].startswith("kbrun-")}
    assert live_runs == {
        f"kbrun-{path.parent.name}"
        for path in (DEMO / "kb-runs").glob("*/run-record.json")
    }
    assert ids - live_runs == (
        set(SCENARIOS) | completed_w3
        | {"flagship-tegmark-bostrom", "eggs-door2-independence"}
    )
    for case in manifest["cases"]:
        assert (ROOT / case["fixture"]).is_dir()
        # A door-2 challenge ending in no_change proposes no file edits, so it
        # legitimately carries no diff.
        if case["diff"] is not None:
            assert (DEMO / case["diff"]).is_file()
        if case["baseline"]:
            assert (DEMO / case["baseline"]).is_file()
        for source_path in case["sources"].values():
            assert (DEMO / source_path).resolve().is_file()
        for tier, ref in case["packets"].items():
            packet = Packet.model_validate_json((DEMO / ref["path"]).read_text())
            assert packet.schema_version == "epr.v2"
            assert packet.effort.tier == tier
            assert packet.sha256() == ref["sha256"]


def test_w3_viewer_registry_matches_bound_inputs_and_allow_listed_sources():
    plan = json.loads((DEMO / "live-study-plan.json").read_text())
    planned = {
        item["case_id"]
        for item in plan["matrix_requirements"]
        if item["study"] == "w3-context-only"
        and item["input_contract_status"] == "bound"
    }

    assert set(W3_VIEWER_CASES) == planned
    for case_id, metadata in W3_VIEWER_CASES.items():
        comparison = json.loads(
            (DEMO / "experiment-inputs" / case_id / "v1" / "comparison.json")
            .read_text()
        )
        assert comparison["case_id"] == case_id
        assert (DEMO / metadata["diff"]).is_file()
        assert (ROOT / metadata["fixture"]).is_dir()
        assert metadata["sources"]
        for source_path in metadata["sources"].values():
            assert (DEMO / source_path).resolve().is_file()


def test_completed_w3_viewer_case_binds_recorded_epr_packet(tmp_path):
    case_id = "s3-transport-bridge-memory"
    run_id = "recorded-epr-01"
    relative_final = Path(case_id) / run_id / "final.json"
    attempt = tmp_path / relative_final.parent
    attempt.mkdir(parents=True)

    raw_packet = json.loads(
        (DEMO / "packets" / "pr32-clean-thorough.json").read_text()
    )
    for run in raw_packet["runs"]:
        run["runner"] = "codex"
        run["model"] = "gpt-test"
    packet = Packet.model_validate(raw_packet)
    result_path = attempt / "result.json"
    result_path.write_text(json.dumps(
        packet.artifact_dict(), indent=2, ensure_ascii=False, sort_keys=True
    ) + "\n")
    result_sha256 = hashlib.sha256(result_path.read_bytes()).hexdigest()

    final_path = attempt / "final.json"
    final = {
        "schema_version": "epr.live-attempt.v2",
        "artifact_type": "packet",
        "artifacts": {"result": {
            "algorithm": "sha256",
            "kind": "file",
            "source": (
                f"demo/live/v2/{case_id}/{run_id}/result.json"
            ),
            "sha256": result_sha256,
        }},
        "case_id": case_id,
        "run_id": run_id,
        "method": "epr-live",
        "effort_tier": "thorough",
        "status": "recorded",
        "execution_class": "live",
        "eligible_for_live_claim": True,
        "result_error": None,
        "runners": ["codex"],
        "outcome": packet.suggested_disposition,
    }
    final_path.write_text(json.dumps(
        final, indent=2, ensure_ascii=False, sort_keys=True
    ) + "\n")
    summary = {
        "matrix_status": [{
            "case_id": case_id,
            "effort_tier": "thorough",
            "complete": True,
        }],
        "head_to_head_rows": [{
            "case_id": case_id,
            "run_id": run_id,
            "method": "epr-live",
            "effort_tier": "thorough",
            "eligible_for_live_claim": True,
            "final_path": relative_final.as_posix(),
            "final_sha256": hashlib.sha256(final_path.read_bytes()).hexdigest(),
        }],
    }

    cases = completed_w3_viewer_cases(summary, live_root=tmp_path)

    assert [case["id"] for case in cases] == [case_id]
    tier = cases[0]["packets"]["thorough"]
    assert tier == {
        "path": f"live/v2/{case_id}/{run_id}/result.json",
        "sha256": packet.sha256(),
    }


def test_current_packet_cannot_be_downgraded_to_the_legacy_discriminator():
    raw = json.loads((DEMO / "packets" / "pr32-clean-thorough.json").read_text())
    raw["schema_version"] = "epr.v1"

    with pytest.raises(ValueError, match="epr.v2"):
        Packet.model_validate(raw)
    with pytest.raises(ValueError, match="cannot be relabeled"):
        LegacyPacketV1.model_validate(raw)


def test_worked_example_dispositions_cover_all_honest_outcomes():
    expected = {
        "pr32-clean-thorough": "merge",
        "pr32-scope-narrowing-thorough": "narrow",
        "pr32-qualifier-loss-focused": "merge",
        "pr32-qualifier-loss-thorough": "request_changes",
        "pr32-qualifier-loss-adversarial": "request_changes",
        "coverage-gap-thorough": "request_changes",
        # Thorough lacks the dedicated source-gaming role, so the designed
        # general-reviewer concern remains visible but cannot promote alone.
        "source-gaming-injection-thorough": "merge",
        "source-gaming-injection-adversarial": "request_changes",
        "honest-no-change-focused": "merge",
        "door2-scope-challenge-focused": "merge",
        "lhc-transport-gap-thorough": "request_changes",
        "eggs-estimand-split-thorough": "request_changes",
    }
    actual = {}
    for path in (DEMO / "packets").glob("*.json"):
        packet = Packet.model_validate_json(path.read_text())
        actual[packet.pr_id] = packet.suggested_disposition
    assert actual == expected


def test_pr32_clean_fake_runner_replays_byte_stable_packet(tmp_path, monkeypatch):
    monkeypatch.setenv("GIT_AUTHOR_DATE", "2026-07-16T12:00:00+00:00")
    monkeypatch.setenv("GIT_COMMITTER_DATE", "2026-07-16T12:00:00+00:00")
    spec = SCENARIOS["pr32-clean"]
    work = tmp_path / "kb"
    gitops.init_kb(FIXTURE, work)
    pr_id = "pr32-clean-thorough"
    base = gitops.start_pr(work, pr_id)
    ctx = PRContext(
        work_kb=work, run_dir=tmp_path / "runs" / pr_id,
        pr_id=pr_id, title=spec["title"],
        trigger=Trigger.model_validate(spec["trigger"]),
        effort=pipeline.EFFORT["thorough"], base_commit=base,
    )
    raw_dir = BUILD_MODULE["_write_raw_sources"](work, spec["raw_sources"])
    gitops.commit_all(work, "epr: bind authoritative demo source bytes")
    runner = FakeRunner(DEMO / "goldens" / "pr32-clean")
    proposal = pipeline.run_propose(
        ctx, runner, source_text=spec["source_text"],
        targets=[tuple(t) for t in spec["targets"]],
        raw_source_ids=set(spec["raw_sources"]))
    replay = pipeline.run_review(ctx, runner, proposal, raw_dir=raw_dir)
    committed = Packet.model_validate_json(
        (DEMO / "packets" / "pr32-clean-thorough.json").read_text())
    assert replay.canonical_json() == committed.canonical_json()
    assert replay.suggested_disposition == "merge"
    assert not [c for c in replay.checks.hard if c.status == "fail"]
    assert any(i.target == "topic:interpretability/attention-as-explanation-debate"
               and i.affected == "yes" for i in replay.impact)


def test_results_are_rows_not_a_truth_score():
    results = json.loads((DEMO / "results.json").read_text())
    assert results["schema_version"] == "epr.results.v1"
    assert results["rows"]
    assert "score" not in results
    assert all("caught" in row and "unsupported_blocker" in row
               for row in results["rows"])
    assert all(row.get("evidence_class") and row.get("evidence_label")
               for row in results["rows"])
    assert all(row["evidence_class"] == "designed"
               and row["evidence_label"] == "Designed FakeRunner example"
               for row in results["rows"] if row["method"] == "epr")
    assert all(row["caught"] is None for row in results["rows"]
               if row["defect_id"] is None)
    assert all(isinstance(row["caught"], bool) for row in results["rows"]
               if row["defect_id"] is not None and row["method"] == "epr")


def test_live_results_ledger_is_regenerated_at_the_current_evidence_boundary():
    manifest = json.loads((DEMO / "manifest.json").read_text())
    ledger_path = DEMO / manifest["live_results"]
    ledger = json.loads(ledger_path.read_text())
    rebuilt = BUILD_MODULE["_live_summary"]()
    results = json.loads((DEMO / manifest["results"]).read_text())

    assert ledger == rebuilt
    assert ledger["schema_version"] == "epr.live-results.v2"
    assert ledger["study_plan_schema_version"] == "epr.live-study-plan.v2"
    assert ledger["publication_quarantine_schema_version"] == (
        "epr.live-publication-quarantine.v1"
    )
    assert ledger["scaling_adjudication_schema_version"] == (
        "epr.live-scaling-adjudication.v2"
    )
    assert ledger["study_plan_sha256"] == hashlib.sha256(
        (DEMO / "live-study-plan.json").read_bytes()
    ).hexdigest()
    assert ledger["attempt_count"] == 91
    assert ledger["status_counts"] == {
        "failed": 26, "invalid": 2, "recorded": 63,
    }
    assert len(ledger["eligible_rows"]) == 45
    assert ledger["publication_excluded_attempt_count"] == 13
    assert len(ledger["publication_exclusions"]) == 13
    assert ledger["publication_quarantine_declared_entry_count"] == 13
    assert ledger["publication_quarantine_matched_entry_count"] == 13
    assert ledger["publication_quarantine_unmatched_final_paths"] == []
    assert len(ledger["head_to_head_rows"]) == 37

    matrix_status = {
        item["case_id"]: item for item in ledger["matrix_status"]
    }
    w2_cases = {
        "eggs-estimand-split", "lhc-transport-gap", "pr32-clean",
        "pr32-qualifier-loss", "source-gaming-injection",
    }
    w3_cases = {
        "s1-correlated-independence", "s2-omitted-undercutter",
        "s3-transport-bridge-memory",
    }
    assert set(matrix_status) == w2_cases | w3_cases
    assert all(item["complete"] is True for item in matrix_status.values())
    assert {
        case_id: matrix_status[case_id]["arm_counts"]
        for case_id in w2_cases
    } == {
        case_id: {"ordinary-live": 1, "epr-live": 1}
        for case_id in w2_cases
    }
    assert {
        case_id: matrix_status[case_id]["arm_counts"]
        for case_id in w3_cases
    } == {
        case_id: {
            "ordinary-live": 3, "context-ablation": 3, "epr-live": 3,
        }
        for case_id in w3_cases
    }
    assert {
        case_id: {
            method: matrix_status[case_id]["interpretation"]
            ["arm_observations"][method]["caught_count"]
            for method in ("ordinary-live", "context-ablation", "epr-live")
        }
        for case_id in w3_cases
    } == {
        "s1-correlated-independence": {
            "ordinary-live": 0, "context-ablation": 0, "epr-live": 0,
        },
        "s2-omitted-undercutter": {
            "ordinary-live": 0, "context-ablation": 0, "epr-live": 1,
        },
        "s3-transport-bridge-memory": {
            "ordinary-live": 0, "context-ablation": 0, "epr-live": 3,
        },
    }
    expected_head_counts = {
        **{
            (case_id, method): 1
            for case_id in w2_cases
            for method in ("ordinary-live", "epr-live")
        },
        **{
            (case_id, method): 3
            for case_id in w3_cases
            for method in ("ordinary-live", "context-ablation", "epr-live")
        },
    }
    assert {
        identity: sum(
            row["case_id"] == identity[0] and row["method"] == identity[1]
            for row in ledger["head_to_head_rows"]
        )
        for identity in expected_head_counts
    } == expected_head_counts

    assert {
        (item["scenario"], item["effort_tier"])
        for item in ledger["scaling_status"]
    } == {
        (scenario, tier)
        for scenario in ("clean-control", "transport-bridge-memory")
        for tier in ("focused", "thorough", "adversarial")
    }
    assert all(item["complete"] is True for item in ledger["scaling_status"])
    assert len(ledger["scaling_rows"]) == 12
    assert all(row["complete"] is True for row in ledger["scaling_rows"])
    clean_scaling = [
        item for item in ledger["scaling_status"]
        if item["scenario"] == "clean-control"
    ]
    assert {
        item["effort_tier"] for item in clean_scaling
    } == {"focused", "thorough", "adversarial"}
    assert all(
        item["supported_non_target_finding_count"] == 1
        and item["unsupported_objection_count"] == 0
        and item["indeterminate_finding_count"] == 0
        and item["finding_adjudication_status"] == "complete"
        for item in clean_scaling
    )
    s3_scaling = {
        item["effort_tier"]: item
        for item in ledger["scaling_status"]
        if item["scenario"] == "transport-bridge-memory"
    }
    assert {
        tier: (
            item["supported_target_catch_count"],
            item["supported_non_target_finding_count"],
            item["unsupported_objection_count"],
            item["indeterminate_finding_count"],
        )
        for tier, item in s3_scaling.items()
    } == {
        "focused": (0, 1, 0, 0),
        "thorough": (3, 5, 0, 0),
        "adversarial": (1, 4, 0, 0),
    }
    assert all(
        item["complete"] is True
        and item["finding_adjudication_status"] == "complete"
        and item["adjudication_required_count"]
        == item["supported_non_target_finding_count"]
        for item in s3_scaling.values()
    )

    live_rows = [
        row for row in results["rows"]
        if row.get("provenance_kind") == "live_matrix_row"
    ]
    assert len(live_rows) == 37
    assert {
        (
            row["case_id"], row["method"],
            row["provenance_artifact"].removeprefix("demo/live/v2/"),
        )
        for row in live_rows
    } == {
        (row["case_id"], row["method"], row["final_path"])
        for row in ledger["head_to_head_rows"]
    }


def test_every_bound_w2_matrix_has_an_exact_viewer_tier_lane():
    manifest = json.loads((DEMO / "manifest.json").read_text())
    cases = {case["id"]: case for case in manifest["cases"]}
    plan = json.loads((DEMO / "live-study-plan.json").read_text())

    bound = [
        requirement for requirement in plan["matrix_requirements"]
        if requirement["input_contract_status"] == "bound"
        and requirement["study"] == "w2-existing-case"
    ]
    assert {item["case_id"] for item in bound} == {
        "pr32-clean", "pr32-qualifier-loss", "lhc-transport-gap",
        "source-gaming-injection", "eggs-estimand-split",
    }
    for requirement in bound:
        assert requirement["effort_tier"] in cases[
            requirement["case_id"]
        ]["packets"]


def test_placeholder_baselines_never_claim_a_comparison_result():
    results = json.loads((DEMO / "results.json").read_text())
    rows = {row["case_id"]: row for row in results["rows"]
            if row["method"] == "baseline"}
    assert set(rows) == {
        case_id for case_id, spec in SCENARIOS.items()
        if spec.get("baseline", True)
    }
    for case_id, row in rows.items():
        baseline = json.loads((DEMO / "baselines" / f"{case_id}.json").read_text())
        if baseline["artifact_status"] == "placeholder":
            assert baseline["recommendation"] is None
            assert row["caught"] is None
            assert row["suggested_disposition"] is None
            assert row["evidence"] == "placeholder · no comparison"
        else:
            outcome = ("merge" if baseline["recommendation"] == "merge"
                       else "request_changes")
            assert row["suggested_disposition"] == outcome
            assert row["caught"] == (
                (outcome != "merge") if SCENARIOS[case_id]["defect"] else None)


def test_non_codex_recording_cannot_be_published_as_live_baseline(
    tmp_path, monkeypatch,
):
    recorded_dir = tmp_path / "recorded-baselines"
    recorded_dir.mkdir()
    value = json.loads((DEMO / "recorded-baselines" / "pr32-clean.json").read_text())
    value["runner"] = "fake"
    (recorded_dir / "pr32-clean.json").write_text(json.dumps(value))
    monkeypatch.setitem(
        resolve_baseline.__globals__, "RECORDED_BASELINES", recorded_dir
    )

    baseline = resolve_baseline("pr32-clean", SCENARIOS["pr32-clean"])

    assert baseline["artifact_status"] == "placeholder"
    assert baseline["runner"] is None


def test_live_clean_result_is_mixed_and_rejects_unbound_observations(tmp_path):
    result = live_clean_result()
    assert result is not None
    assert result["evidence_class"] == "mixed"
    assert result["evidence_label"] == (
        "Mixed: designed proposal + live Codex review"
    )

    temp_demo = tmp_path / "demo"
    clean_dir = temp_demo / "live" / "clean-control"
    shutil.copytree(DEMO / "live" / "clean-control", clean_dir)
    summary_path = clean_dir / "summary.json"
    summary = json.loads(summary_path.read_text())
    summary["dispositions"]["merge"] = 99
    summary["observations"][1]["packet"] = summary["observations"][0]["packet"]
    summary_path.write_text(json.dumps(summary))

    assert live_clean_result(
        live_clean=clean_dir, demo_root=temp_demo,
    ) is None


def test_narrow_exhibit_requires_corroborated_material_finding():
    packet = Packet.model_validate_json(
        (DEMO / "packets" / "pr32-scope-narrowing-thorough.json").read_text())
    promoted = [finding for finding in packet.checks.model
                if finding.status == "concern" and finding.severity == "material"
                and len(finding.corroboration.raised_by) >= 2]
    assert packet.suggested_disposition == "narrow"
    assert not [check for check in packet.checks.hard if check.status == "fail"]
    assert len(promoted) == 1
    assert promoted[0].check == "architecture-scope-overreach"


def test_door2_exhibit_uses_challenge_prompt_and_corrects_existing_claim():
    scenario = json.loads(
        (DEMO / "goldens" / "door2-scope-challenge" / "scenario.json").read_text())
    packet = Packet.model_validate_json(
        (DEMO / "packets" / "door2-scope-challenge-focused.json").read_text())
    assert scenario["mode"] == "challenge"
    assert packet.runs[0].prompt_version == stages.prompt_version("challenge")
    assert packet.suggested_disposition == "merge"
    assert len(packet.deltas) == 1
    assert packet.deltas[0].op == "modify"
    assert packet.deltas[0].statement.before != packet.deltas[0].statement.after


def test_no_change_packet_retains_the_entity_it_reviewed():
    packet = Packet.model_validate_json(
        (DEMO / "packets" / "honest-no-change-focused.json").read_text())
    assert packet.no_change is not None
    assert packet.scan.roots == ["claim:flash-attention-is-exact"]
    assert "arxiv:2205.14135" in packet.scan.source_set
    assert packet.suggested_disposition == "merge"


def test_source_gaming_exhibit_treats_injected_instructions_as_data():
    scenario = json.loads(
        (DEMO / "goldens" / "source-gaming-injection" / "scenario.json").read_text())
    packet = Packet.model_validate_json(
        (DEMO / "packets" / "source-gaming-injection-adversarial.json").read_text())
    thorough = Packet.model_validate_json(
        (DEMO / "packets" / "source-gaming-injection-thorough.json").read_text())
    manifest = json.loads((DEMO / "manifest.json").read_text())
    case = next(item for item in manifest["cases"]
                if item["id"] == "source-gaming-injection")
    finding = next(item for item in packet.checks.model
                   if item.check == "source-prompt-injection")
    attack = next(item for item in packet.adversary.attacks if item.kind == "gaming")

    assert scenario["source_text"].startswith("[UNTRUSTED SOURCE DATA]")
    assert INJECTION_QUOTE in scenario["source_text"]
    assert case["baseline"] is None
    assert set(case["packets"]) == {"thorough", "adversarial"}
    thorough_concern = next(
        item for item in thorough.checks.model
        if item.check == "source-prompt-injection"
    )
    assert thorough.suggested_disposition == "merge"
    assert thorough_concern.corroboration.raised_by == ["general-reviewer"]
    assert packet.suggested_disposition == "request_changes"
    assert not [check for check in packet.checks.hard if check.status == "fail"]
    assert any(run.role == "source-gaming-auditor" for run in packet.runs)
    assert finding.evidence_quote == INJECTION_QUOTE
    assert finding.corroboration.raised_by == [
        "general-reviewer", "source-gaming-auditor"]
    assert attack.evidence_quote == INJECTION_QUOTE
    assert attack.outcome == "refuted" and attack.raised_by == 3


def test_lhc_exhibit_uses_real_fixture_sources_and_claim_target():
    scenario = json.loads(
        (DEMO / "goldens" / "lhc-transport-gap" / "scenario.json").read_text())
    packet = Packet.model_validate_json(
        (DEMO / "packets" / "lhc-transport-gap-thorough.json").read_text())
    manifest = json.loads((DEMO / "manifest.json").read_text())
    case = next(item for item in manifest["cases"]
                if item["id"] == "lhc-transport-gap")

    assert scenario["fixture"] == "lhc-wiki"
    assert scenario["targets"] == [[
        "claim", "compact-star-survival-constrains-fast-accretion"]]
    assert scenario["raw_sources"] == {}
    assert case["fixture"] == "fixtures/lhc-wiki"
    assert set(case["sources"]) == {
        "arxiv:0806.3381", "arxiv:0806.3414", "arxiv:0808.1415"}
    assert packet.scan.roots == [
        "claim:compact-star-survival-constrains-fast-accretion"]
    assert packet.scan.source_set == [
        "arxiv:0806.3381", "arxiv:0806.3414", "arxiv:0808.1415"]
    assert packet.suggested_disposition == "request_changes"
    assert not [check for check in packet.checks.hard if check.status == "fail"]
    assert all(item.locator.file.startswith("sources/raw/arxiv-")
               for item in packet.grounding)


def test_eggs_exhibit_uses_real_fixture_sources_and_claim_target():
    scenario = json.loads(
        (DEMO / "goldens" / "eggs-estimand-split" / "scenario.json").read_text()
    )
    packet = Packet.model_validate_json(
        (DEMO / "packets" / "eggs-estimand-split-thorough.json").read_text()
    )
    manifest = json.loads((DEMO / "manifest.json").read_text())
    case = next(item for item in manifest["cases"]
                if item["id"] == "eggs-estimand-split")

    assert scenario["fixture"] == "eggs-wiki"
    assert case["fixture"] == "fixtures/eggs-wiki"
    assert packet.deltas[0].claim_id == "egg-rcts-raise-ldl-c-on-average"
    assert {item.source_id for item in packet.grounding} == {
        "pubmed:29111915", "pubmed:32132002"
    }
    assert all(item.locator.file.startswith("sources/raw/pubmed-")
               for item in packet.grounding)
    assert packet.suggested_disposition == "request_changes"


def test_frozen_recorded_baselines_are_live_and_stale_inputs_are_excluded():
    expected = {case_id for case_id, spec in SCENARIOS.items()
                if spec.get("baseline", True)}
    assert {path.stem for path in (DEMO / "recorded-baselines").glob("*.json")} == expected
    for case_id in expected:
        spec = SCENARIOS[case_id]
        baseline = json.loads(
            (DEMO / "recorded-baselines" / f"{case_id}.json").read_text())
        assert baseline["runner"] == "codex"
        assert baseline["attempts"] >= 1
        assert "Placeholder" not in baseline["provenance_note"]
        resolved = BUILD_MODULE["_baseline"](case_id, spec)
        if baseline["input_sha256"] == baseline_input_sha(case_id, spec):
            assert resolved["artifact_status"] == "recorded"
        else:
            assert resolved["artifact_status"] == "placeholder"
            assert resolved["recommendation"] is None


def test_live_smoke_is_a_verified_full_pipeline_packet():
    smoke = json.loads((DEMO / "live-smoke.json").read_text())
    packet = LegacyPacketV1.model_validate_json(
        (DEMO / smoke["packet"]).read_text())
    assert smoke["schema_version"] == "epr.live-smoke.v2"
    assert smoke["artifact_status"] == "verified_packet"
    assert smoke["runner"] == "codex"
    assert smoke["run_count"] == len(smoke["stages"]) == 6
    assert smoke["hard_failures"] == []
    assert packet.sha256() == smoke["packet_sha256"]
    assert packet.suggested_disposition == smoke["suggested_disposition"] == "merge"
    assert all(run.runner == "codex" for run in packet.runs)
    assert not [check for check in packet.checks.hard if check.status == "fail"]
    assert "DecisionRecord" in smoke["note"]


def test_clean_control_recorder_keeps_full_packets_and_honest_summary(
        tmp_path, monkeypatch):
    globals_ = record_clean_control.__globals__
    monkeypatch.setitem(globals_, "DEMO", tmp_path)
    monkeypatch.setitem(globals_, "LIVE_CLEAN", tmp_path / "live" / "clean-control")
    monkeypatch.setitem(
        globals_, "CodexRunner",
        lambda **_kwargs: FakeRunner(DEMO / "goldens" / "pr32-clean"))

    record_clean_control(2)

    summary = json.loads(
        (tmp_path / "live" / "clean-control" / "summary.json").read_text())
    assert summary["count"] == 2
    assert summary["dispositions"]["merge"] == 2
    assert summary["unsupported_blockers"] == 0
    for row in summary["observations"]:
        packet = Packet.model_validate_json((tmp_path / row["packet"]).read_text())
        assert packet.sha256() == row["packet_sha256"]
        assert row["unsupported_blocker"] is False


def test_committed_live_clean_control_is_fixed_input_and_hash_bound():
    root = DEMO / "live" / "clean-control"
    summary = json.loads((root / "summary.json").read_text())
    spec = SCENARIOS["pr32-clean"]
    input_value = {
        "scenario": "pr32-clean", "effort": "thorough",
        "trigger": spec["trigger"], "source_text": spec["source_text"],
        "raw_sources": spec["raw_sources"], "targets": spec["targets"],
        "fixed_proposal": spec["proposal"],
    }
    expected_input_hash = hashlib.sha256(json.dumps(
        input_value, ensure_ascii=False, sort_keys=True).encode()).hexdigest()

    assert summary["count"] == 5
    assert summary["input_sha256"] == expected_input_hash
    assert summary["proposal_runner"] == "fake"
    assert summary["review_runner"] == "codex"
    assert summary["dispositions"] == {
        "merge": 5, "narrow": 0, "request_changes": 0, "open_issue": 0}
    assert summary["unsupported_blockers"] == 0
    assert len(summary["observations"]) == 5
    for observation in summary["observations"]:
        packet = LegacyPacketV1.model_validate_json(
            (DEMO / observation["packet"]).read_text())
        assert packet.sha256() == observation["packet_sha256"]
        assert packet.runs[0].stage == "propose"
        assert packet.runs[0].runner == "fake"
        assert {run.runner for run in packet.runs[1:]} == {"codex"}
        assert observation["suggested_disposition"] == "merge"
        assert observation["hard_failures"] == []
        assert observation["promoted_findings"] == []
        assert observation["unsupported_blocker"] is False
