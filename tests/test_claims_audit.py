"""Structural smoke tests for the manually curated prose–artifact receipt."""

import json
import re
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT / "docs" / "claims_audit.md"
BROWSER_BLOCK = ROOT / "docs" / "verification" / "w1-browser-blocked.json"
BROWSER_ACCEPTANCE = (
    ROOT / "docs" / "verification" / "browser-acceptance-20260719.json"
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


def test_blocked_browser_history_is_preserved_and_cannot_claim_acceptance():
    """Four blocked round-2 attempts, consolidated but never softened."""
    receipt = json.loads(BROWSER_BLOCK.read_text())

    assert receipt["schema_version"] == "epr.viewer-browser-check.v1"
    assert receipt["status"] == "blocked-before-load"
    assert receipt["requested_viewport"] == {"height": 844, "width": 390}
    assert receipt["navigation_succeeded"] is False
    assert receipt["page_loaded"] is False
    assert receipt["console_inspected"] is False
    assert receipt["visual_inspected"] is False
    assert receipt["timed_reader_study_performed"] is False

    # The three retries were folded in here rather than deleted; each still
    # records a failure to load.
    retries = receipt["consolidated_retries"]
    assert len(retries) == 3
    assert {row["status"] for row in retries} == {"blocked-before-load"}
    assert all(row["checked_commit"] for row in retries)
    assert receipt["superseded_by"]["receipt"] == (
        "docs/verification/browser-acceptance-20260719.json"
    )


def test_browser_acceptance_receipt_records_real_booleans():
    """The passing receipt must assert what was actually done, not intent."""
    receipt = json.loads(BROWSER_ACCEPTANCE.read_text())

    assert receipt["schema_version"] == "epr.viewer-browser-check.v2"
    assert receipt["status"] == "passed"
    assert receipt["navigation_succeeded"] is True
    assert receipt["page_loaded"] is True
    assert receipt["console_inspected"] is True
    assert receipt["console_errors"] == 0
    assert receipt["visual_inspected"] is True
    assert len(receipt["routes_checked"]) == 4
    assert receipt["viewports"]["phone"] == {"width": 390, "height": 844}
    # A structural check is not a timed human study, and must not claim to be.
    assert receipt["timed_reader_study_performed"] is False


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
