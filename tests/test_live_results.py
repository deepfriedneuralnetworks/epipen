from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
_SPEC = importlib.util.spec_from_file_location(
    "epr_demo_summarize_live", ROOT / "demo" / "summarize_live.py"
)
assert _SPEC and _SPEC.loader
summarize_live = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(summarize_live)


def _write_final(
    live_root: Path,
    path_case_id: str,
    path_run_id: str,
    *,
    status: str,
    eligible: bool = False,
    method: str = "epr-live",
    comparisons: list[dict] | None = None,
    **overrides,
) -> tuple[Path, dict]:
    value = {
        "schema_version": "epr.live-attempt.v2",
        "case_id": path_case_id,
        "run_id": path_run_id,
        "method": method,
        "effort_tier": "thorough",
        "status": status,
        "phase": "complete",
        "eligible_for_live_claim": eligible,
        "execution_class": "live" if eligible else "unknown",
        "execution_origin": "command",
        "artifact_type": (
            "ordinary-review" if method == "ordinary-live" else "packet"
        ),
        "outcome": "merge",
        "exit_code": 0,
        "launch_error": None,
        "result_error": None,
        "comparisons": comparisons or [],
    }
    value.update(overrides)
    path = live_root / path_case_id / path_run_id / "final.json"
    path.parent.mkdir(parents=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    )
    return path, value


def _comparison(
    defect_id: str, *, caught: bool, caught_via: str | None
) -> dict:
    return {
        "defect_id": defect_id,
        "caught": caught,
        "caught_via": caught_via,
        "matched_finding_keys": ["family|claim:target"] if caught else [],
        "matched_grounding": (
            [{"channel": "neighborhood", "ref": "claim:neighbor"}]
            if caught else []
        ),
        "reason": (
            "matched precommitted key and grounding signature"
            if caught else "no precommitted key+grounding signature matched"
        ),
    }


def test_retains_failed_and_invalid_but_rows_use_only_eligible_recorded(tmp_path):
    live_root = tmp_path / "v2"
    _write_final(
        live_root,
        "case-b",
        "failed-01",
        status="failed",
        result_error="runner exited 17",
        exit_code=17,
    )
    _write_final(
        live_root,
        "case-a",
        "invalid-01",
        status="invalid",
        result_error="trace contract failed",
        comparisons=[_comparison("invalid-defect", caught=False, caught_via=None)],
    )
    _write_final(
        live_root,
        "case-a",
        "epr-01",
        status="recorded",
        eligible=True,
        comparisons=[_comparison(
            "kb-memory-defect", caught=True, caught_via="full_context"
        )],
        outcome="request_changes",
    )
    _write_final(
        live_root,
        "case-a",
        "ordinary-01",
        status="recorded",
        eligible=False,
        method="ordinary-live",
        result_error="not eligible",
    )

    result = summarize_live.summarize_live(live_root)

    assert result["attempt_count"] == 4
    assert result["status_counts"] == {
        "failed": 1,
        "invalid": 1,
        "recorded": 2,
    }
    assert [item["final_path"] for item in result["attempts"]] == [
        "case-a/epr-01/final.json",
        "case-a/invalid-01/final.json",
        "case-a/ordinary-01/final.json",
        "case-b/failed-01/final.json",
    ]
    assert {item["status"] for item in result["attempts"]} == {
        "recorded", "invalid", "failed",
    }
    assert result["attempts"][1]["result_error"] == "trace contract failed"
    assert result["attempts"][3]["exit_code"] == 17

    assert len(result["head_to_head_rows"]) == 1
    row = result["head_to_head_rows"][0]
    assert row["run_id"] == "epr-01"
    assert row["defect_id"] == "kb-memory-defect"
    assert row["caught"] is True
    assert row["caught_via"] == "full_context"


def test_comparison_values_come_from_final_not_catches_or_case_lookups(tmp_path):
    live_root = tmp_path / "v2"
    observation = _comparison(
        "unfamiliar-runtime-defect", caught=False, caught_via=None
    )
    _write_final(
        live_root,
        "unknown-case",
        "ordinary-77",
        status="recorded",
        eligible=True,
        method="ordinary-live",
        comparisons=[observation],
        catches=[{
            "key": "a-contradictory-catch-that-must-not-be-reclassified",
            "caught_via": "full_context",
            "promoted": True,
        }],
    )

    result = summarize_live.summarize_live(live_root)
    row = result["head_to_head_rows"][0]

    assert row["defect_id"] == observation["defect_id"]
    assert row["caught"] is observation["caught"]
    assert row["caught_via"] is None
    assert row["comparison"] == observation
    assert result["attempts"][0]["comparisons"] == [observation]


def test_multiple_comparisons_become_separate_lossless_rows(tmp_path):
    live_root = tmp_path / "v2"
    observations = [
        _comparison("defect-b", caught=False, caught_via=None),
        _comparison("defect-a", caught=True, caught_via="diff_or_cited"),
    ]
    _write_final(
        live_root,
        "case-a",
        "epr-01",
        status="recorded",
        eligible=True,
        comparisons=observations,
    )

    rows = summarize_live.summarize_live(live_root)["head_to_head_rows"]

    assert [row["comparison_index"] for row in rows] == [0, 1]
    assert [row["defect_id"] for row in rows] == ["defect-b", "defect-a"]
    assert [row["comparison"] for row in rows] == observations


def test_clean_control_gets_one_null_comparison_row(tmp_path):
    live_root = tmp_path / "v2"
    _write_final(
        live_root,
        "pr32-clean",
        "epr-01",
        status="recorded",
        eligible=True,
        comparisons=[],
    )

    rows = summarize_live.summarize_live(live_root)["head_to_head_rows"]

    assert rows == [{
        "case_id": "pr32-clean",
        "run_id": "epr-01",
        "method": "epr-live",
        "effort_tier": "thorough",
        "outcome": "merge",
        "artifact_type": "packet",
        "execution_class": "live",
        "eligible_for_live_claim": True,
        "defect_id": None,
        "caught": None,
        "caught_via": None,
        "comparison_index": None,
        "comparison": None,
        "final_path": "pr32-clean/epr-01/final.json",
        "final_sha256": rows[0]["final_sha256"],
    }]


def test_summary_is_byte_deterministic_and_cli_writes_only_stdout(
    tmp_path, capsys,
):
    live_root = tmp_path / "v2"
    path, _ = _write_final(
        live_root,
        "case-z",
        "ordinary-02",
        status="recorded",
        eligible=True,
        method="ordinary-live",
        comparisons=[_comparison("z-defect", caught=True, caught_via="diff_or_cited")],
    )
    before = {
        item.relative_to(live_root).as_posix(): item.read_bytes()
        for item in live_root.rglob("*") if item.is_file()
    }

    first = summarize_live.render_summary(summarize_live.summarize_live(live_root))
    second = summarize_live.render_summary(summarize_live.summarize_live(live_root))
    assert first == second
    assert json.loads(first)["attempts"][0]["final_sha256"] == hashlib.sha256(
        path.read_bytes()
    ).hexdigest()

    assert summarize_live.main(["--live-root", str(live_root)]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert captured.out == first
    after = {
        item.relative_to(live_root).as_posix(): item.read_bytes()
        for item in live_root.rglob("*") if item.is_file()
    }
    assert after == before


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("case_id", "another-case", "case_id does not match"),
        ("run_id", "another-run", "run_id does not match"),
        ("schema_version", "epr.live-attempt.v1", "schema_version"),
    ],
)
def test_refuses_misfiled_or_non_v2_finals(tmp_path, field, value, message):
    live_root = tmp_path / "v2"
    _write_final(
        live_root,
        "case-a",
        "epr-01",
        status="recorded",
        eligible=True,
        **{field: value},
    )

    with pytest.raises(summarize_live.LiveResultsError, match=message):
        summarize_live.summarize_live(live_root)


def test_empty_or_missing_live_root_is_an_empty_deterministic_summary(tmp_path):
    result = summarize_live.summarize_live(tmp_path / "missing-v2")

    assert result == {
        "schema_version": "epr.live-results.v2",
        "source_glob": "*/*/final.json",
        "attempt_count": 0,
        "status_counts": {},
        "attempts": [],
        "head_to_head_rows": [],
    }


def test_committed_launch_block_is_not_counted_as_a_model_attempt():
    live_root = ROOT / "demo" / "live" / "v2"
    blocked_path = (
        live_root / "pr32-clean" / "20260718-epr-thorough-02.blocked.json"
    )
    blocked = json.loads(blocked_path.read_text())

    assert blocked["schema_version"] == "epr.live-launch-block.v1"
    assert blocked["attempt_created"] is False
    assert blocked["process_launched"] is False
    assert blocked["model_response_received"] is False
    assert not (
        live_root / "pr32-clean" / "20260718-epr-thorough-02"
    ).exists()

    summary = summarize_live.summarize_live(live_root)
    assert summary["attempt_count"] == 1
    assert summary["status_counts"] == {"failed": 1}
    assert summary["head_to_head_rows"] == []
