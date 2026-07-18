"""Bake Epistemic PR demo data into one deterministic, file://-safe HTML file.

The committed manifest is deliberately only display glue.  Product data stays
in the validated Packet, DecisionRecord, IssueRecord, and BaselineReview
contracts; this builder embeds those artifacts without inventing a second
epistemic schema.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any, Iterable


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "src"))

from epr.model import LegacyPacketV1, Packet  # noqa: E402
from epr.stages import BaselineReview  # noqa: E402


TEMPLATE = Path(__file__).with_name("shell.html")
DATA_MARKER = "__EPR_VIEWER_DATA__"
DEMO_SCHEMA = "epr.demo.v1"
VIEWER_SCHEMA = "epr.viewer.v1"
EFFORT_ORDER = ("focused", "thorough", "adversarial")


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


def _safe_json(value: Any) -> str:
    """Serialize deterministically and prevent data from ending the script tag."""
    text = json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )
    return (
        text.replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def _viewer_packet(packet: Packet) -> dict[str, Any]:
    """Project bulky audit evidence to hashes/counts for the offline viewer."""
    data = packet.model_dump(mode="json")
    for run in data.get("runs", []):
        run.pop("payload", None)
        run.pop("normalized_output", None)
        run["attempt_traces"] = [{
            "assembled_input_sha256": trace.get("assembled_input_sha256"),
            "raw_output_sha256": trace.get("raw_output_sha256"),
            "normalized_output_sha256": trace.get("normalized_output_sha256"),
            "validation_error_present": trace.get("validation_error") is not None,
        } for trace in run.get("attempt_traces", [])]
    return data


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
        )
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
    for tier in EFFORT_ORDER:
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
    unknown_tiers = sorted(set(packets) - set(EFFORT_ORDER))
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
        "sources": _collect_sources(root, raw_case, packet_entries),
        "entities": _collect_entities(
            root, raw_case, packet_entries, diff, diff_path
        ),
        "tiers": tier_data,
    }


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-") or "run"


def _packet_evidence_class(packet: Packet) -> tuple[str, str]:
    runners = {run.runner for run in packet.runs}
    if runners == {"fake"}:
        return "designed", "Designed FakeRunner example"
    return "local", "Validated local packet"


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
    rows: list[dict[str, Any]] = []
    seen_receipts: set[tuple[str, str]] = set()
    for index, value in enumerate(raw["rows"]):
        if not isinstance(value, dict):
            raise BuildError(f"results row {index} must be an object")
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
    return {**raw, "rows": rows}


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

    cases = [_build_case(root, manifest, case) for case in raw_cases]
    ids = [case["id"] for case in cases]
    if len(ids) != len(set(ids)):
        raise BuildError("demo case ids must be unique")
    default_case = manifest.get("default_case") or ids[0]
    if default_case not in ids:
        raise BuildError(f"default_case {default_case!r} is not in manifest cases")

    data: dict[str, Any] = {
        "schema_version": VIEWER_SCHEMA,
        "default_case": default_case,
        "cases": cases,
        "results": _load_results(root, manifest, cases),
    }
    _add_extra_packets(data, root, extra_packets)

    template = TEMPLATE.read_text()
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
