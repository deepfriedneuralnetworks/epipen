from __future__ import annotations

import hashlib
import importlib.util
import json
import shutil
from pathlib import Path

import pytest

from epr import gitops, kb
from epr.model import BeforeAfter, ClaimDelta, NoChange, Packet, RunAttempt, RunRecord
from epr.runner import RunnerResult, build_prompt
from epr.stages import (
    AdversaryOutput,
    BaselineReview,
    CheckPassOutput,
    FAMILIES,
    FindingOut,
    ImpactOutput,
    ProposeOutput,
)


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures" / "attention-wiki"

_ARM_SPEC = importlib.util.spec_from_file_location(
    "epr_demo_live_arm", ROOT / "demo" / "run_live_arm.py"
)
assert _ARM_SPEC and _ARM_SPEC.loader
arm = importlib.util.module_from_spec(_ARM_SPEC)
_ARM_SPEC.loader.exec_module(arm)


def _json_hash(value: object) -> str:
    return hashlib.sha256(json.dumps(
        value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"),
    ).encode()).hexdigest()


def _install_mock_codex(monkeypatch, *, proposal_override=None):
    class MockCodexRunner:
        kind = "codex"
        instances = []

        def __init__(self, model=None, reasoning_effort=None):
            self.model = model
            self.reasoning_effort = reasoning_effort
            self.calls = []
            self.__class__.instances.append(self)

        def run(self, stage, role, prompt, payload, schema, *, pass_index=0):
            self.calls.append({
                "stage": stage,
                "role": role,
                "prompt": prompt,
                "payload": payload,
                "schema": schema,
                "pass_index": pass_index,
            })
            if schema is BaselineReview:
                output = BaselineReview(
                    review_markdown="No supported concern found.",
                    recommendation="merge",
                    findings=[],
                )
            elif stage == "propose":
                output = (
                    proposal_override
                    if proposal_override is not None
                    else ProposeOutput.model_validate(payload["candidate"])
                )
            elif stage == "impact":
                output = ImpactOutput()
            elif stage == "check":
                output = CheckPassOutput(findings=[
                    FindingOut(
                        check=f"{family}-pass",
                        family=family,
                        target="packet",
                        status="pass",
                    )
                    for family in FAMILIES
                ])
            elif stage == "adversary":
                output = AdversaryOutput()
            else:  # pragma: no cover - makes unexpected stage growth explicit
                raise AssertionError(f"unexpected mocked stage: {stage}")

            normalized = schema.model_validate(output).model_dump(mode="json")
            assembled = build_prompt(prompt, payload, schema)
            raw = json.dumps(normalized, ensure_ascii=False, sort_keys=True)
            trace = RunAttempt(
                assembled_input=assembled,
                assembled_input_sha256=hashlib.sha256(assembled.encode()).hexdigest(),
                raw_output=raw,
                raw_output_sha256=hashlib.sha256(raw.encode()).hexdigest(),
                normalized_output_sha256=_json_hash(normalized),
            )
            return RunnerResult(
                output=normalized,
                model="mock-live",
                usage=None,
                attempts=1,
                attempt_traces=(trace,),
            )

    monkeypatch.setattr(arm, "CodexRunner", MockCodexRunner)
    return MockCodexRunner


def _ordinary_environment(tmp_path: Path) -> tuple[dict[str, str], Path]:
    attempt = tmp_path / "attempt"
    diff = attempt / "inputs" / "diff" / "candidate.diff"
    cited = attempt / "inputs" / "cited"
    diff.parent.mkdir(parents=True)
    cited.mkdir(parents=True)
    diff.write_text("diff --git a/claims/x.md b/claims/x.md\n+bounded statement\n")
    raw = cited / "sources" / "raw" / "source-a.txt"
    raw.parent.mkdir(parents=True)
    raw.write_text("A pinned cited source.\n")
    metadata = cited / "sources" / "source-a.md"
    metadata.write_text("lineage: hidden-kb-memory\n")
    (cited / "index.json").write_text(json.dumps({
        "source:a": [
            "sources/source-a.md", "sources/raw/source-a.txt",
        ],
    }))
    result = attempt / "command-result.json"
    return {
        "EPR_CODEX_MODEL": "gpt-test",
        "EPR_LIVE_ATTEMPT_DIR": str(attempt),
        "EPR_LIVE_METHOD": "ordinary-live",
        "EPR_LIVE_REVIEW_CONTEXT": "diff-cited",
        "EPR_LIVE_EFFORT": "thorough",
        "EPR_LIVE_RESULT": str(result),
        "EPR_LIVE_DIFF": str(diff),
        "EPR_LIVE_CITED": str(cited),
        # A hidden contract may exist in the parent environment.  The harness
        # must neither resolve nor open it.
        "EPR_LIVE_COMPARISON": str(tmp_path / "must-not-be-read.json"),
    }, result


def _copy_projection(source: Path, destination: Path) -> None:
    shutil.copytree(
        source,
        destination,
        ignore=shutil.ignore_patterns(".git", ".epistemic", "__pycache__"),
    )


def _epistemic_environment(
    tmp_path: Path, method: str,
) -> tuple[dict[str, str], Path, ProposeOutput]:
    attempt = tmp_path / "attempt"
    inputs = attempt / "inputs"
    fixture = inputs / "fixture"
    candidate_path = inputs / "candidate" / "candidate.json"
    diff_path = inputs / "diff" / "candidate.diff"
    cited = inputs / "cited"
    full_context = inputs / "full_context"
    shutil.copytree(FIXTURE, fixture)
    candidate_path.parent.mkdir(parents=True)
    diff_path.parent.mkdir(parents=True)

    candidate = ProposeOutput(deltas=[ClaimDelta(
        op="modify",
        claim_id="flash-attention-is-exact",
        statement=BeforeAfter(
            after="FlashAttention computes exact attention within its stated scope."
        ),
        rationale="Apply the supplied fixed candidate.",
    )])
    candidate_path.write_text(candidate.model_dump_json(indent=2))

    expected_work = tmp_path / "expected-kb"
    gitops.init_kb(fixture, expected_work)
    base = gitops.start_pr(expected_work, "input")
    base_state = kb.load(expected_work)
    changed_claim = base_state.get("claim", "flash-attention-is-exact")
    assert changed_claim is not None
    cited_ids = sorted({
        edge["source"] for edge in changed_claim.front.get("evidence", [])
    })
    raw_root = expected_work / "sources" / "raw"
    raw_root.mkdir(parents=True)
    cited_index = {}
    for source_id in cited_ids:
        source = base_state.get("source", source_id)
        stem = kb.sanitize_source_id(source_id)
        if source is None:
            relative = Path("sources") / "raw" / f"{stem}.txt"
            raw_path = expected_work / relative
            raw_path.parent.mkdir(parents=True, exist_ok=True)
            raw_path.write_text("")
            cited_path = cited / relative
            cited_path.parent.mkdir(parents=True, exist_ok=True)
            cited_path.write_text("")
            cited_index[source_id] = [relative.as_posix()]
            continue
        relative = Path("sources") / "raw" / f"{stem}.txt"
        raw_path = expected_work / relative
        raw_path.write_text(source.body)
        cited_path = cited / relative
        cited_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(raw_path, cited_path)
        cited_index[source_id] = [relative.as_posix()]
    (cited / "index.json").write_text(json.dumps(
        cited_index, ensure_ascii=False, indent=2, sort_keys=True
    ))
    hydrated = candidate.model_copy(update={
        "deltas": kb.hydrate_claim_befores(
            kb.load(expected_work), candidate.deltas
        ),
    })
    kb.apply(expected_work, hydrated.deltas, hydrated.source_deltas)
    gitops.commit_all(expected_work, "expected candidate")
    diff_path.write_text(gitops.unified_diff(expected_work, base))
    _copy_projection(expected_work, full_context)

    result = attempt / "command-result.json"
    review_context = "full-kb" if method == "epr-live" else "diff-cited"
    return {
        "EPR_CODEX_MODEL": "gpt-test",
        "EPR_LIVE_ATTEMPT_DIR": str(attempt),
        "EPR_LIVE_METHOD": method,
        "EPR_LIVE_REVIEW_CONTEXT": review_context,
        "EPR_LIVE_EFFORT": "thorough",
        "EPR_LIVE_RESULT": str(result),
        "EPR_LIVE_FIXTURE": str(fixture),
        "EPR_LIVE_CANDIDATE": str(candidate_path),
        "EPR_LIVE_DIFF": str(diff_path),
        "EPR_LIVE_CITED": str(cited),
        "EPR_LIVE_FULL_CONTEXT": str(full_context),
        "EPR_LIVE_COMPARISON": str(tmp_path / "must-not-be-read.json"),
    }, result, candidate


def test_ordinary_arm_reconstructs_only_the_archived_diff_cited_payload(
    tmp_path, monkeypatch,
):
    environment, result_path = _ordinary_environment(tmp_path)
    runner_type = _install_mock_codex(monkeypatch)
    real_payload = arm.record_live.ordinary_payload
    calls = []

    def observed_payload(*args, **kwargs):
        calls.append((args, kwargs))
        return real_payload(*args, **kwargs)

    monkeypatch.setattr(arm.record_live, "ordinary_payload", observed_payload)
    assert arm.run_from_environment(environment) == result_path

    assert len(calls) == 1
    runner = runner_type.instances[0]
    assert runner.model == "gpt-test"
    assert runner.reasoning_effort == "high"
    assert len(runner.calls) == 1
    call = runner.calls[0]
    assert call["stage"] == "baseline"
    assert call["role"] == "ordinary-reviewer"
    assert call["payload"] == {
        "diff": "diff --git a/claims/x.md b/claims/x.md\n+bounded statement\n",
        "cited_source_texts": {"source:a": "A pinned cited source.\n"},
    }
    assert "hidden-kb-memory" not in json.dumps(call["payload"])

    artifact = json.loads(result_path.read_text())
    assert set(artifact) == {"schema_version", "review_context", "run", "review"}
    assert artifact["schema_version"] == "epr.ordinary-review.v2"
    assert artifact["review_context"] == "diff-cited"
    run = RunRecord.model_validate(artifact["run"])
    assert run.payload == call["payload"]
    assert run.runner == "codex"
    assert run.attempt_trace_status == "complete"
    assert run.normalized_output == artifact["review"]
    attempt = Path(environment["EPR_LIVE_ATTEMPT_DIR"])
    assessment = arm.record_live.assess_current_result(
        artifact,
        "ordinary-live",
        attempt,
        arm._ordinary_payload_bindings(
            attempt,
            Path(environment["EPR_LIVE_DIFF"]),
            Path(environment["EPR_LIVE_CITED"]),
        ),
        "thorough",
    )
    assert assessment["artifact_type"] == "ordinary-review"
    assert assessment["eligible_for_live_claim"] is True


@pytest.mark.parametrize("model_identity", [None, "", "   "])
def test_live_arm_requires_an_explicit_model_identity(
    tmp_path, monkeypatch, model_identity,
):
    environment, _, _ = _epistemic_environment(tmp_path, "epr-live")
    if model_identity is None:
        environment.pop("EPR_CODEX_MODEL")
    else:
        environment["EPR_CODEX_MODEL"] = model_identity
    runner_type = _install_mock_codex(monkeypatch)

    with pytest.raises(arm.LiveArmError, match="EPR_CODEX_MODEL"):
        arm.run_from_environment(environment)
    assert runner_type.instances == []


def test_arm_refuses_a_preexisting_result_before_starting_model_work(
    tmp_path, monkeypatch,
):
    environment, result_path = _ordinary_environment(tmp_path)
    result_path.write_text("preserve me")
    runner_type = _install_mock_codex(monkeypatch)

    with pytest.raises(arm.LiveArmError, match="already exists"):
        arm.run_from_environment(environment)
    assert result_path.read_text() == "preserve me"
    assert runner_type.instances == []


@pytest.mark.parametrize(
    ("method", "expected_context"),
    [("epr-live", "full-kb"), ("context-ablation", "diff-cited")],
)
def test_epistemic_arms_live_project_exact_candidate_and_emit_current_packet(
    tmp_path, monkeypatch, method, expected_context,
):
    environment, result_path, candidate = _epistemic_environment(tmp_path, method)
    runner_type = _install_mock_codex(monkeypatch)

    arm.run_from_environment(environment)

    runner = runner_type.instances[0]
    assert runner.model == "gpt-test"
    assert runner.reasoning_effort == "high"
    proposal_call = runner.calls[0]
    assert proposal_call["stage"] == "propose"
    assert proposal_call["role"] == "proposer"
    assert proposal_call["payload"] == {
        "candidate": candidate.model_dump(mode="json")
    }
    packet = Packet.model_validate_json(result_path.read_text())
    assert packet.schema_version == "epr.v2"
    assert packet.review_context == expected_context
    assert packet.effort.tier == "thorough"
    assert packet.runs[0].payload == proposal_call["payload"]
    assert all(run.runner == "codex" for run in packet.runs)
    assert all(run.attempt_trace_status == "complete" for run in packet.runs)
    attempt = Path(environment["EPR_LIVE_ATTEMPT_DIR"])
    bindings = {
        label: {
            "archive": Path(environment[variable]).relative_to(attempt).as_posix()
        }
        for label, variable in {
            "fixture": "EPR_LIVE_FIXTURE",
            "candidate": "EPR_LIVE_CANDIDATE",
            "diff": "EPR_LIVE_DIFF",
            "cited": "EPR_LIVE_CITED",
            "full_context": "EPR_LIVE_FULL_CONTEXT",
        }.items()
    }
    assessment = arm.record_live.assess_current_result(
        packet.artifact_dict(), method, attempt, bindings, "thorough"
    )
    assert assessment["artifact_type"] == "packet"
    assert assessment["eligible_for_live_claim"] is True
    check_payloads = [
        call["payload"] for call in runner.calls if call["stage"] == "check"
    ]
    assert check_payloads
    assert all(payload["review_context"] == expected_context
               for payload in check_payloads)
    if method == "epr-live":
        assert any(payload["context_entities"] for payload in check_payloads)
        assert all(payload["corpus_manifest"] for payload in check_payloads)
    else:
        assert all(payload["context_entities"] == [] for payload in check_payloads)
        assert all(payload["corpus_manifest"] == [] for payload in check_payloads)


def test_epistemic_arm_hard_checks_the_archived_pinned_raw_bytes(
    tmp_path, monkeypatch,
):
    attempt = tmp_path / "attempt"
    inputs = attempt / "inputs"
    scenario = (
        ROOT / "demo" / "experiment-inputs" /
        "s3-transport-bridge-memory" / "v1"
    )
    fixture = inputs / "fixture"
    candidate = inputs / "candidate" / "candidate.json"
    diff = inputs / "diff" / "candidate.diff"
    cited = inputs / "cited"
    full_context = inputs / "full_context"
    shutil.copytree(ROOT / "fixtures" / "w3-transport-memory-wiki", fixture)
    candidate.parent.mkdir(parents=True)
    diff.parent.mkdir(parents=True)
    shutil.copyfile(scenario / "candidate.json", candidate)
    shutil.copyfile(scenario / "candidate.diff", diff)
    shutil.copytree(scenario / "cited", cited)
    shutil.copytree(scenario / "full-context", full_context)
    result = attempt / "command-result.json"
    environment = {
        "EPR_CODEX_MODEL": "gpt-test",
        "EPR_LIVE_ATTEMPT_DIR": str(attempt),
        "EPR_LIVE_METHOD": "epr-live",
        "EPR_LIVE_REVIEW_CONTEXT": "full-kb",
        "EPR_LIVE_EFFORT": "thorough",
        "EPR_LIVE_RESULT": str(result),
        "EPR_LIVE_FIXTURE": str(fixture),
        "EPR_LIVE_CANDIDATE": str(candidate),
        "EPR_LIVE_DIFF": str(diff),
        "EPR_LIVE_CITED": str(cited),
        "EPR_LIVE_FULL_CONTEXT": str(full_context),
    }
    _install_mock_codex(monkeypatch)

    arm.run_from_environment(environment)

    packet = Packet.model_validate_json(result.read_text())
    quote_check = next(
        check for check in packet.checks.hard
        if check.check == "quote-verbatim"
    )
    assert quote_check.status == "pass"
    assert "2 evidence/grounding quote(s) verified" in quote_check.detail
    assert packet.suggested_disposition == "open_issue"


@pytest.mark.parametrize("mismatch", ["diff", "projection"])
def test_epistemic_arm_refuses_archived_diff_or_projection_mismatch(
    tmp_path, monkeypatch, mismatch,
):
    environment, result_path, _ = _epistemic_environment(tmp_path, "epr-live")
    if mismatch == "diff":
        Path(environment["EPR_LIVE_DIFF"]).write_bytes(b"not the projected diff")
        message = "diff does not byte-match"
    else:
        context = Path(environment["EPR_LIVE_FULL_CONTEXT"])
        (context / "README.md").write_text("not the projected KB")
        message = "KB does not byte-match"
    runner_type = _install_mock_codex(monkeypatch)

    with pytest.raises(arm.LiveArmError, match=message):
        arm.run_from_environment(environment)
    assert not result_path.exists()
    assert [call["stage"] for call in runner_type.instances[0].calls] == ["propose"]


def test_epistemic_arm_refuses_a_model_projection_that_edits_candidate(
    tmp_path, monkeypatch,
):
    environment, result_path, _ = _epistemic_environment(
        tmp_path, "context-ablation"
    )
    _install_mock_codex(
        monkeypatch,
        proposal_override=ProposeOutput(
            no_change=NoChange(reason="The model changed the fixed candidate.")
        ),
    )

    with pytest.raises(ValueError, match="exactly match fixed candidate"):
        arm.run_from_environment(environment)
    assert not result_path.exists()
