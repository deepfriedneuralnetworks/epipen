"""Structural smoke tests for the manually curated prose–artifact receipt."""

import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT / "docs" / "claims_audit.md"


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
