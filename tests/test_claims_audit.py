"""Structural smoke tests for the manually curated prose–artifact receipt."""

import json
import re
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT / "docs" / "claims_audit.md"
BROWSER_BLOCK = ROOT / "docs" / "verification" / "w1-browser-blocked.json"
BROWSER_BLOCK_RETRY = (
    ROOT / "docs" / "verification" / "w1-browser-blocked-20260718-02.json"
)
BROWSER_BLOCK_LIVE_RETRY = (
    ROOT / "docs" / "verification" / "w1-browser-blocked-20260718-03.json"
)
BROWSER_BLOCK_FINAL_RETRY = (
    ROOT / "docs" / "verification" / "w1-browser-blocked-20260718-04.json"
)
LIVE_APPEND_ONLY = ROOT / "docs" / "verification" / "live-append-only.json"
RECOVERY_USAGE_BLOCK = (
    ROOT / "docs" / "verification" /
    "recovery-usage-limit-blocked-20260718.json"
)
W4_LINE_BUDGET = ROOT / "docs" / "verification" / "w4-line-budget.json"


def test_claims_audit_has_required_sections_and_no_missing_links():
    text = AUDIT.read_text()

    assert "## README.md" in text
    assert "## SPEC.md" in text
    assert "no empirical outcome statement" in text
    assert len(re.findall(r"^\| R\d+ \|", text, flags=re.MULTILINE)) >= 19
    assert len(re.findall(r"^\| S\d+ \|", text, flags=re.MULTILINE)) >= 21

    targets = re.findall(r"\[[^]]+\]\(([^)]+)\)", text)
    assert targets
    missing = []
    for target in targets:
        if "://" in target or target.startswith("#"):
            continue
        resolved = (AUDIT.parent / target.split("#", 1)[0]).resolve()
        if not resolved.exists():
            missing.append(target)
    assert not missing


def test_browser_block_receipt_cannot_masquerade_as_viewport_acceptance():
    receipt = json.loads(BROWSER_BLOCK.read_text())

    assert receipt["schema_version"] == "epr.viewer-browser-check.v1"
    assert receipt["status"] == "blocked-before-load"
    assert receipt["requested_viewport"] == {"height": 844, "width": 390}
    assert receipt["navigation_succeeded"] is False
    assert receipt["page_loaded"] is False
    assert receipt["console_inspected"] is False
    assert receipt["visual_inspected"] is False
    assert receipt["timed_reader_study_performed"] is False


def test_browser_retry_receipt_preserves_the_second_blocked_attempt():
    receipt = json.loads(BROWSER_BLOCK_RETRY.read_text())

    assert receipt["schema_version"] == "epr.viewer-browser-check.v2"
    assert receipt["attempt_number"] == 2
    assert receipt["checked_commit"] == "760d054b44bc61bf43bacbbcc89b3d1310164bc3"
    assert receipt["status"] == "blocked-before-load"
    assert receipt["navigation_attempted"] is True
    assert receipt["navigation_succeeded"] is False
    assert receipt["page_loaded"] is False
    assert receipt["console_inspected"] is False
    assert receipt["visual_inspected"] is False
    assert receipt["timed_reader_study_performed"] is False
    assert receipt["workarounds_attempted"] == []


def test_browser_live_retry_preserves_the_third_blocked_attempt():
    receipt = json.loads(BROWSER_BLOCK_LIVE_RETRY.read_text())

    assert receipt["schema_version"] == "epr.viewer-browser-check.v2"
    assert receipt["attempt_number"] == 3
    assert receipt["checked_commit"] == (
        "e4ae96b2e82809a0b06ced91415b78c16682b1a8"
    )
    assert receipt["status"] == "blocked-before-load"
    assert receipt["navigation_attempted"] is True
    assert receipt["navigation_succeeded"] is False
    assert receipt["page_loaded"] is False
    assert receipt["console_inspected"] is False
    assert receipt["visual_inspected"] is False
    assert receipt["timed_reader_study_performed"] is False
    assert receipt["workarounds_attempted"] == []


def test_browser_final_retry_preserves_the_fourth_blocked_attempt():
    receipt = json.loads(BROWSER_BLOCK_FINAL_RETRY.read_text())

    assert receipt["schema_version"] == "epr.viewer-browser-check.v2"
    assert receipt["attempt_number"] == 4
    assert receipt["checked_commit"] == (
        "08bc6c5a55234eda2bec263d875eab6bc0f0a2db"
    )
    assert receipt["status"] == "blocked-before-load"
    assert receipt["navigation_attempted"] is True
    assert receipt["navigation_succeeded"] is False
    assert receipt["page_loaded"] is False
    assert receipt["console_inspected"] is False
    assert receipt["visual_inspected"] is False
    assert receipt["timed_reader_study_performed"] is False
    assert receipt["workarounds_attempted"] == []


def test_live_append_only_receipt_matches_git_name_status():
    receipt = json.loads(LIVE_APPEND_ONLY.read_text())
    completed = subprocess.run(
        [
            "git", "diff", "--name-status",
            f"{receipt['base_commit']}..{receipt['checked_head']}",
            "--", receipt["path"],
        ],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    rows = [line for line in completed.stdout.splitlines() if line]

    assert receipt["schema_version"] == "epr.live-append-only-check.v1"
    assert receipt["status"] == "pass"
    assert receipt["base_commit"] == (
        "c5bfe6ae7415f36e5d368a78701c361a3111f16a"
    )
    assert receipt["path"] == "demo/live"
    assert rows
    assert len(rows) == receipt["added_paths"]
    assert all(line.startswith("A\t") for line in rows)
    assert receipt["modified_paths"] == 0
    assert receipt["renamed_paths"] == 0
    assert receipt["deleted_paths"] == 0

    # The receipt is the current live-evidence boundary, not a historical
    # prefix that later live changes can silently outrun.
    for revision_range in (
        f"{receipt['checked_head']}..HEAD",
        receipt["checked_head"],
    ):
        current = subprocess.run(
            ["git", "diff", "--quiet", revision_range, "--", receipt["path"]],
            cwd=ROOT,
            check=False,
        )
        assert current.returncode == 0

    working = subprocess.run(
        [
            "git", "status", "--porcelain=v1", "--untracked-files=all",
            "--", receipt["path"],
        ],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    assert working.stdout == ""


def test_recovery_usage_limit_receipt_preserves_the_fail_closed_boundary():
    receipt = json.loads(RECOVERY_USAGE_BLOCK.read_text())

    assert receipt["schema_version"] == "epr.recovery-execution-block.v1"
    assert receipt["checked_commit"] == (
        "495f94a1c21f983d494fcd721654d74a30505747"
    )
    assert receipt["status"] == "blocked-before-replacement-execution"
    assert receipt["required_precondition"] == (
        "Commit the tested hash-bound publication quarantine before running "
        "any replacement arm."
    )
    assert receipt["replacement_model_calls_attempted"] is False
    assert receipt["replacement_attempt_directories_created"] is False
    assert receipt["workarounds_attempted"] == []
    assert receipt["reported_retry_after"] == "2026-07-24T23:26:00-04:00"


def test_w4_line_budget_receipt_recomputes_and_records_the_miss():
    receipt = json.loads(W4_LINE_BUDGET.read_text())
    completed = subprocess.run(
        [
            "git", "diff", "--numstat",
            f"{receipt['base_commit']}..{receipt['checked_commit']}",
            "--", receipt["path"],
        ],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    rows = [line.split("\t") for line in completed.stdout.splitlines() if line]
    additions = sum(int(row[0]) for row in rows)
    deletions = sum(int(row[1]) for row in rows)

    assert receipt["schema_version"] == "epr.source-line-budget-check.v1"
    assert additions == receipt["additions"] == 933
    assert deletions == receipt["deletions"] == 186
    assert additions - deletions == receipt["net_lines"] == 747
    assert receipt["budget_net_lines"] == 200
    assert receipt["within_budget"] is False
    assert receipt["status"] == "miss"
