"""The baked viewer is deterministic, offline, and safe around source text."""

import json
import re
import runpy
from pathlib import Path

import pytest

from epr.model import Packet


ROOT = Path(__file__).parent.parent
BUILDER = runpy.run_path(str(ROOT / "viewer" / "build.py"))
BuildError = BUILDER["BuildError"]
build = BUILDER["build"]


MALICIOUS = "Evidence stays text. </script><img src=x onerror=alert(1)>"


def packet_for(tier="thorough", pr_id="viewer-fixture") -> Packet:
    effort = {
        "focused": {"check_passes": 1, "adversary_passes": 0,
                    "hop_limit": 1, "candidate_limit": 8},
        "thorough": {"check_passes": 3, "adversary_passes": 1,
                     "hop_limit": 1, "candidate_limit": 16},
        "adversarial": {"check_passes": 5, "adversary_passes": 3,
                        "hop_limit": 2, "candidate_limit": 32},
    }[tier]
    return Packet.model_validate({
        "schema_version": "epr.v1",
        "pr_id": pr_id,
        "title": "A bounded claim update",
        "trigger": {"kind": "correction", "ref": "claim:old", "note": "Check the scope."},
        "repo": {"base_commit": "abc123", "branch": f"epr/{pr_id}"},
        "effort": {"tier": tier, **effort},
        "runs": [{
            "stage": "check", "role": "general-reviewer", "runner": "fake",
            "model": "fixture", "prompt_version": "deadbeef", "usage": None,
        }],
        "scan": {
            "roots": ["claim:old"], "source_set": ["source:a"],
            "hop_limit": effort["hop_limit"], "candidate_limit": effort["candidate_limit"],
            "network": "off", "exclusions": ["beyond declared scope"], "parse_failures": [],
        },
        "deltas": [{
            "op": "modify", "claim_id": "old",
            "statement": {"before": "All systems work.", "after": "Some systems work."},
            "status": {"before": "established", "after": "contested"},
            "topic": "foundations/test",
            "evidence": [{
                "op": "add", "source": "source:a", "stance": "qualifies",
                "quote": "Some systems work.", "note": "Narrows the population.",
            }],
            "qualifiers_changed": ["added:some"],
            "rationale": "The source supports a narrower population.",
        }],
        "source_deltas": [],
        "no_change": None,
        "grounding": [{
            "source_id": "source:a", "reliability": "peer-reviewed",
            "quote": "Some systems work.",
            "locator": {"file": "sources/source-a.md", "heading": "Result"},
            "why_relevant": "This is the load-bearing scope statement.",
        }],
        "impact": [{
            "target": "topic:foundations/test", "tier": "explicit", "affected": "yes",
            "relationship": "cited-by", "rationale": "The synthesis repeats the old scope.",
            "confidence": "high", "corroboration": {"raised_by": [], "dissent": []},
        }],
        "checks": {
            "hard": [{
                "check": "quote-verbatim", "family": "evidence_fidelity", "status": "pass",
                "detail": "1 quote verified", "locations": [],
            }],
            "model": [{
                "check": "scope-narrowing", "family": "scope_preservation", "target": "claim:old",
                "status": "concern", "severity": "material",
                "allegation": "The old universal scope is unsupported.",
                "evidence_quote": "Some systems work.", "smallest_fix": "Keep the qualifier.",
                "corroboration": {"raised_by": ["general-reviewer"], "dissent": []},
            }],
        },
        "adversary": {
            "passes": effort["adversary_passes"],
            "attacks": [{
                "target_delta": "old", "kind": "refute", "argument": "Could be too narrow.",
                "evidence_quote": "Some systems work.", "outcome": "survived", "raised_by": 1,
            }] if effort["adversary_passes"] else [],
            "strongest_alternative": "Retain the old claim until the population is measured."
            if effort["adversary_passes"] else "",
        },
        "open_questions": [{
            "question": "Which systems were sampled?", "would_resolve": "A population table."
        }],
        "suggested_disposition": "narrow",
    })


def write_demo(tmp_path: Path, packet: Packet | None = None) -> tuple[Path, Path]:
    packet = packet or packet_for()
    demo = tmp_path / "demo"
    for directory in ("packets", "baselines", "diffs", "sources"):
        (demo / directory).mkdir(parents=True, exist_ok=True)
    packet_path = demo / "packets" / f"{packet.pr_id}.json"
    packet_path.write_text(packet.model_dump_json(indent=2))
    (demo / "baselines" / "case.json").write_text(json.dumps({
        "schema_version": "epr.baseline.v1",
        "review_markdown": "Ordinary review text.", "recommendation": "merge",
        "runner": "codex", "model": None, "prompt_version": "cafebabe",
        "input_sha256": "0" * 64, "usage": None, "attempts": 2,
        "provenance_note": "Recorded live on the exact matched input.",
    }))
    (demo / "diffs" / "case.diff").write_text("-All systems work.\n+Some systems work.\n")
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
    packet = Packet.model_validate(packet_raw)
    packet_path.write_text(packet.model_dump_json())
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
    assert "input ${shortHash" in first.decode()


def test_source_text_cannot_escape_json_and_core_controls_are_baked(tmp_path):
    manifest, _ = write_demo(tmp_path)
    html = build(manifest).read_text()
    assert "</script><img" not in html
    assert "\\u003c/script\\u003e\\u003cimg" in html
    assert html.count('<script id="epr-data"') == 1
    assert "innerHTML" not in html
    for label in (
        "case-rail", "effort-switch", "Epistemic diff", "File diff",
        "Deterministic gates", "Model judgments", "Open issue",
        "Download DecisionRecord", "DecisionRecord and IssueRecord",
    ):
        assert label in html
    data = viewer_data(html)
    assert MALICIOUS in data["cases"][0]["sources"]["source:a"]["text"]
    assert 'makeDecision("open_issue"' in html
    assert '"Disposition"' in html
    assert "row.caught == null" in html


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


def test_aggregate_quotes_are_stably_deduplicated(tmp_path):
    thorough = packet_for("thorough")
    manifest, _ = write_demo(tmp_path, thorough)
    focused = packet_for("focused", "focused-fixture")
    focused_path = tmp_path / "demo" / "packets" / "focused.json"
    focused_path.write_text(focused.model_dump_json())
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


def test_extra_packet_appears_as_validated_live_run(tmp_path):
    manifest, _ = write_demo(tmp_path)
    live = packet_for("focused", "live-question")
    live_path = tmp_path / "live.json"
    live_path.write_text(live.model_dump_json(indent=2))
    html = build(manifest, extra_packets=[live_path]).read_text()
    data = viewer_data(html)
    live_case = next(item for item in data["cases"] if item["id"] == "live-live-question")
    assert live_case["section"] == "Live runs"
    assert live_case["tiers"]["focused"]["packet_sha256"] == live.sha256()
    assert live_case["diff"] == ""
