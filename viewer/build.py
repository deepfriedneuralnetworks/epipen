"""Bake Epistemic PR demo data into one deterministic, file://-safe HTML file.

The committed manifest is deliberately only display glue.  Product data stays
in the validated Packet, DecisionRecord, IssueRecord, and BaselineReview
contracts; this builder embeds those artifacts without inventing a second
epistemic schema.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import quote


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "src"))

from epr import viewer as viewer_mod  # noqa: E402
from epr.model import LegacyPacketV1, Packet  # noqa: E402
from epr.stages import BaselineReview  # noqa: E402


DATA_MARKER = viewer_mod.DATA_MARKER
DEMO_SCHEMA = "epr.demo.v1"
VIEWER_SCHEMA = viewer_mod.VIEWER_SCHEMA
EFFORT_ORDER = ("focused", "thorough", "adversarial")
# Overridden runs record `custom`. Accepted and rendered last; never a preset
# the demo enumerates.
ACCEPTED_TIERS = EFFORT_ORDER + ("custom",)


class BuildError(ValueError):
    """A committed viewer input is missing, malformed, or internally stale."""


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text())
    except FileNotFoundError as exc:
        raise BuildError(f"missing viewer input: {path}") from exc
    except json.JSONDecodeError as exc:
        raise BuildError(f"invalid JSON in {path}: {exc}") from exc


def _demo_root(manifest_path: Path) -> Path:
    """Manifest paths are repo-relative; temp fixtures conventionally use demo/."""
    parent = manifest_path.resolve().parent
    return parent.parent if parent.name == "demo" else parent


def _resolve(root: Path, value: str | Path, *, beside: Path | None = None) -> Path:
    path = Path(value)
    if path.is_absolute():
        return path
    # Committed manifests conventionally live in demo/: accept both explicit
    # repo-relative paths (demo/packets/...) and concise manifest-relative paths
    # (packets/...).
    candidates = [root / path, root / "demo" / path]
    if beside is not None:
        candidates.append(beside / path)
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return candidates[0]


def _relative(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.resolve().as_posix()


_safe_json = viewer_mod.safe_json


def _canonical_sha(value: Any) -> str:
    encoded = json.dumps(
        value, ensure_ascii=False, allow_nan=False,
        separators=(",", ":"), sort_keys=True,
    ).encode()
    return hashlib.sha256(encoded).hexdigest()


_viewer_packet = viewer_mod.viewer_packet


def _packet_spec(
    manifest: dict[str, Any], case: dict[str, Any], tier: str, raw: Any
) -> tuple[str, str | None]:
    if isinstance(raw, str):
        path_value = raw
        expected = None
    elif isinstance(raw, dict) and isinstance(raw.get("path"), str):
        path_value = raw["path"]
        expected = raw.get("sha256") or raw.get("packet_sha256")
    else:
        raise BuildError(
            f"case {case.get('id', '<unknown>')} tier {tier}: packet must be a path "
            "or {path, sha256}"
        )

    # Keep compatibility with the terse manifest form while still requiring a
    # committed canonical hash somewhere in the manifest.
    for hashes in (
        case.get("packet_hashes", {}),
        manifest.get("packet_hashes", {}),
        manifest.get("hashes", {}),
    ):
        if not expected and isinstance(hashes, dict):
            expected = hashes.get(tier) or hashes.get(path_value)
    return path_value, expected


def _load_packet(
    path: Path, expected_hash: str | None, *, require_hash: bool
) -> tuple[Packet, str]:
    try:
        packet = Packet.model_validate(_read_json(path))
    except Exception as exc:
        if isinstance(exc, BuildError):
            raise
        raise BuildError(f"invalid Packet in {path}: {exc}") from exc
    canonical_hash = packet.sha256()
    if require_hash and not expected_hash:
        raise BuildError(f"manifest is missing canonical packet hash for {path}")
    if expected_hash and expected_hash != canonical_hash:
        raise BuildError(
            f"packet hash mismatch for {path}: expected {expected_hash}, "
            f"computed {canonical_hash}"
        )
    return packet, canonical_hash


def _load_baseline(path: Path) -> dict[str, Any]:
    raw = _read_json(path)
    if not isinstance(raw, dict):
        raise BuildError(f"baseline must be a JSON object: {path}")
    review_raw = raw.get("review") or {
        key: raw[key]
        for key in ("review_markdown", "recommendation")
        if key in raw
    }
    try:
        review = BaselineReview.model_validate(review_raw)
    except Exception as exc:
        raise BuildError(f"invalid BaselineReview in {path}: {exc}") from exc
    metadata = {
        key: raw.get(key)
        for key in ("runner", "model", "prompt_version", "input_sha256", "usage",
                    "provenance_note", "attempts")
        if key in raw
    }
    return {**review.model_dump(mode="json"), **metadata}


def _source_roots(root: Path) -> tuple[Path, ...]:
    candidates = [root / "demo" / name for name in ("sources", "case-sources")]
    candidates += list((root / "fixtures").glob("*/sources"))
    candidates += list((root / "kbs").glob("*/sources"))
    candidates += [root / "work" / "kb" / "sources"]
    candidates += list((root / "demo" / "slices").glob("*/head/sources"))
    repo = root.resolve()
    return tuple(p.resolve() for p in candidates if p.is_dir() and p.resolve().is_relative_to(repo))


def _source_candidates(
    root: Path,
    case: dict[str, Any],
    locator: str | None,
    source_id: str,
    packet_path: Path,
) -> list[Path]:
    out: list[Path] = []
    slice_value = case.get("slice")
    slice_path = _resolve(root, slice_value) if isinstance(slice_value, str) else None
    fixture_value = case.get("fixture", "fixtures/attention-wiki")
    fixture_path = _resolve(root, fixture_value) if isinstance(fixture_value, str) else None
    if locator:
        loc = Path(locator)
        if loc.is_absolute():
            out.append(loc)
        else:
            out.append(root / loc)
            out.append(root / "demo" / loc)
            if slice_path:
                out.append(slice_path / "head" / loc)
            if fixture_path:
                out.append(fixture_path / loc)
    filename = source_id.replace(":", "-").replace("/", "-") + ".md"
    if slice_path:
        out.append(slice_path / "head" / "sources" / filename)
    if fixture_path:
        out.append(fixture_path / "sources" / filename)
    for parent in packet_path.parents:
        if (parent / "sources").is_dir():
            out.append(parent / "sources" / filename)
            break
    # Stable de-duplication without resolving nonexistent paths.
    seen: set[str] = set()
    return [p for p in out if not (str(p) in seen or seen.add(str(p)))]


def _explicit_source_specs(case: dict[str, Any]) -> dict[str, Any]:
    raw = case.get("sources", {})
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, list):
        return {
            str(item["id"]): item
            for item in raw
            if isinstance(item, dict) and item.get("id")
        }
    raise BuildError(f"case {case.get('id')}: sources must be a mapping or list")


def _collect_sources(
    root: Path,
    case: dict[str, Any],
    packet_entries: Iterable[tuple[Packet, Path]],
) -> dict[str, dict[str, Any]]:
    explicit = _explicit_source_specs(case)
    wanted: dict[str, dict[str, Any]] = {}
    for source_id, spec in explicit.items():
        if isinstance(spec, str):
            wanted[source_id] = {"locator": spec, "quotes": []}
        elif isinstance(spec, dict):
            wanted[source_id] = {
                "locator": spec.get("path") or spec.get("file"),
                "quotes": [],
            }
        else:
            raise BuildError(f"case {case.get('id')}: invalid source spec for {source_id}")

    packet_entries = list(packet_entries)
    for packet, _ in packet_entries:
        for grounding in packet.grounding:
            item = wanted.setdefault(
                grounding.source_id,
                {"locator": grounding.locator.file, "quotes": []},
            )
            item["locator"] = item.get("locator") or grounding.locator.file
            quote = {
                "quote": grounding.quote,
                "heading": grounding.locator.heading,
                "why_relevant": grounding.why_relevant,
            }
            if quote not in item["quotes"]:
                item["quotes"].append(quote)
        for source_id in packet.scan.source_set:
            wanted.setdefault(source_id, {"locator": None, "quotes": []})
        for delta in packet.deltas:
            for evidence in delta.evidence:
                wanted.setdefault(evidence.source, {"locator": None, "quotes": []})

    sources: dict[str, dict[str, Any]] = {}
    packet_path = packet_entries[0][1] if packet_entries else root
    allowed_roots = _source_roots(root)
    for source_id in sorted(wanted):
        item = wanted[source_id]
        candidates = _source_candidates(
            root, case, item.get("locator"), source_id, packet_path
        )
        found = next((p for p in candidates if any(p.resolve().is_relative_to(
            source_root) for source_root in allowed_roots) and p.is_file()), None)
        sources[source_id] = {
            "path": _relative(found, root) if found else (item.get("locator") or ""),
            "text": found.read_text() if found else "",
            "quotes": item["quotes"],
        }
    return sources


def _entity_roots(root: Path) -> tuple[Path, ...]:
    """The only KB directories whose claim/topic bytes may be bundled."""
    candidates: list[Path] = []
    for fixture in (root / "fixtures").glob("*"):
        candidates.extend((fixture / "claims", fixture / "topics"))
    for living in (root / "kbs").glob("*"):
        candidates.extend((living / "claims", living / "topics"))
    candidates.extend(
        (root / "work" / "kb" / "claims", root / "work" / "kb" / "topics")
    )
    for head in (root / "demo" / "slices").glob("*/head"):
        candidates.extend((head / "claims", head / "topics"))
    repo = root.resolve()
    return tuple(
        path.resolve()
        for path in candidates
        if path.is_dir() and path.resolve().is_relative_to(repo)
    )


def _entity_relative_path(ref: str) -> Path | None:
    match = re.fullmatch(r"(claim|topic):([A-Za-z0-9][A-Za-z0-9._/-]*)", ref)
    if not match:
        return None
    kind, entity_id = match.groups()
    relative = Path("claims" if kind == "claim" else "topics") / f"{entity_id}.md"
    if relative.is_absolute() or ".." in relative.parts:
        return None
    return relative


def _case_entity_bases(root: Path, case: dict[str, Any]) -> list[Path]:
    bases: list[Path] = []
    slice_value = case.get("slice")
    if isinstance(slice_value, str):
        bases.append(_resolve(root, slice_value) / "head")
    case_id = case.get("id")
    if isinstance(case_id, str):
        bases.append(root / "demo" / "slices" / case_id / "head")
    fixture_value = case.get("fixture")
    if isinstance(fixture_value, str):
        bases.append(_resolve(root, fixture_value))
    bases.append(root / "work" / "kb")
    seen: set[str] = set()
    return [path for path in bases if not (str(path) in seen or seen.add(str(path)))]


def _find_entity_file(root: Path, case: dict[str, Any], relative: Path) -> Path | None:
    allowed_roots = _entity_roots(root)
    candidates = [base / relative for base in _case_entity_bases(root, case)]
    return next(
        (
            path
            for path in candidates
            if path.is_file()
            and any(
                path.resolve().is_relative_to(allowed_root)
                for allowed_root in allowed_roots
            )
        ),
        None,
    )


def _same_diff_line(actual: str, expected: str) -> bool:
    return actual.rstrip("\r\n") == expected.rstrip("\r\n")


def _apply_unified_hunks(base_text: str, lines: list[str], *, label: str) -> str:
    """Apply one file's unified hunks in memory and verify every old byte-line."""
    base = base_text.splitlines(keepends=True)
    output: list[str] = []
    cursor = 0
    index = 0
    saw_hunk = False
    hunk_pattern = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
    while index < len(lines):
        match = hunk_pattern.match(lines[index])
        if not match:
            index += 1
            continue
        saw_hunk = True
        old_start = int(match.group(1))
        old_count = int(match.group(2) or "1")
        start = 0 if old_start == 0 else old_start - 1
        if start < cursor or start > len(base):
            raise BuildError(f"cannot materialize {label}: invalid hunk boundary")
        output.extend(base[cursor:start])
        cursor = start
        consumed = 0
        index += 1
        last_prefix = ""
        while index < len(lines) and not lines[index].startswith(("@@ ", "diff --git ")):
            line = lines[index]
            prefix = line[:1]
            if prefix == "\\":
                if last_prefix in {" ", "+"} and output:
                    output[-1] = output[-1].rstrip("\r\n")
                index += 1
                continue
            if prefix not in {" ", "+", "-"}:
                index += 1
                continue
            content = line[1:]
            if prefix in {" ", "-"}:
                if cursor >= len(base) or not _same_diff_line(base[cursor], content):
                    raise BuildError(
                        f"cannot materialize {label}: diff does not match allow-listed base"
                    )
                if prefix == " ":
                    output.append(base[cursor])
                cursor += 1
                consumed += 1
            else:
                output.append(content)
            last_prefix = prefix
            index += 1
        if consumed != old_count:
            raise BuildError(f"cannot materialize {label}: hunk length mismatch")
    if not saw_hunk:
        raise BuildError(f"cannot materialize {label}: diff has no hunks")
    output.extend(base[cursor:])
    return "".join(output)


def _materialized_entity_heads(
    root: Path, case: dict[str, Any], diff: str
) -> dict[str, str]:
    """Materialize claim/topic head files from the committed semantic diff."""
    lines = diff.splitlines(keepends=True)
    starts = [i for i, line in enumerate(lines) if line.startswith("diff --git ")]
    starts.append(len(lines))
    heads: dict[str, str] = {}
    for offset, end in zip(starts, starts[1:]):
        block = lines[offset:end]
        if not block:
            continue
        before_header = next((line for line in block if line.startswith("--- ")), "")
        after_header = next((line for line in block if line.startswith("+++ ")), "")
        before_name = before_header[4:].strip()
        after_name = after_header[4:].strip()
        if after_name == "/dev/null" or not after_name.startswith("b/"):
            continue
        after_relative = Path(after_name.removeprefix("b/"))
        if after_relative.parts[:1] not in {("claims",), ("topics",)}:
            continue
        if after_relative.is_absolute() or ".." in after_relative.parts:
            raise BuildError(f"unsafe KB entity path in diff: {after_name}")
        if before_name == "/dev/null":
            base_text = ""
        elif before_name.startswith("a/"):
            before_relative = Path(before_name.removeprefix("a/"))
            base_path = _find_entity_file(root, case, before_relative)
            if not base_path:
                raise BuildError(
                    f"cannot materialize {after_relative}: allow-listed base is missing"
                )
            base_text = base_path.read_text()
        else:
            raise BuildError(f"unsafe KB entity base path in diff: {before_name}")
        heads[after_relative.as_posix()] = _apply_unified_hunks(
            base_text, block, label=after_relative.as_posix()
        )
    return heads


def _collect_entities(
    root: Path,
    case: dict[str, Any],
    packet_entries: Iterable[tuple[Packet, Path]],
    diff: str,
    diff_path: str,
) -> dict[str, dict[str, str]]:
    wanted: set[str] = set()
    for packet, _ in packet_entries:
        for delta in packet.deltas:
            wanted.add(f"claim:{delta.claim_id}")
            if delta.topic:
                wanted.add(f"topic:{delta.topic}")
        references = (
            list(packet.scan.roots)
            + [item.target for item in packet.impact]
            + [item.target for item in packet.checks.model]
            + [location for item in packet.checks.hard for location in item.locations]
        )
        if packet.trigger.ref:
            references.append(packet.trigger.ref)
        wanted.update(
            ref for ref in references if ref.startswith(("claim:", "topic:"))
        )

    proposed = _materialized_entity_heads(root, case, diff) if diff else {}
    entities: dict[str, dict[str, str]] = {}
    for ref in sorted(wanted):
        relative = _entity_relative_path(ref)
        if not relative:
            continue
        key = relative.as_posix()
        if key in proposed:
            entities[ref] = {
                "path": f"{diff_path} → {key}",
                "text": proposed[key],
                "version": "proposed",
            }
            continue
        found = _find_entity_file(root, case, relative)
        entities[ref] = {
            "path": _relative(found, root) if found else "",
            "text": found.read_text() if found else "",
            "version": "current",
        }
    return entities


def _case_diff(root: Path, case: dict[str, Any]) -> tuple[str, str]:
    value = case.get("diff") or case.get("raw_diff")
    if not value and isinstance(case.get("slice"), str):
        candidate = _resolve(root, case["slice"]) / "upstream.diff"
        if candidate.exists():
            value = _relative(candidate, root)
    if not value:
        return "", ""
    path = _resolve(root, value)
    if not path.is_file():
        raise BuildError(f"missing raw diff for case {case.get('id')}: {path}")
    return path.read_text(), _relative(path, root)


def _optional_diff(root: Path, value: Any, case_id: str) -> tuple[str, str]:
    if not value:
        return "", ""
    path = _resolve(root, value)
    if not path.is_file():
        raise BuildError(f"missing upstream diff for case {case_id}: {path}")
    return path.read_text(), _relative(path, root)


def _build_case(
    root: Path, manifest: dict[str, Any], raw_case: dict[str, Any]
) -> dict[str, Any]:
    case_id = raw_case.get("id")
    if not isinstance(case_id, str) or not case_id:
        raise BuildError("every demo case needs a non-empty id")
    packets = raw_case.get("packets")
    if not isinstance(packets, dict) or not packets:
        raise BuildError(f"case {case_id} needs at least one packet tier")

    tier_data: dict[str, Any] = {}
    packet_entries: list[tuple[Packet, Path]] = []
    for tier in ACCEPTED_TIERS:
        if tier not in packets:
            continue
        path_value, expected = _packet_spec(manifest, raw_case, tier, packets[tier])
        packet_path = _resolve(root, path_value)
        packet, canonical_hash = _load_packet(
            packet_path, expected, require_hash=True
        )
        if packet.effort.tier != tier:
            raise BuildError(
                f"case {case_id}: manifest tier {tier} contains {packet.effort.tier} packet"
            )
        evidence_class, evidence_label = _packet_evidence_class(packet)
        tier_data[tier] = {
            "packet": _viewer_packet(packet),
            "packet_sha256": canonical_hash,
            "path": _relative(packet_path, root),
            "evidence_class": evidence_class,
            "evidence_label": evidence_label,
        }
        packet_entries.append((packet, packet_path))
    unknown_tiers = sorted(set(packets) - set(ACCEPTED_TIERS))
    if unknown_tiers:
        raise BuildError(f"case {case_id}: unknown effort tier(s): {unknown_tiers}")

    baseline = None
    baseline_value = raw_case.get("baseline")
    if baseline_value:
        baseline_path = _resolve(root, baseline_value)
        baseline = {
            **_load_baseline(baseline_path),
            "path": _relative(baseline_path, root),
        }
    diff, diff_path = _case_diff(root, raw_case)
    upstream_diff, upstream_diff_path = _optional_diff(
        root, raw_case.get("upstream_diff"), case_id
    )
    evidence_pairs = {
        (entry["evidence_class"], entry["evidence_label"])
        for entry in tier_data.values()
    }
    if len(evidence_pairs) == 1:
        evidence_class, evidence_label = next(iter(evidence_pairs))
    else:
        evidence_class, evidence_label = "mixed", "Mixed packet provenance"
    requested_kind = str(raw_case.get("kind") or "worked_example")
    requested_section = str(raw_case.get("section") or "Demo cases")
    normalized_kind = re.sub(r"[-_\s]+", " ", requested_kind.strip().casefold())
    normalized_section = re.sub(
        r"[-_\s]+", " ", requested_section.strip().casefold()
    )
    if "live" in normalized_kind.split() or "live" in normalized_section.split():
        raise BuildError(
            f"case {case_id}: manifest metadata cannot label an unbound packet live"
        )
    return {
        "id": case_id,
        "label": str(raw_case.get("label") or packet_entries[0][0].title),
        "kind": requested_kind,
        "section": requested_section,
        "evidence_class": evidence_class,
        "evidence_label": evidence_label,
        "summary": str(raw_case.get("summary") or raw_case.get("description") or ""),
        "diff": diff,
        "diff_path": diff_path,
        "upstream_diff": upstream_diff,
        "upstream_diff_path": upstream_diff_path,
        "baseline": baseline,
        # What the review actually read, which may be a pinned fixture even
        # when the case is filed under that fixture's living successor.
        "reviewed_against": str(raw_case.get("fixture") or ""),
        "sources": _collect_sources(root, raw_case, packet_entries),
        "entities": _collect_entities(
            root, raw_case, packet_entries, diff, diff_path
        ),
        "tiers": tier_data,
    }


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-") or "run"


_packet_evidence_class = viewer_mod.packet_evidence_class


def _add_extra_packets(
    data: dict[str, Any], root: Path, extra_packets: Iterable[str | Path]
) -> None:
    extras: dict[str, dict[str, Any]] = {}
    for raw_path in extra_packets:
        packet_path = _resolve(root, raw_path, beside=Path.cwd())
        packet, canonical_hash = _load_packet(
            packet_path, expected_hash=None, require_hash=False
        )
        evidence_class, evidence_label = _packet_evidence_class(packet)
        prefix = {"designed": "designed", "local": "local"}[evidence_class]
        section = {
            "designed": "Designed packets",
            "local": "Local packets",
        }[evidence_class]
        kind = {
            "designed": "designed_run",
            "local": "local_run",
        }[evidence_class]
        case_id = f"{prefix}-{_slug(packet.pr_id)}"
        case = extras.setdefault(
            case_id,
            {
                "id": case_id,
                "label": packet.title,
                "kind": kind,
                "kb": None,
                "section": section,
                "evidence_class": evidence_class,
                "evidence_label": evidence_label,
                "summary": "Validated local packet; source and file diff may be unavailable.",
                "diff": "",
                "diff_path": "",
                "upstream_diff": "",
                "upstream_diff_path": "",
                "baseline": None,
                "sources": {},
                "entities": {},
                "tiers": {},
                "_entries": [],
            },
        )
        tier = packet.effort.tier
        if tier in case["tiers"]:
            raise BuildError(f"duplicate extra packet for {packet.pr_id} at tier {tier}")
        case["tiers"][tier] = {
            "packet": _viewer_packet(packet),
            "packet_sha256": canonical_hash,
            "path": _relative(packet_path, root),
            "evidence_class": evidence_class,
            "evidence_label": evidence_label,
        }
        case["_entries"].append((packet, packet_path))
    for case in extras.values():
        entries = case.pop("_entries")
        case["sources"] = _collect_sources(root, {}, entries)
        case["entities"] = _collect_entities(root, {}, entries, "", "")
        data["cases"].append(case)


def _clean_control_result_row(
    root: Path, artifact_path: Path, expected_sha: str,
) -> dict[str, Any]:
    artifact_path = artifact_path.resolve()
    allowed = (root / "demo" / "live" / "clean-control").resolve()
    if not artifact_path.is_relative_to(allowed) or not artifact_path.is_file():
        raise BuildError("clean-control result has invalid provenance path")
    actual_sha = hashlib.sha256(artifact_path.read_bytes()).hexdigest()
    summary = _read_json(artifact_path)
    count = summary.get("count") if isinstance(summary, dict) else None
    observations = summary.get("observations") if isinstance(summary, dict) else None
    if (
        actual_sha != expected_sha
        or not isinstance(summary, dict)
        or summary.get("schema_version") != "epr.clean-control.v1"
        or summary.get("proposal_runner") != "fake"
        or summary.get("review_runner") != "codex"
        or summary.get("effort") != "thorough"
        or not isinstance(summary.get("input_sha256"), str)
        or not re.fullmatch(r"[0-9a-f]{64}", summary["input_sha256"])
        or type(count) is not int
        or count < 1
        or not isinstance(observations, list)
        or len(observations) != count
    ):
        raise BuildError("clean-control result has invalid provenance receipt")
    dispositions = {
        name: 0 for name in ("merge", "narrow", "request_changes", "open_issue")
    }
    seen_paths: set[Path] = set()
    seen_hashes: set[str] = set()
    seen_runs: set[int] = set()
    any_blocked = False
    for observation in observations:
        if not isinstance(observation, dict):
            raise BuildError("clean-control observation must be an object")
        packet_ref = observation.get("packet")
        packet_sha256 = observation.get("packet_sha256")
        run_number = observation.get("run")
        if (
            not isinstance(packet_ref, str)
            or not isinstance(packet_sha256, str)
            or type(run_number) is not int
        ):
            raise BuildError("clean-control observation lacks a packet binding")
        packet_path = _resolve(root, packet_ref).resolve()
        if (
            not packet_path.is_relative_to(allowed)
            or not packet_path.is_file()
            or packet_path in seen_paths
            or packet_sha256 in seen_hashes
            or run_number in seen_runs
        ):
            raise BuildError("clean-control observation is duplicated or unbound")
        seen_paths.add(packet_path)
        seen_hashes.add(packet_sha256)
        seen_runs.add(run_number)
        try:
            packet = LegacyPacketV1.model_validate_json(packet_path.read_text())
        except ValueError as exc:
            raise BuildError("clean-control observation has an invalid packet") from exc
        hard = [row.check for row in packet.checks.hard if row.status == "fail"]
        findings = [
            row.check for row in packet.checks.model
            if row.status == "concern"
            and row.severity in {"blocking", "material"}
            and len(row.corroboration.raised_by) >= 2
        ]
        attacks = [
            f"{row.kind}:{row.outcome}" for row in packet.adversary.attacks
            if row.outcome in {"refuted", "weakened"} and row.raised_by >= 2
        ]
        blocked = packet.suggested_disposition != "merge"
        if (
            packet.sha256() != packet_sha256
            or packet.effort.tier != "thorough"
            or not packet.runs
            or packet.runs[0].runner != "fake"
            or {run.runner for run in packet.runs[1:]} != {"codex"}
            or observation.get("suggested_disposition")
            != packet.suggested_disposition
            or observation.get("hard_failures") != hard
            or observation.get("promoted_findings") != findings
            or observation.get("promoted_attacks") != attacks
            or observation.get("clean_control_blocked") is not blocked
            or observation.get("unsupported_blocker")
            is not (None if blocked else False)
        ):
            raise BuildError("clean-control observation disagrees with its packet")
        dispositions[packet.suggested_disposition] += 1
        any_blocked = any_blocked or blocked
    unsupported = None if any_blocked else 0
    if (
        seen_runs != set(range(1, count + 1))
        or summary.get("dispositions") != dispositions
        or summary.get("unsupported_blockers") != unsupported
    ):
        raise BuildError("clean-control aggregates disagree with observations")
    unsupported_text = (
        "pending adjudication" if unsupported is None
        else f"{unsupported} unsupported blocker(s)"
    )
    return {
        "case_id": "pr32-clean",
        "tier": "thorough",
        "method": f"codex review passes (n={count})",
        "defect_id": None,
        "caught": None,
        "suggested_disposition": f"merge {dispositions['merge']}/{count}",
        "unsupported_blocker": None if unsupported is None else unsupported > 0,
        "evidence": "committed full packets + clean-control summary",
        "evidence_class": "mixed",
        "evidence_label": "Mixed: designed proposal + live Codex review",
        "note": (
            f"Observed {unsupported_text} in {count} independent clean-control "
            "review passes; not an efficacy estimate."
        ),
        "provenance_kind": "clean_control",
        "provenance_artifact": _relative(artifact_path, root),
        "provenance_sha256": actual_sha,
    }


def _real_path_within(
    path: Path, boundary: Path, label: str, *, directory: bool,
) -> Path:
    """Resolve one descendant only after checking every lexical path component."""
    lexical_boundary = Path(os.path.abspath(boundary))
    lexical_path = Path(os.path.abspath(path))
    try:
        relative = lexical_path.relative_to(lexical_boundary)
    except ValueError as exc:
        raise BuildError(f"{label} escapes its allow-listed root") from exc
    current = lexical_boundary
    if current.is_symlink():
        raise BuildError(f"{label} cannot use symlinks")
    for part in relative.parts:
        current = current / part
        if current.is_symlink():
            raise BuildError(f"{label} cannot use symlinks")
    try:
        resolved_boundary = lexical_boundary.resolve(strict=True)
        resolved = lexical_path.resolve(strict=True)
    except FileNotFoundError as exc:
        raise BuildError(f"missing {label}: {path}") from exc
    if not resolved.is_relative_to(resolved_boundary):
        raise BuildError(f"{label} escapes its allow-listed root")
    right_kind = resolved.is_dir() if directory else resolved.is_file()
    if not right_kind:
        kind = "directory" if directory else "file"
        raise BuildError(f"{label} is not a real {kind} within its allow-list")
    return resolved


def _real_file_within(path: Path, boundary: Path, label: str) -> Path:
    return _real_path_within(path, boundary, label, directory=False)


def _real_directory_within(path: Path, boundary: Path, label: str) -> Path:
    return _real_path_within(path, boundary, label, directory=True)


def _confined_file_value(root: Path, value: str, label: str) -> Path:
    raw = Path(value)
    if raw.is_absolute() or ".." in raw.parts:
        raise BuildError(f"{label} must be a relative path within the repository")
    return _real_file_within(_resolve(root, raw), root, label)


def _recompute_live_summary(live_root: Path, study_plan: Path) -> dict[str, Any]:
    module_path = PROJECT_ROOT / "demo" / "summarize_live.py"
    spec = importlib.util.spec_from_file_location(
        "epr_viewer_live_summary", module_path
    )
    if not spec or not spec.loader:
        raise BuildError(f"cannot load live-results verifier: {module_path}")
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
        value = module.summarize_live(live_root, study_plan)
    except Exception as exc:
        raise BuildError(f"cannot recompute live-results ledger: {exc}") from exc
    if not isinstance(value, dict):
        raise BuildError("recomputed live-results ledger is not an object")
    return value


def _load_live_results_ledger(
    root: Path, manifest: dict[str, Any],
) -> tuple[Path, str, dict[str, Any], Path] | None:
    value = manifest.get("live_results")
    if value is None:
        return None
    if not isinstance(value, str) or not value:
        raise BuildError("live_results must be a non-empty path")
    path = _confined_file_value(root, value, "live-results ledger")
    raw = path.read_bytes()
    try:
        ledger = json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise BuildError(f"invalid live-results ledger {path}: {exc}") from exc
    if (
        not isinstance(ledger, dict)
        or ledger.get("schema_version") != "epr.live-results.v2"
        or not isinstance(ledger.get("attempts"), list)
        or not isinstance(ledger.get("head_to_head_rows"), list)
        or not isinstance(ledger.get("matrix_status"), list)
        or not isinstance(ledger.get("scaling_status"), list)
        or not isinstance(ledger.get("scaling_rows"), list)
    ):
        raise BuildError("live-results ledger has the wrong schema")

    study_plan = _real_file_within(
        root / "demo" / "live-study-plan.json", root, "live study plan"
    )
    live_root = _real_directory_within(
        root / "demo" / "live" / "v2", root, "live attempt root"
    )
    recomputed = _recompute_live_summary(live_root, study_plan)
    if ledger != recomputed:
        raise BuildError(
            "live-results ledger is stale or is not derivable from the canonical "
            "study plan and immutable finals"
        )
    return path, hashlib.sha256(raw).hexdigest(), ledger, live_root


_HOUSEKEEPING_NAMES = frozenset({
    ".DS_Store", ".epistemic", ".git", ".pytest_cache", "__pycache__",
})
_HOUSEKEEPING_SUFFIXES = frozenset({".pyc", ".pyo"})


def _bound_path_hash(path: Path) -> dict[str, Any]:
    if path.is_file():
        content = path.read_bytes()
        return {
            "kind": "file", "algorithm": "sha256",
            "sha256": hashlib.sha256(content).hexdigest(),
            "files": 1, "bytes": len(content),
        }
    digest = hashlib.sha256()
    files = 0
    byte_count = 0
    for member in sorted(path.rglob("*"), key=lambda item: item.as_posix()):
        relative = member.relative_to(path)
        if (
            any(part in _HOUSEKEEPING_NAMES for part in relative.parts)
            or member.suffix in _HOUSEKEEPING_SUFFIXES
        ):
            continue
        if member.is_symlink():
            raise BuildError("live receipt archive cannot use symlinks")
        if not member.is_file():
            continue
        content = member.read_bytes()
        digest.update(b"f\0" + relative.as_posix().encode("utf-8") + b"\0")
        digest.update(str(len(content)).encode("ascii") + b"\0" + content)
        files += 1
        byte_count += len(content)
    return {
        "kind": "directory", "algorithm": "sha256-tree-v2",
        "sha256": digest.hexdigest(), "files": files, "bytes": byte_count,
    }


def _validate_receipt_binding(
    attempt_dir: Path, binding: Any, label: str,
) -> Path:
    if not isinstance(binding, dict):
        raise BuildError(f"live receipt {label} binding must be an object")
    archive = binding.get("archive")
    if not isinstance(archive, str) or not archive:
        raise BuildError(f"live receipt {label} binding lacks an archive path")
    relative = Path(archive)
    if relative.is_absolute() or ".." in relative.parts:
        raise BuildError(f"live receipt {label} archive has an unsafe path")
    kind = binding.get("kind")
    if kind == "file":
        path = _real_file_within(attempt_dir / relative, attempt_dir, label)
    elif kind == "directory":
        path = _real_directory_within(attempt_dir / relative, attempt_dir, label)
    else:
        raise BuildError(f"live receipt {label} binding has an invalid kind")
    actual = _bound_path_hash(path)
    expected_algorithm = binding.get("algorithm")
    if kind == "directory" and expected_algorithm in {
        "sha256-tree-v1", "sha256-tree-v2",
    }:
        actual["algorithm"] = expected_algorithm
    expected = {
        key: binding.get(key)
        for key in ("kind", "algorithm", "sha256", "files", "bytes")
    }
    if expected != actual:
        raise BuildError(f"live receipt {label} archive hash mismatch")
    return path


def _validate_recorded_final_receipt(final: dict[str, Any], final_path: Path) -> None:
    if (
        final.get("phase") != "complete"
        or not isinstance(final.get("exit_code"), int)
        or isinstance(final.get("exit_code"), bool)
        or final.get("exit_code") != 0
        or final.get("launch_error") is not None
        or final.get("result_error") is not None
    ):
        raise BuildError("live final records an unsuccessful command")
    attempt_dir = final_path.parent
    inputs = final.get("inputs")
    if not isinstance(inputs, dict):
        raise BuildError("live final inputs must be an object")
    required_inputs = {
        "fixture", "candidate", "diff", "cited", "full_context", "comparison",
    }
    if not required_inputs.issubset(inputs):
        raise BuildError("live final lacks the complete recorder input bindings")
    for label in sorted(required_inputs):
        _validate_receipt_binding(attempt_dir, inputs[label], f"input {label}")

    outputs = final.get("outputs")
    if not isinstance(outputs, dict) or not {"stdout", "stderr"}.issubset(outputs):
        raise BuildError("live final lacks command output bindings")
    for label in ("stdout", "stderr"):
        _validate_receipt_binding(attempt_dir, outputs[label], f"output {label}")
    artifacts = final.get("artifacts")
    if not isinstance(artifacts, dict) or "result" not in artifacts:
        raise BuildError("live final lacks its recorded result artifact")
    _validate_receipt_binding(attempt_dir, artifacts["result"], "result artifact")

    method = final.get("method")
    expected_exposure = {
        "fixture": False,
        "candidate": method != "ordinary-live",
        "diff": True,
        "cited": True,
        "full_context": method == "epr-live",
        "comparison": False,
    }
    context = final.get("context_contract")
    if (
        not isinstance(context, dict)
        or context.get("enforced_by_recorder") is not True
        or context.get("declared_exposure") != expected_exposure
    ):
        raise BuildError("live final has the wrong recorder context contract")
    if not isinstance(final.get("compute_ledger"), list):
        raise BuildError("live final lacks a compute ledger")


def _derive_live_matrix_row(
    root: Path,
    pointer: dict[str, Any],
    *,
    ledger_path: Path,
    ledger_sha256: str,
    ledger: dict[str, Any],
    live_root: Path,
) -> dict[str, Any]:
    pointer_ledger = pointer.get("provenance_ledger")
    if not isinstance(pointer_ledger, str):
        raise BuildError("live result row lacks a ledger path")
    if _confined_file_value(
        root, pointer_ledger, "live result ledger pointer"
    ) != ledger_path:
        raise BuildError("live result row points at a different ledger")
    if pointer.get("provenance_ledger_sha256") != ledger_sha256:
        raise BuildError("live result ledger hash mismatch")

    expected_row_sha = pointer.get("provenance_row_sha256")
    if not isinstance(expected_row_sha, str):
        raise BuildError("live result row lacks a canonical row hash")
    matches = [
        row for row in ledger["head_to_head_rows"]
        if isinstance(row, dict) and _canonical_sha(row) == expected_row_sha
    ]
    if len(matches) != 1:
        raise BuildError("live result row is not unique in the complete-matrix ledger")
    source = matches[0]

    case_id = source.get("case_id")
    effort_tier = source.get("effort_tier")
    method = source.get("method")
    matrix_matches = [
        item for item in ledger["matrix_status"]
        if (
            isinstance(item, dict)
            and item.get("complete") is True
            and item.get("case_id") == case_id
            and item.get("effort_tier") == effort_tier
            and isinstance(item.get("required_methods"), list)
            and method in item["required_methods"]
        )
    ]
    if len(matrix_matches) != 1:
        raise BuildError("live result row lacks one complete matrix")
    matrix = matrix_matches[0]

    final_relative = Path(str(source.get("final_path", "")))
    if (
        len(final_relative.parts) != 3
        or final_relative.name != "final.json"
        or final_relative.is_absolute()
        or ".." in final_relative.parts
    ):
        raise BuildError("live result row has an unsafe final path")
    final_path = _real_file_within(
        live_root / final_relative, live_root, "live final"
    )
    if final_relative.parts[0] != case_id:
        raise BuildError("live final case directory disagrees with its ledger row")
    pointer_artifact = pointer.get("provenance_artifact")
    if (
        not isinstance(pointer_artifact, str)
        or _confined_file_value(
            root, pointer_artifact, "live result artifact pointer"
        ) != final_path
    ):
        raise BuildError("live result row points at a different final")
    final_raw = final_path.read_bytes()
    final_sha = hashlib.sha256(final_raw).hexdigest()
    if (
        source.get("final_sha256") != final_sha
        or pointer.get("provenance_sha256") != final_sha
    ):
        raise BuildError("live final hash mismatch")
    try:
        final = json.loads(final_raw)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise BuildError(f"invalid live final {final_path}: {exc}") from exc

    expected_artifacts = {
        "ordinary-live": "ordinary-review",
        "context-ablation": "packet",
        "epr-live": "packet",
    }
    runners = final.get("runners")
    if (
        final.get("schema_version") != "epr.live-attempt.v2"
        or final.get("status") != "recorded"
        or final.get("eligible_for_live_claim") is not True
        or final.get("execution_class") != "live"
        or final.get("execution_origin") != "command"
        or method not in expected_artifacts
        or final.get("artifact_type") != expected_artifacts[method]
        or final.get("case_id") != case_id
        or final.get("run_id") != final_relative.parts[1]
        or final.get("method") != method
        or final.get("effort_tier") != effort_tier
        or not isinstance(runners, list)
        or not runners
        or any(runner not in {"codex", "openrouter", "claude-code"}
               for runner in runners)
    ):
        raise BuildError("live final does not satisfy the current live provenance contract")
    _validate_recorded_final_receipt(final, final_path)
    if source.get("input_binding_fingerprint") != _canonical_sha(final.get("inputs")):
        raise BuildError("live final input fingerprint mismatch")

    comparisons = final.get("comparisons")
    if not isinstance(comparisons, list):
        raise BuildError("live final comparisons must be a list")
    comparison_index = source.get("comparison_index")
    if comparison_index is None:
        if comparisons or any(source.get(field) is not None for field in (
            "defect_id", "caught", "caught_via", "comparison"
        )):
            raise BuildError("clean live row disagrees with its final")
    else:
        if (
            not isinstance(comparison_index, int)
            or isinstance(comparison_index, bool)
            or not 0 <= comparison_index < len(comparisons)
            or source.get("comparison") != comparisons[comparison_index]
        ):
            raise BuildError("live comparison row disagrees with its final")
        comparison = comparisons[comparison_index]
        if (
            not isinstance(comparison.get("defect_id"), str)
            or not comparison.get("defect_id")
            or not isinstance(comparison.get("caught"), bool)
            or (
                comparison.get("caught_via") is not None
                and not isinstance(comparison.get("caught_via"), str)
            )
        ):
            raise BuildError("live final has a malformed comparison observation")
        if any(source.get(field) != comparison.get(field) for field in (
            "defect_id", "caught", "caught_via"
        )):
            raise BuildError("live comparison values disagree with final.comparisons")

    labels = {
        "ordinary-live": "Recorded live ordinary review",
        "context-ablation": "Recorded live matched-schedule context ablation",
        "epr-live": "Recorded live Epistemic PR",
    }
    outcome = final.get("outcome")
    interpretation = matrix.get("interpretation")
    if (
        not isinstance(interpretation, dict)
        or not isinstance(interpretation.get("paragraph"), str)
        or not isinstance(matrix.get("study"), str)
        or not isinstance(matrix.get("minimum_runs_per_arm"), int)
        or isinstance(matrix.get("minimum_runs_per_arm"), bool)
    ):
        raise BuildError("complete live matrix has malformed derived metadata")
    derived = {
        "case_id": case_id,
        "tier": effort_tier,
        "method": method,
        "defect_id": source.get("defect_id"),
        "caught": source.get("caught"),
        "caught_via": source.get("caught_via"),
        "suggested_disposition": outcome,
        "unsupported_blocker": False if outcome == "merge" else None,
        "evidence": "complete receipt-bound live matrix",
        "evidence_class": "live",
        "evidence_label": labels[method],
        "note": interpretation["paragraph"],
        "matrix_study": matrix["study"],
        "matrix_minimum_runs_per_arm": matrix["minimum_runs_per_arm"],
        "comparison_index": comparison_index,
        "provenance_kind": "live_matrix_row",
        "provenance_artifact": _relative(final_path, root),
        "provenance_sha256": final_sha,
        "provenance_ledger": _relative(ledger_path, root),
        "provenance_ledger_sha256": ledger_sha256,
        "provenance_row_sha256": expected_row_sha,
    }
    return derived


def _project_live_attempts(
    root: Path, ledger: dict[str, Any], live_root: Path,
) -> list[dict[str, Any]]:
    published_paths = {
        str(row.get("final_path"))
        for row in ledger["head_to_head_rows"]
        if isinstance(row, dict)
    }
    matrix_by_case_tier = {
        (item.get("case_id"), item.get("effort_tier")): item
        for item in ledger["matrix_status"]
        if isinstance(item, dict)
    }
    scaling_by_case_tier = {
        (item.get("case_id"), item.get("effort_tier")): item
        for item in ledger["scaling_status"]
        if isinstance(item, dict)
    }
    projected: list[dict[str, Any]] = []
    seen_paths: set[str] = set()
    for index, attempt in enumerate(ledger["attempts"]):
        if not isinstance(attempt, dict):
            raise BuildError(f"live-results attempt {index} must be an object")
        relative_value = attempt.get("final_path")
        if not isinstance(relative_value, str):
            raise BuildError(f"live-results attempt {index} lacks a final path")
        relative = Path(relative_value)
        if (
            len(relative.parts) != 3
            or relative.name != "final.json"
            or relative.is_absolute()
            or ".." in relative.parts
            or relative_value in seen_paths
        ):
            raise BuildError(f"live-results attempt {index} has an unsafe or duplicate final")
        seen_paths.add(relative_value)
        final_path = _real_file_within(
            live_root / relative, live_root, "live attempt final"
        )
        raw = final_path.read_bytes()
        sha256 = hashlib.sha256(raw).hexdigest()
        try:
            final = json.loads(raw)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise BuildError(f"invalid live final {final_path}: {exc}") from exc
        if (
            attempt.get("final_sha256") != sha256
            or attempt.get("final") != final
            or attempt.get("case_id") != relative.parts[0]
            or attempt.get("run_id") != relative.parts[1]
            or final.get("case_id") != relative.parts[0]
            or final.get("run_id") != relative.parts[1]
        ):
            raise BuildError("live attempt ledger disagrees with its final receipt")

        published = relative_value in published_paths
        eligible = attempt.get("eligible_recorded_observation") is True
        if published:
            claim_status = "published-complete-matrix"
            claim_label = "Published only as part of a complete matched matrix"
        elif eligible:
            claim_status = "not-published-incomplete-or-scaling"
            claim_label = "Recorded live attempt; not a published head-to-head result"
        else:
            claim_status = "not-eligible"
            claim_label = "Not eligible for a live result claim"
        key = (attempt.get("case_id"), attempt.get("effort_tier"))
        matrix = matrix_by_case_tier.get(key)
        scaling = scaling_by_case_tier.get(key)
        projected.append({
            "case_id": attempt.get("case_id"),
            "run_id": attempt.get("run_id"),
            "method": attempt.get("method"),
            "effort_tier": attempt.get("effort_tier"),
            "status": attempt.get("status"),
            "outcome": attempt.get("outcome"),
            "eligible_for_live_claim": attempt.get("eligible_for_live_claim") is True,
            "eligible_recorded_observation": eligible,
            "claim_status": claim_status,
            "claim_label": claim_label,
            "matrix_status": matrix.get("status") if isinstance(matrix, dict) else None,
            "scaling_status": scaling.get("status") if isinstance(scaling, dict) else None,
            "final_path": _relative(final_path, root),
            "final_sha256": sha256,
            "receipt_text": raw.decode("utf-8"),
        })
    projected.sort(key=lambda item: (
        str(item["case_id"]), str(item["effort_tier"]),
        str(item["method"]), str(item["run_id"]),
    ))
    return projected


def _load_results(
    root: Path, manifest: dict[str, Any], cases: list[dict[str, Any]],
) -> dict[str, Any]:
    value = manifest.get("results")
    if value:
        raw = _read_json(_resolve(root, value))
    else:
        conventional = root / "demo" / "results.json"
        raw = _read_json(conventional) if conventional.exists() else {"rows": []}
    if not isinstance(raw, dict) or not isinstance(raw.get("rows"), list):
        raise BuildError("results artifact must contain a rows list")
    case_by_id = {case["id"]: case for case in cases}
    live_ledger = _load_live_results_ledger(root, manifest)
    rows: list[dict[str, Any]] = []
    seen_receipts: set[tuple[str, str]] = set()
    seen_live_rows: set[str] = set()
    expected_live_rows: set[str] = set()
    live_attempts: list[dict[str, Any]] = []
    scaling_rows: list[dict[str, Any]] = []
    if live_ledger is not None:
        _, _, ledger, live_root = live_ledger
        if not all(isinstance(row, dict) for row in ledger["scaling_rows"]):
            raise BuildError("live-results ledger has a non-object scaling row")
        scaling_rows = copy.deepcopy(ledger["scaling_rows"])
        expected_hashes = [
            _canonical_sha(row)
            for row in ledger["head_to_head_rows"]
            if isinstance(row, dict)
        ]
        if len(expected_hashes) != len(ledger["head_to_head_rows"]):
            raise BuildError("live-results ledger has a non-object result row")
        expected_live_rows = set(expected_hashes)
        if len(expected_live_rows) != len(expected_hashes):
            raise BuildError("live-results ledger duplicates a head-to-head row")
        # Attempt receipts are embedded ONCE, here. They used to be appended to
        # their case as well, which serialized every full final.json twice — the
        # single largest duplication in the baked payload. The viewer filters
        # this one list by case and tier instead.
        live_attempts = _project_live_attempts(root, ledger, live_root)
    for index, value in enumerate(raw["rows"]):
        if not isinstance(value, dict):
            raise BuildError(f"results row {index} must be an object")
        if value.get("provenance_kind") == "live_matrix_row":
            if live_ledger is None:
                raise BuildError(f"results row {index} has no live-results ledger")
            ledger_path, ledger_sha256, ledger, live_root = live_ledger
            derived = _derive_live_matrix_row(
                root,
                value,
                ledger_path=ledger_path,
                ledger_sha256=ledger_sha256,
                ledger=ledger,
                live_root=live_root,
            )
            row_sha = derived["provenance_row_sha256"]
            if row_sha in seen_live_rows:
                raise BuildError(f"results row {index} duplicates a live matrix row")
            seen_live_rows.add(row_sha)
            rows.append(derived)
            continue
        if value.get("provenance_kind") == "clean_control":
            artifact_value = value.get("provenance_artifact")
            expected_sha = value.get("provenance_sha256")
            if not isinstance(artifact_value, str) or not isinstance(expected_sha, str):
                raise BuildError(f"results row {index} lacks provenance binding")
            artifact_path = _resolve(root, artifact_value).resolve()
            receipt_key = (artifact_path.as_posix(), expected_sha)
            if receipt_key in seen_receipts:
                raise BuildError(f"results row {index} duplicates a provenance receipt")
            seen_receipts.add(receipt_key)
            derived = _clean_control_result_row(
                root, artifact_path, expected_sha
            )
            if derived["case_id"] not in case_by_id:
                raise BuildError(f"results row {index} has no matching demo case")
            rows.append(derived)
            continue
        case = case_by_id.get(value.get("case_id"))
        if case is None:
            raise BuildError(f"results row {index} names an unknown case")
        method = value.get("method")
        if method == "epr":
            tier = case["tiers"].get(value.get("tier"))
            if tier is None:
                raise BuildError(f"results row {index} names an unknown packet tier")
            evidence_class = tier["evidence_class"]
            evidence_label = tier["evidence_label"]
        elif method == "baseline":
            baseline = case.get("baseline")
            if baseline is None:
                evidence_class = "placeholder"
                evidence_label = "Placeholder · no comparison"
            elif baseline.get("runner") == "codex":
                evidence_class = "historical_record"
                evidence_label = "Historical Codex-labeled baseline"
            else:
                evidence_class = "local"
                evidence_label = "Validated local baseline"
        else:
            evidence_class = "local"
            evidence_label = "Unclassified local result"
        rows.append({
            **value,
            "evidence_class": evidence_class,
            "evidence_label": evidence_label,
        })
    if seen_live_rows != expected_live_rows:
        missing = sorted(expected_live_rows - seen_live_rows)
        extra = sorted(seen_live_rows - expected_live_rows)
        raise BuildError(
            "results rows do not exactly cover the complete live-results ledger "
            f"(missing={missing}, extra={extra})"
        )
    return {
        **raw,
        "rows": rows,
        "live_attempts": live_attempts,
        "scaling_rows": scaling_rows,
        "completed_scaling_rows": [
            copy.deepcopy(row)
            for row in scaling_rows if row.get("complete") is True
        ],
    }


def _load_kbs(root: Path, manifest: dict[str, Any]) -> list[dict[str, Any]]:
    """Browsable KB summaries: the generic layer under the demo overlay."""
    raw = manifest.get("kbs", [])
    if not isinstance(raw, list):
        raise BuildError("manifest kbs must be a list")
    kbs: list[dict[str, Any]] = []
    seen: set[str] = set()
    for index, entry in enumerate(raw):
        if not isinstance(entry, dict) or not isinstance(entry.get("id"), str):
            raise BuildError(f"manifest kbs[{index}] needs an id")
        kb_id = entry["id"]
        if kb_id in seen:
            raise BuildError(f"duplicate kb id {kb_id!r}")
        seen.add(kb_id)
        path_value = entry.get("path")
        if not isinstance(path_value, str) or not path_value:
            raise BuildError(f"kb {kb_id}: path is required")
        kb_dir = _real_directory_within(
            _resolve(root, path_value), root, f"kb {kb_id} path"
        )
        origin = None
        origin_value = entry.get("origin")
        if origin_value:
            origin = _read_json(
                _confined_file_value(root, str(origin_value), f"kb {kb_id} origin")
            )
        summary = viewer_mod.kb_summary(
            kb_dir, kb_id,
            title=str(entry.get("title") or kb_id),
            description=str(entry.get("description") or ""),
            origin=origin,
        )
        category = entry.get("category", "knowledge")
        if category not in {"living", "fixture", "knowledge"}:
            raise BuildError(
                f"kb {kb_id}: category must be living, fixture, or knowledge"
            )
        summary["category"] = category
        kbs.append(summary)
    return kbs


def _case_kb(raw_case: dict[str, Any], kb_ids: set[str]) -> str | None:
    """Which knowledge base this case is filed under in the viewer.

    A review that ran against a pinned fixture is filed under that fixture's
    living successor, because the fixtures are experiment inputs rather than
    browsable knowledge. The case keeps its `fixture` field, and the viewer
    states which snapshot the review actually read, so being filed under the
    successor never reads as having run against it.
    """
    explicit = raw_case.get("kb")
    if isinstance(explicit, str):
        if explicit not in kb_ids:
            raise BuildError(f"case {raw_case.get('id')}: unknown kb {explicit!r}")
        return explicit
    fixture = raw_case.get("fixture")
    if isinstance(fixture, str) and Path(fixture).name in kb_ids:
        return Path(fixture).name
    return None


def _load_flagship(
    root: Path, manifest: dict[str, Any], cases: list[dict[str, Any]],
    kb_ids: set[str],
) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    """The flagship block: pointer to a case plus the owner's decision state.

    A decision is only surfaced when a committed DecisionRecord binds to the
    exact packet hash of the flagship case — the manifest cannot assert one.
    """
    block = manifest.get("flagship")
    if block is None:
        return None, {}
    if not isinstance(block, dict):
        raise BuildError("manifest flagship must be an object")
    case_id = block.get("case")
    case = next((item for item in cases if item["id"] == case_id), None)
    if case is None:
        raise BuildError(f"flagship case {case_id!r} is not a manifest case")
    kb_id = block.get("kb")
    if kb_id not in kb_ids:
        raise BuildError(f"flagship kb {kb_id!r} is not a manifest kb")
    for key in ("preregistration", "run_record"):
        value = block.get(key)
        if not isinstance(value, str) or not value:
            raise BuildError(f"flagship requires a {key} artifact path")
        _confined_file_value(root, value, f"flagship {key}")

    decisions: dict[str, Any] = {}
    decision_value = block.get("decision")
    if decision_value:
        decision_path = _confined_file_value(
            root, str(decision_value), "flagship decision"
        )
        record = _read_json(decision_path)
        tiers = case["tiers"]
        packet_hashes = {entry["packet_sha256"] for entry in tiers.values()}
        pr_ids = {entry["packet"]["pr_id"] for entry in tiers.values()}
        if (
            not isinstance(record, dict)
            or record.get("pr_id") not in pr_ids
            or record.get("packet_sha256") not in packet_hashes
            or record.get("decision") not in {
                "merge", "narrow", "request_changes", "open_issue"}
            or not isinstance(record.get("by"), str) or not record["by"]
            or not isinstance(record.get("at"), str) or not record["at"]
        ):
            raise BuildError(
                "flagship decision record does not bind to the flagship packet"
            )
        decisions[record["pr_id"]] = record

    flagship = {
        "case_id": case_id,
        "kb": kb_id,
        "preregistration": str(block["preregistration"]),
        "run_record": str(block["run_record"]),
    }
    return flagship, decisions


# --- the judge report ---------------------------------------------------------
#
# The writeup is parsed HERE, at build time, into structured blocks. The viewer
# renders those blocks through its existing el()/textContent path, so the page
# gains a document without gaining a runtime markdown dependency or a single
# byte of raw markup assignment. `docs/judge_report.md` stays the one source of
# truth — it is still a normal markdown file a judge can read on GitHub.

# Every repo-relative path the report names is a real file in one public
# repository. Rendering those as links means "read the code" is one click
# rather than an instruction to go clone something.
REPO_URL = "https://github.com/deepfriedneuralnetworks/epipen"
REPO_BLOB = REPO_URL + "/blob/main/"
REPO_TREE = REPO_URL + "/tree/main/"
REPORT_DIR = "docs"


def _repo_path(target: str) -> str:
    """Resolve a report-relative link target to a repository-root path."""
    parts: list[str] = []
    for part in f"{REPORT_DIR}/{target}".split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            if parts:
                parts.pop()
            continue
        parts.append(part)
    return "/".join(parts)


def _repo_href(target: str) -> str:
    """A GitHub URL for a repo path, using tree/ for directories.

    GitHub serves directories under tree/ and 404s them under blob/, so the
    distinction is checked against the working tree rather than guessed from
    whether the path happens to end in a slash.
    """
    path = _repo_path(target)
    base = REPO_TREE if (PROJECT_ROOT / path).is_dir() else REPO_BLOB
    return base + path


_INLINE = re.compile(
    r"(?P<code>`[^`]+`)"
    r"|(?P<link>\[[^\]]+\]\([^)\s]+\))"
    r"|(?P<strong>\*\*[^*]+\*\*)"
    r"|(?P<em>(?<![\w*])\*[^*\n]+\*(?![\w*]))"
)


def _inline_spans(text: str, routes: set[str] | None = None) -> list[dict[str, Any]]:
    """Emphasis, code, and links. Everything else stays literal text."""
    spans: list[dict[str, Any]] = []
    cursor = 0
    for match in _INLINE.finditer(text):
        if match.start() > cursor:
            spans.append({"kind": "text", "text": text[cursor:match.start()]})
        cursor = match.end()
        raw = match.group()
        if match.lastgroup == "code":
            spans.append({"kind": "code", "text": raw[1:-1]})
        elif match.lastgroup == "strong":
            spans.append({"kind": "strong", "text": raw[2:-2]})
        elif match.lastgroup == "em":
            spans.append({"kind": "em", "text": raw[1:-1]})
        else:
            label, _, target = raw[1:-1].partition("](")
            if target.startswith("#/"):
                # An internal route: reading the argument and inspecting the
                # artifact become the same act.
                if routes is not None:
                    routes.add(target)
                spans.append({"kind": "link", "text": label, "route": target})
            elif re.match(r"^https?://", target):
                spans.append({"kind": "link", "text": label, "href": target})
            else:
                # A repo-relative path cannot resolve inside a single baked
                # file, but it does resolve on the public repository — so it
                # becomes a link there instead of inert text a reader has to
                # go find by hand. Targets are written relative to the report,
                # which lives in docs/.
                spans.append({
                    "kind": "link",
                    "text": label.strip("`"),
                    "href": _repo_href(target),
                    "code": label.startswith("`") and label.endswith("`"),
                })
    if cursor < len(text):
        spans.append({"kind": "text", "text": text[cursor:]})
    return spans


def _table_cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def _parse_report_markdown(text: str, routes: set[str]) -> tuple[str, list[dict[str, Any]]]:
    lines = text.splitlines()
    blocks: list[dict[str, Any]] = []
    title = ""
    index = 0
    paragraph: list[str] = []

    def flush() -> None:
        nonlocal paragraph
        if paragraph:
            blocks.append({
                "kind": "paragraph",
                "spans": _inline_spans(" ".join(paragraph), routes),
            })
            paragraph = []

    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        if stripped.startswith("```"):
            flush()
            index += 1
            body: list[str] = []
            while index < len(lines) and not lines[index].strip().startswith("```"):
                body.append(lines[index])
                index += 1
            index += 1
            blocks.append({"kind": "code", "text": "\n".join(body)})
            continue
        if not stripped:
            flush()
            index += 1
            continue
        if re.fullmatch(r"-{3,}", stripped):
            flush()
            blocks.append({"kind": "rule"})
            index += 1
            continue
        heading = re.match(r"^(#{1,6})\s+(.*)$", stripped)
        if heading:
            flush()
            level = len(heading.group(1))
            if level == 1 and not title:
                title = heading.group(2).strip()
            else:
                blocks.append({
                    "kind": "heading", "level": level,
                    "spans": _inline_spans(heading.group(2).strip(), routes),
                })
            index += 1
            continue
        if stripped.startswith(">"):
            flush()
            quote: list[str] = []
            while index < len(lines) and lines[index].strip().startswith(">"):
                quote.append(lines[index].strip().lstrip(">").strip())
                index += 1
            blocks.append({"kind": "quote", "spans": _inline_spans(" ".join(quote), routes)})
            continue
        # A table needs its header separator on the very next line.
        if stripped.startswith("|") and index + 1 < len(lines) and re.fullmatch(
            r"\|[\s:|-]+\|", lines[index + 1].strip()
        ):
            flush()
            head = _table_cells(stripped)
            index += 2
            rows: list[list[str]] = []
            while index < len(lines) and lines[index].strip().startswith("|"):
                rows.append(_table_cells(lines[index].strip()))
                index += 1
            blocks.append({
                "kind": "table",
                "head": [_inline_spans(cell, routes) for cell in head],
                "rows": [[_inline_spans(cell, routes) for cell in row] for row in rows],
            })
            continue
        bullet = re.match(r"^([-*]|\d+\.)\s+(.*)$", stripped)
        if bullet:
            flush()
            ordered = not bullet.group(1) in {"-", "*"}
            items: list[str] = []
            while index < len(lines):
                current = lines[index].strip()
                match_item = re.match(r"^([-*]|\d+\.)\s+(.*)$", current)
                if match_item:
                    items.append(match_item.group(2))
                    index += 1
                elif current and lines[index].startswith((" ", "\t")) and items:
                    items[-1] += " " + current      # a wrapped continuation line
                    index += 1
                else:
                    break
            blocks.append({
                "kind": "list", "ordered": ordered,
                "items": [_inline_spans(item, routes) for item in items],
            })
            continue
        paragraph.append(stripped)
        index += 1
    flush()
    return title, blocks


def _reject_unparsed_markup(blocks: list[dict[str, Any]], path: Path) -> None:
    """Fail the build when link markup survives into rendered text.

    The inline grammar is flat, so a link wrapped in emphasis — `**[a](b)**` —
    matches the emphasis alternative first and the link markup is carried
    through as literal characters. That renders as visible `[a](b)` on the page
    instead of a link. It shipped once; it is a build error now.
    """
    literal: list[str] = []

    def walk(spans: Any) -> None:
        for span in spans or []:
            if not isinstance(span, dict):
                continue
            if span.get("kind") in {"text", "strong", "em"}:
                text = str(span.get("text", ""))
                if re.search(r"\[[^\]]+\]\([^)\s]+\)", text):
                    literal.append(text.strip()[:80])

    for block in blocks:
        if block.get("kind") == "code":
            continue
        walk(block.get("spans"))
        for item in block.get("items") or []:
            walk(item)
        for cell in block.get("head") or []:
            walk(cell)
        for row in block.get("rows") or []:
            for cell in row:
                walk(cell)
    if literal:
        raise BuildError(
            f"judge report has link markup that did not parse (emphasis around a "
            f"link is not supported): {literal} in {path}")


def _load_report(root: Path, manifest: dict[str, Any], data: dict[str, Any]) -> None:
    block = manifest.get("report")
    if block is None:
        return
    if not isinstance(block, dict) or not isinstance(block.get("path"), str):
        raise BuildError("manifest report must be an object with a path")
    path = _confined_file_value(root, block["path"], "judge report")
    routes: set[str] = set()
    title, blocks = _parse_report_markdown(path.read_text(), routes)
    if not blocks:
        raise BuildError(f"judge report parsed to nothing: {path}")
    _reject_unparsed_markup(blocks, path)

    # A link into the artifact must actually land somewhere. Validating here
    # means a renamed case or KB fails the build instead of shipping a button
    # that silently does nothing.
    known = {"#/"}
    known |= {f"#/case/{case['id']}" for case in data["cases"]}
    for kb in data["kbs"]:
        known.add(f"#/kb/{kb['id']}")
        known |= {f"#/kb/{kb['id']}/{tab}" for tab in ("claims", "sources", "prs")}
        # Deep links are validated against the actual entity, so a link to a
        # claim that has been renamed or removed fails the build too.
        known |= {
            f"#/kb/{kb['id']}/claims/{quote(claim['id'], safe='')}"
            for claim in kb["claims"]
        }
        known |= {
            f"#/kb/{kb['id']}/sources/{quote(source['id'], safe='')}"
            for source in kb["sources"]
        }
        known |= {
            f"#/kb/{kb['id']}/topics/{quote(topic['id'], safe='')}"
            for topic in kb["topics"]
        }
    unknown = sorted(route for route in routes if route not in known)
    if unknown:
        raise BuildError(f"judge report links to unknown viewer routes: {unknown}")

    data["report"] = {
        "title": str(block.get("title") or title or "The report"),
        "summary": str(block.get("summary") or ""),
        "path": _relative(path, root),
        "blocks": blocks,
    }


def _dedupe_source_texts(data: dict[str, Any]) -> None:
    """Embed each distinct source text once, keyed by its own content hash.

    Cases legitimately resolve the same source id to different bytes (a fixture
    versus a slice head), so the key is the content — not the id. One arXiv
    paper was previously embedded twice at 219 KB a copy purely because two
    cases cited it. Nothing becomes unreachable: the viewer resolves
    `text_key` against this shared map.
    """
    texts: dict[str, str] = {}
    for case in data["cases"]:
        for bundle in case.get("sources", {}).values():
            text = bundle.pop("text", "")
            if not text:
                bundle["text_key"] = ""
                continue
            key = hashlib.sha256(text.encode()).hexdigest()[:16]
            existing = texts.setdefault(key, text)
            if existing != text:
                raise BuildError(f"source text hash collision on {key}")
            bundle["text_key"] = key
    data["source_texts"] = texts


def build(
    manifest_path: str | Path = PROJECT_ROOT / "demo" / "manifest.json",
    *,
    output_path: str | Path | None = None,
    extra_packets: Iterable[str | Path] = (),
) -> Path:
    manifest_path = Path(manifest_path).resolve()
    root = _demo_root(manifest_path)
    manifest = _read_json(manifest_path)
    if not isinstance(manifest, dict) or manifest.get("schema_version") != DEMO_SCHEMA:
        raise BuildError(f"{manifest_path} must declare schema_version {DEMO_SCHEMA!r}")
    raw_cases = manifest.get("cases")
    if not isinstance(raw_cases, list) or not raw_cases:
        raise BuildError("demo manifest needs at least one case")

    kbs = _load_kbs(root, manifest)
    kb_ids = {kb["id"] for kb in kbs}
    cases = [_build_case(root, manifest, case) for case in raw_cases]
    for case, raw_case in zip(cases, raw_cases):
        case["kb"] = _case_kb(raw_case, kb_ids)
    ids = [case["id"] for case in cases]
    if len(ids) != len(set(ids)):
        raise BuildError("demo case ids must be unique")
    default_case = manifest.get("default_case") or ids[0]
    if default_case not in ids:
        raise BuildError(f"default_case {default_case!r} is not in manifest cases")
    flagship, decisions = _load_flagship(root, manifest, cases, kb_ids)

    data: dict[str, Any] = {
        "schema_version": VIEWER_SCHEMA,
        "mode": "demo",
        "default_case": default_case,
        "kbs": kbs,
        "flagship": flagship,
        "decisions": decisions,
        "issues": {},
        "cases": cases,
        "results": _load_results(root, manifest, cases),
    }
    _add_extra_packets(data, root, extra_packets)
    _load_report(root, manifest, data)
    _dedupe_source_texts(data)

    template = viewer_mod.template_text()
    if template.count(DATA_MARKER) != 1:
        raise BuildError(f"viewer template must contain exactly one {DATA_MARKER}")
    html = template.replace(DATA_MARKER, _safe_json(data))
    destination = (
        Path(output_path).resolve()
        if output_path
        else (root / "dist" / "index.html").resolve()
    )
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(html)
    return destination


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "manifest",
        nargs="?",
        default=str(PROJECT_ROOT / "demo" / "manifest.json"),
        help="demo manifest (default: demo/manifest.json)",
    )
    parser.add_argument("--output", help="output HTML (default: <repo>/dist/index.html)")
    parser.add_argument(
        "--extra-packet",
        action="append",
        default=[],
        metavar="PATH",
        help="validated Packet to add as designed or unbound local data (repeatable)",
    )
    args = parser.parse_args(argv)
    path = build(
        args.manifest, output_path=args.output, extra_packets=args.extra_packet
    )
    print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
