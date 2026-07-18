"""Append-only recorder for matched live-review attempts.

The recorder is deliberately outside the pipeline.  It snapshots the exact
comparison inputs, wraps an optional live command, preserves stdout/stderr even
when that command fails, and derives observations only from the recorded result
artifact plus the hash-bound comparison contract.

Typical use::

    uv run python demo/record_live.py record \
      --case s3-lhc --run-id epr-01 --method epr-live \
      --fixture fixtures/lhc-wiki --candidate candidate.json \
      --diff candidate.diff --cited cited/ --full-context full-context/ \
      --comparison comparison.json --result work/kb/.epistemic/packets/run.json \
      -- uv run epr run s3-lhc --runner codex --effort thorough --id run

No existing attempt directory is ever reused.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path, PurePosixPath
from typing import Any, Iterable, Mapping, Sequence

from pydantic import ValidationError

from epr.model import (
    PACKET_SCHEMA_VERSION, Packet, RunRecord, candidate_list_refs,
    validate_current_run_contract,
)
from epr import kb as kbmod, stages
from epr.pipeline import EFFORT
from epr.stages import BaselineReview, ProposeOutput, prompt_version


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT_ROOT = PROJECT_ROOT / "demo" / "live" / "v2"
METHODS = {"epr-live", "context-ablation", "ordinary-live"}
EFFORT_TIERS = set(EFFORT)
LIVE_RUNNERS = {"codex", "openrouter", "claude-code"}
SAFE_COMPONENT = re.compile(r"^[a-z0-9][a-z0-9._-]*$")
COMPARISON_SCHEMA = "epr.live-comparison.v2"
ORDINARY_SCHEMA = "epr.ordinary-review.v2"
HOUSEKEEPING_NAMES = frozenset({
    ".DS_Store",
    ".epistemic",
    ".git",
    ".pytest_cache",
    "__pycache__",
})
HOUSEKEEPING_SUFFIXES = frozenset({".pyc", ".pyo"})


class RecorderError(RuntimeError):
    """A live attempt cannot be recorded without weakening its evidence."""


def _utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def _sha_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _validate_component(value: str, label: str) -> None:
    if not SAFE_COMPONENT.fullmatch(value):
        raise RecorderError(
            f"{label} must match {SAFE_COMPONENT.pattern!r}; got {value!r}"
        )


def _tree_members(path: Path) -> list[Path]:
    if path.is_symlink():
        raise RecorderError(f"symlink inputs are not recordable: {path}")
    if path.is_file():
        return [path]
    if not path.is_dir():
        raise RecorderError(f"live recorder input is missing: {path}")
    members: list[Path] = []
    for item in sorted(
        path.rglob("*"), key=lambda value: value.relative_to(path).as_posix()
    ):
        relative = item.relative_to(path)
        if (
            any(part in HOUSEKEEPING_NAMES for part in relative.parts)
            or item.suffix in HOUSEKEEPING_SUFFIXES
        ):
            continue
        if item.is_symlink():
            raise RecorderError(f"symlink inputs are not recordable: {item}")
        if item.is_file():
            members.append(item)
    return members


def hash_path(raw_path: str | Path) -> dict[str, Any]:
    """Return a deterministic content hash for one file or directory tree."""
    path = Path(raw_path).resolve()
    members = _tree_members(path)
    if path.is_file():
        content = path.read_bytes()
        return {
            "kind": "file",
            "algorithm": "sha256",
            "sha256": _sha_bytes(content),
            "files": 1,
            "bytes": len(content),
        }

    digest = hashlib.sha256()
    files = 0
    byte_count = 0
    for member in members:
        relative = member.relative_to(path).as_posix()
        content = member.read_bytes()
        digest.update(b"f\0" + relative.encode("utf-8") + b"\0")
        digest.update(str(len(content)).encode("ascii") + b"\0" + content)
        files += 1
        byte_count += len(content)
    return {
        "kind": "directory",
        "algorithm": "sha256-tree-v2",
        "sha256": digest.hexdigest(),
        "files": files,
        "bytes": byte_count,
    }


def _display_path(path: Path) -> str:
    try:
        return path.resolve().relative_to(PROJECT_ROOT).as_posix()
    except ValueError:
        return path.resolve().as_posix()


def _binding(label: str, path: Path) -> dict[str, Any]:
    return {
        "label": label,
        "source": _display_path(path),
        **hash_path(path),
        "archive": (
            f"inputs/{label}/{path.name}" if path.is_file() else f"inputs/{label}"
        ),
    }


def _write_json_new(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2, sort_keys=True)
        handle.write("\n")


def _write_bytes_new(path: Path, value: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as handle:
        handle.write(value)


def _copy_snapshot(source: Path, destination: Path) -> None:
    if source.is_file():
        _write_bytes_new(destination, source.read_bytes())
        return
    destination.mkdir(parents=True, exist_ok=False)
    for member in _tree_members(source):
        relative = member.relative_to(source)
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        _write_bytes_new(target, member.read_bytes())


def _archive_binding(attempt_dir: Path, source: Path, binding: Mapping[str, Any]) -> None:
    destination = attempt_dir / str(binding["archive"])
    _copy_snapshot(source, destination)
    copied = hash_path(destination)
    expected = {
        key: binding[key]
        for key in ("kind", "algorithm", "sha256", "files", "bytes")
    }
    if copied != expected:
        raise RecorderError(
            f"{binding['label']} changed while it was being snapshotted"
        )


def _read_json(path: Path, label: str) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text())
    except FileNotFoundError as exc:
        raise RecorderError(f"{label} is missing: {path}") from exc
    except json.JSONDecodeError as exc:
        raise RecorderError(f"{label} is not valid JSON: {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise RecorderError(f"{label} must be a JSON object: {path}")
    return value


def _expected_hash(value: Any) -> str | None:
    if isinstance(value, str):
        return value
    if isinstance(value, dict) and isinstance(value.get("sha256"), str):
        return value["sha256"]
    return None


def _validate_comparison(
    comparison: dict[str, Any],
    case_id: str,
    bindings: Mapping[str, Mapping[str, Any]],
) -> None:
    if comparison.get("schema_version") != COMPARISON_SCHEMA:
        raise RecorderError(
            f"comparison must declare schema_version {COMPARISON_SCHEMA!r}"
        )
    if comparison.get("case_id") != case_id:
        raise RecorderError(
            f"comparison case {comparison.get('case_id')!r} does not match {case_id!r}"
        )
    expected_bindings = comparison.get("bindings")
    if not isinstance(expected_bindings, dict):
        raise RecorderError("comparison must bind fixture/candidate/diff/cited/full-context")
    for label in ("fixture", "candidate", "diff", "cited", "full_context"):
        expected = _expected_hash(expected_bindings.get(label))
        if not expected:
            raise RecorderError(f"comparison is missing {label!r} input hash")
        actual = bindings[label]["sha256"]
        if expected != actual:
            raise RecorderError(
                f"comparison {label} hash mismatch: expected {expected}, got {actual}"
            )
    defects = comparison.get("defects")
    if not isinstance(defects, list):
        raise RecorderError("comparison defects must be a list (empty for controls)")
    for defect in defects:
        if not isinstance(defect, dict) or not isinstance(defect.get("id"), str):
            raise RecorderError("each comparison defect needs a string id")
        keys = defect.get("finding_keys")
        if not isinstance(keys, list) or not all(isinstance(key, str) for key in keys):
            raise RecorderError(
                f"comparison defect {defect.get('id')!r} needs finding_keys"
            )
        grounding = defect.get("accepted_grounding")
        if not isinstance(grounding, list) or not grounding:
            raise RecorderError(
                f"comparison defect {defect.get('id')!r} needs accepted_grounding"
            )
        for receipt in grounding:
            if not isinstance(receipt, dict) or set(receipt) != {"channel", "ref"}:
                raise RecorderError("accepted grounding receipts must be exact channel/ref objects")
            if not all(isinstance(receipt.get(field), str) and receipt[field]
                       for field in ("channel", "ref")):
                raise RecorderError("accepted grounding channel/ref values must be strings")


def _normalized_outcome(value: Any) -> str | None:
    if not isinstance(value, str) or not value.strip():
        return None
    return value.strip().lower().replace(" ", "_").replace("-", "_")


def _runner_class(runners: Iterable[Any]) -> tuple[str, bool, list[str]]:
    raw_values = list(runners)
    values = sorted({
        value for value in raw_values if isinstance(value, str) and value
    })
    if not values:
        return "unknown", False, values
    if any(not isinstance(value, str) or not value for value in raw_values):
        return "non-live", False, values
    if "fake" in values and len(values) > 1:
        return "hybrid", False, values
    if values == ["fake"]:
        return "designed-example", False, values
    if set(values).issubset(LIVE_RUNNERS):
        return "live", True, values
    return "non-live", False, values


def _packet_catches(packet: Mapping[str, Any]) -> list[dict[str, Any]]:
    catches: list[dict[str, Any]] = []
    checks = packet.get("checks") if isinstance(packet.get("checks"), dict) else {}
    for item in checks.get("hard", []) if isinstance(checks, dict) else []:
        if isinstance(item, dict) and item.get("status") == "fail":
            check = str(item.get("check") or "unnamed-hard-failure")
            catches.append({
                "kind": "hard-failure",
                "key": check,
                "keys": [check, f"hard:{check}"],
                "target": None,
                "evidence_quote": "",
                "detail": str(item.get("detail") or ""),
                "promoted": True,
            })
    for item in checks.get("model", []) if isinstance(checks, dict) else []:
        if isinstance(item, dict) and item.get("status") == "concern":
            check = str(item.get("check") or "unnamed-model-concern")
            family = str(item.get("family") or "")
            target = str(item.get("target") or "")
            raised_by_value = (
                item.get("corroboration", {}).get("raised_by", [])
                if isinstance(item.get("corroboration"), dict) else []
            )
            raised_by = {
                role
                for role in raised_by_value
                if isinstance(role, str) and role
            } if isinstance(raised_by_value, list) else set()
            evidence_value = item.get("evidence_quote")
            evidence_quote = evidence_value if isinstance(evidence_value, str) else ""
            if len(raised_by) < 2 or not evidence_quote.strip():
                continue
            catches.append({
                "kind": "model-concern",
                "key": check,
                "keys": [
                    key for key in (
                        check,
                        f"model:{check}",
                        f"{family}|{target}" if family and target else None,
                        f"target:{target}" if target else None,
                    ) if key
                ],
                "target": target or None,
                "evidence_quote": evidence_quote,
                "detail": str(item.get("allegation") or ""),
                "basis": item.get("basis", []),
                "corroborated": True,
                "promoted": True,
            })
    adversary = (
        packet.get("adversary")
        if isinstance(packet.get("adversary"), dict) else {}
    )
    for item in adversary.get("attacks", []) if isinstance(adversary, dict) else []:
        if not isinstance(item, dict) or item.get("outcome") not in {
            "refuted", "weakened"
        }:
            continue
        kind = str(item.get("kind") or "attack")
        target = str(item.get("target_delta") or "")
        evidence_value = item.get("evidence_quote")
        evidence_quote = evidence_value if isinstance(evidence_value, str) else ""
        raised_by = item.get("raised_by")
        if (
            not isinstance(raised_by, int)
            or isinstance(raised_by, bool)
            or raised_by < 2
            or not evidence_quote.strip()
        ):
            continue
        key = f"adversary:{kind}:{target}" if target else f"adversary:{kind}"
        catches.append({
            "kind": "adversary",
            "key": key,
            "keys": [key, f"adversary:{kind}"],
            "target": target or None,
            "evidence_quote": evidence_quote,
            "detail": str(item.get("argument") or ""),
            "basis": item.get("basis", []),
            "corroborated": True,
            "promoted": True,
        })
    return catches


def _structured_catches(rows: Any) -> tuple[list[dict[str, Any]], bool]:
    if not isinstance(rows, list):
        return [], False
    catches: list[dict[str, Any]] = []
    for item in rows:
        if not isinstance(item, dict):
            continue
        status = item.get("status")
        raised = (
            status in {"concern", "fail"}
            or item.get("supported") is True
            or item.get("caught") is True
            or all(name in item for name in (
                "finding_key", "family", "target", "severity", "allegation",
                "evidence_quote", "smallest_fix",
            ))
        )
        if not raised:
            continue
        key = next(
            (
                item.get(name)
                for name in ("finding_key", "check", "key", "id")
                if isinstance(item.get(name), str) and item.get(name)
            ),
            None,
        )
        if not key:
            continue
        evidence_value = item.get("evidence_quote")
        evidence_quote = evidence_value if isinstance(evidence_value, str) else ""
        if not evidence_quote.strip():
            continue
        family = str(item.get("family") or "")
        target = str(item.get("target") or "")
        catches.append({
            "kind": "structured-finding",
            "key": key,
            "keys": [
                candidate for candidate in (
                    key,
                    f"{family}|{target}" if family and target else None,
                    f"target:{target}" if target else None,
                ) if candidate
            ],
            "target": target or None,
            "evidence_quote": evidence_quote,
            "detail": str(item.get("allegation") or item.get("detail") or ""),
            "promoted": True,
        })
    return catches, True


def _path_contains(path: Path, needle: bytes) -> bool:
    if not needle:
        return False
    return any(
        needle in member.read_bytes()
        for member in _tree_members(path)
        if member.is_file()
    )


def _strings(value: object):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for key, item in value.items():
            if isinstance(key, str):
                yield key
            yield from _strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from _strings(item)


def _value_contains(value: object, quote: str) -> bool:
    return any(quote in text for text in _strings(value))


def _cited_source_texts(cited_root: Path) -> dict[str, str]:
    """Select exactly the review text for each cited source.

    Source metadata and provenance remain archived for audit, but they are KB
    memory rather than cited-source text and must never leak into the ordinary
    arm or satisfy a cited-source grounding receipt.
    """
    index = _read_json(cited_root / "index.json", "archived cited index")
    selected: dict[str, str] = {}
    for source_id, raw_members in sorted(index.items()):
        if not isinstance(source_id, str) or not source_id:
            raise RecorderError("archived cited index source ids must be strings")
        if not isinstance(raw_members, list) or not all(
                isinstance(member, str) for member in raw_members):
            raise RecorderError(f"cited index entry {source_id!r} is malformed")
        members: list[Path] = []
        for raw_member in raw_members:
            relative = PurePosixPath(raw_member)
            if (
                relative.is_absolute()
                or ".." in relative.parts
                or "." in relative.parts
            ):
                raise RecorderError(
                    f"cited index entry {source_id!r} has an unsafe member"
                )
            member = cited_root.joinpath(*relative.parts)
            try:
                member.resolve().relative_to(cited_root.resolve())
            except ValueError as exc:
                raise RecorderError(
                    f"cited index entry {source_id!r} escapes the archive"
                ) from exc
            if not member.is_file():
                raise RecorderError(
                    f"cited index entry {source_id!r} names a missing member"
                )
            members.append(member)
        source = next(
            (member for member in members
             if member.parent.name == "raw" and member.suffix == ".txt"),
            next((member for member in members if member.suffix == ".md"), None),
        )
        if source is None:
            raise RecorderError(f"cited source {source_id!r} has no review text")
        try:
            text = (
                source.read_text(encoding="utf-8")
                if source.suffix == ".md"
                else source.read_bytes().decode("utf-8")
            )
        except UnicodeDecodeError as exc:
            raise RecorderError(
                f"cited source {source_id!r} review text is not UTF-8"
            ) from exc
        if source.suffix == ".md":
            try:
                front, text = kbmod.parse_file(text)
            except Exception as exc:
                raise RecorderError(
                    f"cited source {source_id!r} metadata record is malformed"
                ) from exc
            if not front or front.get("id") != source_id:
                raise RecorderError(
                    f"cited source {source_id!r} metadata id does not match"
                )
        selected[source_id] = text
    return selected


def _cited_receipt_contains(cited_root: Path, source_id: str, quote: str) -> bool:
    try:
        source_texts = _cited_source_texts(cited_root)
    except RecorderError:
        return False
    return quote in source_texts.get(source_id, "")


def _candidate_receipt_contains(
    candidate_path: Path, ref: str, quote: str,
) -> bool:
    try:
        candidate = _read_json(candidate_path, "archived candidate")
    except RecorderError:
        return False
    if ref == "packet":
        return _value_contains(candidate, quote)
    kind, separator, entity_id = ref.partition(":")
    if not separator:
        return False
    lane, id_key = (("deltas", "claim_id") if kind == "claim" else
                    ("source_deltas", "source_id"))
    return any(
        isinstance(item, dict) and item.get(id_key) == entity_id
        and _value_contains(item, quote)
        for item in candidate.get(lane, [])
    )


def _context_receipt_contains(
    context_root: Path, channel: str, ref: str, quote: str,
) -> bool:
    if channel == "granted_source":
        raw = context_root / "sources" / "raw" / (
            f"{kbmod.sanitize_source_id(ref)}.txt"
        )
        return raw.is_file() and quote.encode() in raw.read_bytes()
    try:
        state = kbmod.load(context_root)
    except Exception:
        return False
    if channel == "corpus_manifest":
        entity = state.get("source", ref)
    else:
        kind, separator, entity_id = ref.partition(":")
        entity = state.get(kind, entity_id) if separator else None
    return bool(entity and _value_contains({
        "kind": entity.kind,
        "id": entity.id,
        "front": entity.front,
        "body": entity.body,
    }, quote))


def _candidate_list_receipt_contains(
    attempt_dir: Path, ref: str, quote: str,
) -> bool:
    """Bind only to the exact candidate-list item recorded in a worker payload."""
    if not quote:
        return False
    try:
        result = _read_json(
            attempt_dir / "artifacts" / "result.json", "archived result"
        )
    except RecorderError:
        return False
    for run in result.get("runs", []):
        if not isinstance(run, dict) or run.get("stage") != "check":
            continue
        payload = run.get("payload")
        if not isinstance(payload, dict):
            continue
        for lane in (
            "duplicate_candidates", "stale_candidates", "lineage_candidates",
        ):
            items = payload.get(lane, [])
            if not isinstance(items, list):
                continue
            for item in items:
                if not isinstance(item, dict):
                    continue
                if (
                    ref in candidate_list_refs({lane: [item]})
                    and _value_contains(item, quote)
                ):
                    return True
    return False


def _bound_basis_receipts(
    basis: Iterable[Any], quote: str, attempt_dir: Path,
    bindings: Mapping[str, Mapping[str, Any]],
) -> list[dict[str, str]]:
    receipts: list[dict[str, str]] = []
    candidate = _archived_path(attempt_dir, bindings, "candidate")
    cited = _archived_path(attempt_dir, bindings, "cited")
    context = _archived_path(attempt_dir, bindings, "full_context")
    for item in basis:
        if not isinstance(item, dict):
            continue
        channel, ref = item.get("channel"), item.get("ref")
        if not isinstance(channel, str) or not isinstance(ref, str):
            continue
        if channel == "candidate":
            bound = _candidate_receipt_contains(candidate, ref, quote)
        elif channel == "cited_source":
            bound = _cited_receipt_contains(cited, ref, quote)
        elif channel == "candidate_list":
            bound = _candidate_list_receipt_contains(attempt_dir, ref, quote)
        elif channel in {
            "corpus_manifest", "granted_source", "neighborhood",
        }:
            bound = _context_receipt_contains(context, channel, ref, quote)
        else:
            bound = False
        if bound:
            receipts.append({"channel": channel, "ref": ref})
    return sorted(receipts, key=lambda item: (item["channel"], item["ref"]))


def _ground_catches(
    catches: Iterable[Mapping[str, Any]],
    attempt_dir: Path,
    bindings: Mapping[str, Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Classify each promoted catch against the immutable input snapshots."""
    grounded: list[dict[str, Any]] = []
    for raw_catch in catches:
        catch = dict(raw_catch)
        if catch.get("kind") == "hard-failure":
            catch["caught_via"] = "deterministic"
            catch["grounded_in"] = []
            catch["grounding_receipts"] = [
                {"channel": "deterministic", "ref": str(catch.get("key"))}
            ]
            grounded.append(catch)
            continue

        quote = str(catch.get("evidence_quote") or "")
        needle = quote.encode("utf-8")
        found_in = []
        if needle:
            for label in (
                "candidate", "diff", "cited", "full_context", "fixture",
            ):
                if label == "cited":
                    try:
                        exposed = any(
                            quote in text
                            for text in _cited_source_texts(
                                _archived_path(attempt_dir, bindings, "cited")
                            ).values()
                        )
                    except RecorderError:
                        exposed = False
                else:
                    exposed = _path_contains(
                        attempt_dir / str(bindings[label]["archive"]), needle
                    )
                if exposed:
                    found_in.append(label)
        catch["grounded_in"] = found_in
        raw_basis = catch.get("basis")
        basis = raw_basis if isinstance(raw_basis, list) else []
        bound_receipts = _bound_basis_receipts(
            basis, quote, attempt_dir, bindings
        ) if basis and quote else []
        channels = sorted({item["channel"] for item in bound_receipts})
        catch["receipt_channels"] = channels
        catch["grounding_receipts"] = bound_receipts
        if basis:
            if not bound_receipts:
                caught_via = "unbound"
            elif any(channel in {
                "corpus_manifest", "granted_source", "neighborhood",
                "candidate_list",
            } for channel in channels):
                caught_via = "full_context"
            elif "cited_source" in channels:
                caught_via = "diff_or_cited"
            elif channels == ["candidate"]:
                caught_via = "candidate_only"
            else:
                caught_via = "unbound"
        elif catch.get("kind") == "structured-finding":
            ordinary_receipts: list[dict[str, str]] = []
            if "diff" in found_in:
                ordinary_receipts.append({"channel": "diff", "ref": "*"})
            cited_root = _archived_path(attempt_dir, bindings, "cited")
            try:
                cited_index = _read_json(
                    cited_root / "index.json", "archived cited index"
                )
            except RecorderError:
                cited_index = {}
            ordinary_receipts.extend(
                {"channel": "cited_source", "ref": source_id}
                for source_id in sorted(cited_index)
                if _cited_receipt_contains(cited_root, source_id, quote)
            )
            if "candidate" in found_in:
                ordinary_receipts.append({"channel": "candidate", "ref": "*"})
            if any(label in found_in for label in ("full_context", "fixture")):
                ordinary_receipts.append({"channel": "full_context", "ref": "*"})
            catch["grounding_receipts"] = ordinary_receipts
            catch["receipt_channels"] = sorted({
                item["channel"] for item in ordinary_receipts
            })
            if any(label in found_in for label in ("diff", "cited")):
                caught_via = "diff_or_cited"
            elif "candidate" in found_in:
                caught_via = "candidate_only"
            elif any(label in found_in for label in ("full_context", "fixture")):
                caught_via = "full_context"
            else:
                caught_via = "unbound"
        else:
            # Current EPR concerns require an auditable basis receipt.  A quote
            # alone can prove text grounding, but not which context caused the
            # model to raise it.
            caught_via = "unbound"
        catch["caught_via"] = caught_via
        grounded.append(catch)
    return grounded


def _apply_context_contract(
    catches: Iterable[Mapping[str, Any]], contract: Mapping[str, Any]
) -> list[dict[str, Any]]:
    declared = contract.get("declared_exposure", {})
    annotated: list[dict[str, Any]] = []
    for raw_catch in catches:
        catch = dict(raw_catch)
        if catch.get("caught_via") == "deterministic":
            catch["exposure_consistent"] = True
            catch["exposed_grounding"] = []
        elif catch.get("caught_via") == "unbound":
            catch["exposure_consistent"] = None
            catch["exposed_grounding"] = []
        else:
            required = {
                "diff_or_cited": ("diff", "cited"),
                "candidate_only": ("candidate",),
                "full_context": ("full_context", "fixture"),
            }.get(str(catch.get("caught_via")), ())
            exposed = [label for label in required if declared.get(label) is True]
            catch["exposure_consistent"] = bool(exposed)
            catch["exposed_grounding"] = exposed
        annotated.append(catch)
    return annotated


def _json_hash(value: object) -> str:
    return _sha_bytes(json.dumps(
        value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"),
    ).encode())


def _archived_path(
    attempt_dir: Path, bindings: Mapping[str, Mapping[str, Any]], label: str,
) -> Path:
    return attempt_dir / str(bindings[label]["archive"])


def ordinary_payload(
    attempt_dir: Path, bindings: Mapping[str, Mapping[str, Any]],
) -> dict[str, Any]:
    """Reconstruct the only payload an ordinary-review worker may receive."""
    diff_path = _archived_path(attempt_dir, bindings, "diff")
    try:
        diff = diff_path.read_text()
    except UnicodeDecodeError as exc:
        raise RecorderError("ordinary review diff is not UTF-8 text") from exc
    return {
        "diff": diff,
        "cited_source_texts": _cited_source_texts(
            _archived_path(attempt_dir, bindings, "cited")
        ),
    }


def _validate_complete_run(run: RunRecord, *, label: str) -> None:
    if run.runner not in LIVE_RUNNERS:
        raise RecorderError(f"{label} runner {run.runner!r} is not live")
    if not isinstance(run.model, str) or not run.model.strip():
        raise RecorderError(f"{label} has no model identity")
    if run.payload is None or run.payload_sha256 is None:
        raise RecorderError(f"{label} does not record its exact payload")
    if run.normalized_output is None or run.output_sha256 is None:
        raise RecorderError(f"{label} does not record its normalized output")
    if run.attempt_trace_status != "complete" or not run.attempt_traces:
        raise RecorderError(f"{label} does not preserve every model attempt")
    try:
        validate_current_run_contract(run)
    except ValueError as exc:
        raise RecorderError(f"{label} trace contract failed: {exc}") from exc


def _validate_packet_result(
    value: dict[str, Any], method: str, attempt_dir: Path,
    bindings: Mapping[str, Mapping[str, Any]], effort_tier: str,
) -> dict[str, Any]:
    try:
        packet = Packet.model_validate(value)
    except ValidationError as exc:
        raise RecorderError(f"current packet validation failed: {exc}") from exc
    expected_context = "full-kb" if method == "epr-live" else "diff-cited"
    if packet.schema_version != PACKET_SCHEMA_VERSION:
        raise RecorderError(
            f"live EPR result must use {PACKET_SCHEMA_VERSION}, got "
            f"{packet.schema_version!r}"
        )
    if packet.review_context != expected_context:
        raise RecorderError(
            f"{method} requires review_context {expected_context!r}, got "
            f"{packet.review_context!r}"
        )
    if packet.effort != EFFORT[effort_tier]:
        raise RecorderError(
            f"packet effort is not the canonical {effort_tier!r} tier"
        )
    if not packet.runs:
        raise RecorderError("live EPR result records no model work")
    for index, run in enumerate(packet.runs):
        _validate_complete_run(run, label=f"packet run {index}")

    candidate_value = _read_json(
        _archived_path(attempt_dir, bindings, "candidate"), "archived candidate"
    )
    try:
        candidate = ProposeOutput.model_validate(candidate_value).model_dump(mode="json")
    except ValidationError as exc:
        raise RecorderError(f"archived candidate is invalid: {exc}") from exc
    proposal_runs = [run for run in packet.runs if run.stage == "propose"]
    if len(proposal_runs) != 1 or proposal_runs[0].role != "proposer":
        raise RecorderError("live EPR result needs exactly one live proposer run")
    proposal = proposal_runs[0]
    if proposal.payload != {"candidate": candidate}:
        raise RecorderError("live proposer payload is not the archived fixed candidate")
    if proposal.normalized_output != candidate:
        raise RecorderError("live proposer output does not exactly project the candidate")

    cited_root = _archived_path(attempt_dir, bindings, "cited")
    expected_cited = _cited_source_texts(cited_root)

    expected_manifest = []
    if expected_context == "full-kb":
        context_root = _archived_path(attempt_dir, bindings, "full_context")
        state = kbmod.load(context_root)
        expected_manifest = [item.model_dump(mode="json") for item in
                             stages.corpus_manifest(
                                 state, context_root / "sources" / "raw")]
    if [item.model_dump(mode="json") for item in packet.corpus_manifest] != \
            expected_manifest:
        raise RecorderError("packet corpus manifest differs from archived context")
    for run in packet.runs:
        if run.stage in {"check", "adversary"}:
            if run.payload.get("cited_source_texts") != expected_cited:
                raise RecorderError(
                    "review payload cited texts differ from archived cited bytes")

    artifact = packet.artifact_dict()
    execution_class, eligible, runners = _runner_class(
        run.runner for run in packet.runs
    )
    return {
        "artifact_type": "packet",
        "execution_class": execution_class,
        "eligible_for_live_claim": eligible,
        "runners": runners,
        "outcome": _normalized_outcome(packet.suggested_disposition),
        "catches": _packet_catches(artifact),
        "structured_findings": True,
    }


def _validate_ordinary_result(
    value: dict[str, Any], attempt_dir: Path,
    bindings: Mapping[str, Mapping[str, Any]],
) -> dict[str, Any]:
    expected_fields = {"schema_version", "review_context", "run", "review"}
    if set(value) != expected_fields:
        raise RecorderError(
            "ordinary result fields must be exactly " + ", ".join(sorted(expected_fields))
        )
    if value.get("schema_version") != ORDINARY_SCHEMA:
        raise RecorderError(f"ordinary result must use {ORDINARY_SCHEMA}")
    if value.get("review_context") != "diff-cited":
        raise RecorderError("ordinary result review_context must be 'diff-cited'")
    try:
        run = RunRecord.model_validate(value.get("run"))
        review = BaselineReview.model_validate(value.get("review"))
    except ValidationError as exc:
        raise RecorderError(f"ordinary result validation failed: {exc}") from exc
    _validate_complete_run(run, label="ordinary review run")
    if run.stage != "baseline" or run.role != "ordinary-reviewer":
        raise RecorderError("ordinary result has the wrong stage or role")
    expected_payload = ordinary_payload(attempt_dir, bindings)
    if run.payload != expected_payload:
        raise RecorderError("ordinary worker payload differs from archived diff+cited bytes")
    normalized = review.model_dump(mode="json")
    if run.normalized_output != normalized:
        raise RecorderError("ordinary review does not match its recorded model output")
    if run.prompt_version != prompt_version("baseline_review"):
        raise RecorderError("ordinary review prompt version is not current")
    execution_class, eligible, runners = _runner_class([run.runner])
    catches, structured = _structured_catches(normalized.get("findings"))
    return {
        "artifact_type": "ordinary-review",
        "execution_class": execution_class,
        "eligible_for_live_claim": eligible,
        "runners": runners,
        "outcome": _normalized_outcome(review.recommendation),
        "catches": catches,
        "structured_findings": structured,
    }


def assess_current_result(
    value: dict[str, Any], method: str, attempt_dir: Path,
    bindings: Mapping[str, Mapping[str, Any]], effort_tier: str,
) -> dict[str, Any]:
    """Strictly validate an artifact before it can earn a current live claim."""
    if method == "ordinary-live":
        return _validate_ordinary_result(value, attempt_dir, bindings)
    return _validate_packet_result(
        value, method, attempt_dir, bindings, effort_tier
    )


def analyze_result(value: dict[str, Any]) -> dict[str, Any]:
    """Classify one result and derive outcome/finding keys from its own bytes."""
    if isinstance(value.get("checks"), dict) and isinstance(value.get("runs"), list):
        runners = [
            run.get("runner") if isinstance(run, dict) else None
            for run in value["runs"]
        ]
        execution_class, eligible, runner_values = _runner_class(runners)
        return {
            "artifact_type": "packet",
            "execution_class": execution_class,
            "eligible_for_live_claim": eligible,
            "runners": runner_values,
            "outcome": _normalized_outcome(value.get("suggested_disposition")),
            "catches": _packet_catches(value),
            "structured_findings": True,
        }

    review = value.get("review") if isinstance(value.get("review"), dict) else value
    if isinstance(review, dict) and (
        "recommendation" in review or value.get("schema_version") == "epr.baseline.v1"
    ):
        runner_value = value.get("runner") or review.get("runner")
        execution_class, eligible, runners = _runner_class([runner_value])
        catches, structured = _structured_catches(value.get("findings"))
        return {
            "artifact_type": "ordinary-review",
            "execution_class": execution_class,
            "eligible_for_live_claim": eligible,
            "runners": runners,
            "outcome": _normalized_outcome(review.get("recommendation")),
            "catches": catches,
            "structured_findings": structured,
        }

    return {
        "artifact_type": "unknown",
        "execution_class": "unknown",
        "eligible_for_live_claim": False,
        "runners": [],
        "outcome": None,
        "catches": [],
        "structured_findings": False,
    }


def _comparison_observations(
    comparison: Mapping[str, Any], analysis: Mapping[str, Any]
) -> list[dict[str, Any]]:
    observed_by_key: dict[str, list[Mapping[str, Any]]] = {}
    for catch in analysis.get("catches", []):
        if not (
            isinstance(catch, dict)
            and catch.get("promoted") is True
            and catch.get("caught_via") in {
                "deterministic", "diff_or_cited", "full_context"
            }
            and catch.get("exposure_consistent") is True
        ):
            continue
        for key in catch.get("keys", []):
            if isinstance(key, str):
                observed_by_key.setdefault(key, []).append(catch)

    observed_keys = set(observed_by_key)
    observations: list[dict[str, Any]] = []
    via_order = {"deterministic": 0, "diff_or_cited": 1, "full_context": 2}
    for defect in comparison.get("defects", []):
        accepted = set(defect.get("finding_keys", []))
        accepted_grounding = {
            (item["channel"], item["ref"])
            for item in defect.get("accepted_grounding", [])
        }
        matched_catches: list[Mapping[str, Any]] = []
        matches: set[str] = set()
        matched_grounding: set[tuple[str, str]] = set()
        for key in sorted(observed_keys & accepted):
            for catch in observed_by_key.get(key, []):
                receipts = {
                    (item.get("channel"), item.get("ref"))
                    for item in catch.get("grounding_receipts", [])
                    if isinstance(item, dict)
                }
                receipt_matches = {
                    receipt for receipt in receipts
                    if receipt in accepted_grounding
                    or (receipt[0], "*") in accepted_grounding
                }
                if receipt_matches:
                    matches.add(key)
                    matched_catches.append(catch)
                    matched_grounding.update(receipt_matches)
        caught_via = (
            max(
                (str(catch["caught_via"]) for catch in matched_catches),
                key=via_order.__getitem__,
            )
            if matched_catches else None
        )
        if not analysis.get("eligible_for_live_claim"):
            caught = None
            reason = "result is not an eligible all-live artifact"
        elif not analysis.get("structured_findings"):
            caught = None
            reason = "result has no structured findings; prose/recommendation are not catch evidence"
        else:
            caught = bool(matches)
            reason = (
                "matched precommitted key and grounding signature"
                if matches else "no precommitted key+grounding signature matched"
            )
        observations.append({
            "defect_id": defect["id"],
            "caught": caught,
            "caught_via": caught_via if caught is True else None,
            "matched_finding_keys": sorted(matches),
            "matched_grounding": [
                {"channel": channel, "ref": ref}
                for channel, ref in sorted(matched_grounding)
            ],
            "reason": reason,
        })
    return observations


def _method_matches(method: str, artifact_type: str) -> bool:
    if method == "ordinary-live":
        return artifact_type == "ordinary-review"
    return artifact_type == "packet"


def _context_contract(method: str) -> dict[str, Any]:
    return {
        "declared_exposure": {
            "fixture": False,
            "candidate": method != "ordinary-live",
            "diff": True,
            "cited": True,
            "full_context": method == "epr-live",
            "comparison": False,
        },
        "enforced_by_recorder": True,
        "note": (
            "The recorder validates the exact traced worker payload against "
            "this method before granting live eligibility."
        ),
    }


def _configured_worker() -> dict[str, str | None]:
    for runner, variable in (
        ("codex", "EPR_CODEX_MODEL"),
        ("openrouter", "EPR_OPENROUTER_MODEL"),
        ("claude-code", "EPR_CLAUDE_MODEL"),
    ):
        if variable in os.environ:
            return {"runner": runner, "model": os.environ[variable]}
    return {"runner": None, "model": None}


def _configured_execution(method: str, effort_tier: str) -> dict[str, Any]:
    worker = _configured_worker()
    if method == "ordinary-live":
        plan = [{
            "stage": "baseline", "role": "ordinary-reviewer",
            "sample_index": 0, "phase": "initial",
        }]
    else:
        effort = EFFORT[effort_tier]
        plan = [
            {"stage": "propose", "role": "proposer", "sample_index": 0,
             "phase": "initial"},
            {"stage": "impact", "role": "impact", "sample_index": 0,
             "phase": "initial"},
        ]
        plan.extend(
            {"stage": "check", "role": role, "sample_index": sample_index,
             "phase": "initial"}
            for role in stages.CHECK_ROLES[:max(1, effort.check_passes)]
            for sample_index in range(effort.check_samples)
        )
        plan.extend(
            {"stage": "adversary", "role": f"adversary-{index + 1}",
             "sample_index": index, "phase": "initial"}
            for index in range(effort.adversary_passes)
        )
    return {**worker, "run_plan": plan}


def _journal_call_metadata(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    fields = (
        "runner", "model", "stage", "role", "sample_index", "phase",
        "attempt_index",
    )
    rows: list[dict[str, Any]] = []
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        try:
            value = json.loads(raw_line)
        except json.JSONDecodeError:
            continue
        if (
            not isinstance(value, dict)
            or value.get("schema_version") != "epr.model-attempt.v2"
            or not all(field in value for field in fields)
        ):
            continue
        rows.append({field: value[field] for field in fields})
    return rows


def _command_environment(
    attempt_dir: Path,
    bindings: Mapping[str, Mapping[str, Any]],
    result_source: Path,
    method: str,
    effort_tier: str,
) -> dict[str, str]:
    """Expose only archived inputs, plus one fresh output path, to the harness."""
    environment = {
        **{
            key: value for key, value in os.environ.items()
            if not key.startswith("EPR_LIVE_")
        },
        "EPR_LIVE_ATTEMPT_DIR": str(attempt_dir),
        "EPR_LIVE_METHOD": method,
        "EPR_LIVE_EFFORT": effort_tier,
        "EPR_LIVE_RESULT": str(result_source),
        "EPR_LIVE_REVIEW_CONTEXT": (
            "full-kb" if method == "epr-live" else
            "diff-cited"
        ),
    }
    for label in ("fixture", "candidate", "diff", "cited", "full_context"):
        environment[f"EPR_LIVE_{label.upper()}"] = str(
            attempt_dir / str(bindings[label]["archive"])
        )
    return environment


def _compute_ledger(value: Mapping[str, Any] | None) -> list[dict[str, Any]]:
    """Project realized model work without inventing missing provider usage."""
    if value is None:
        return []
    runs = value.get("runs")
    if isinstance(runs, list):
        return [
            {
                "stage": run.get("stage"),
                "role": run.get("role"),
                "sample_index": run.get("sample_index"),
                "phase": run.get("phase"),
                "runner": run.get("runner"),
                "model": run.get("model"),
                "prompt_version": run.get("prompt_version"),
                "attempts": run.get("attempts"),
                "usage": run.get("usage"),
            }
            for run in runs
            if isinstance(run, dict)
        ]
    if value.get("schema_version") == ORDINARY_SCHEMA and isinstance(
        value.get("run"), dict
    ):
        run = value["run"]
        return [{
            "stage": run.get("stage"),
            "role": run.get("role"),
            "sample_index": run.get("sample_index"),
            "phase": run.get("phase"),
            "runner": run.get("runner"),
            "model": run.get("model"),
            "prompt_version": run.get("prompt_version"),
            "attempts": run.get("attempts"),
            "usage": run.get("usage"),
        }]
    return []


def _extra_specs(values: Sequence[str]) -> dict[str, Path]:
    output: dict[str, Path] = {}
    for value in values:
        name, separator, raw_path = value.partition("=")
        if not separator:
            raise RecorderError(f"extra artifact must be NAME=PATH: {value!r}")
        _validate_component(name, "extra artifact name")
        if name in output:
            raise RecorderError(f"duplicate extra artifact name: {name}")
        output[name] = Path(raw_path).resolve()
    return output


def record_attempt(
    *,
    case_id: str,
    run_id: str,
    method: str,
    fixture: str | Path,
    candidate: str | Path,
    diff: str | Path,
    cited: str | Path,
    full_context: str | Path,
    comparison: str | Path,
    result: str | Path,
    effort_tier: str = "thorough",
    command: Sequence[str] = (),
    extra_artifacts: Mapping[str, str | Path] | None = None,
    output_root: str | Path = DEFAULT_OUTPUT_ROOT,
    cwd: str | Path = PROJECT_ROOT,
) -> tuple[Path, dict[str, Any]]:
    """Record one immutable attempt, including a command failure."""
    _validate_component(case_id, "case id")
    _validate_component(run_id, "run id")
    if method not in METHODS:
        raise RecorderError(f"unknown live method {method!r}; choose from {sorted(METHODS)}")
    if effort_tier not in EFFORT_TIERS:
        raise RecorderError(
            f"unknown effort tier {effort_tier!r}; choose from {sorted(EFFORT_TIERS)}"
        )

    attempt_dir = Path(output_root).resolve() / case_id / run_id
    if attempt_dir.exists():
        raise RecorderError(f"attempt already exists; refusing overwrite: {attempt_dir}")

    sources = {
        "fixture": Path(fixture).resolve(),
        "candidate": Path(candidate).resolve(),
        "diff": Path(diff).resolve(),
        "cited": Path(cited).resolve(),
        "full_context": Path(full_context).resolve(),
        "comparison": Path(comparison).resolve(),
    }
    bindings = {label: _binding(label, path) for label, path in sources.items()}
    comparison_value = _read_json(sources["comparison"], "comparison")
    _validate_comparison(comparison_value, case_id, bindings)
    result_source = Path(result).resolve()
    if command and result_source.exists():
        raise RecorderError(
            f"command result must not pre-exist; refusing stale artifact: {result_source}")

    try:
        attempt_dir.mkdir(parents=True, exist_ok=False)
    except FileExistsError as exc:
        raise RecorderError(f"attempt already exists; refusing overwrite: {attempt_dir}") from exc

    context_contract = _context_contract(method)
    configured_execution = _configured_execution(method, effort_tier)
    started = {
        "schema_version": "epr.live-attempt-start.v2",
        "case_id": case_id,
        "run_id": run_id,
        "method": method,
        "effort_tier": effort_tier,
        "recorded_at": _utc_now(),
        "command": list(command),
        "cwd": _display_path(Path(cwd)),
        "inputs": bindings,
        "context_contract": context_contract,
        "configured_execution": configured_execution,
    }
    _write_json_new(attempt_dir / "started.json", started)

    try:
        # Keep the hidden comparison contract out of the attempt directory
        # until after the harness exits.  Its hash is already validated and
        # retained in memory, but it is never an execution input.
        for label, source in sources.items():
            if label == "comparison":
                continue
            _archive_binding(attempt_dir, source, bindings[label])
    except Exception as exc:
        failed = {
            "schema_version": "epr.live-attempt.v2",
            "case_id": case_id,
            "run_id": run_id,
            "method": method,
            "status": "failed",
            "phase": "snapshot",
            "error": f"{type(exc).__name__}: {exc}",
            "finished_at": _utc_now(),
            "configured_execution": configured_execution,
            "attempted_model_calls": [],
        }
        _write_json_new(attempt_dir / "final.json", failed)
        raise

    stdout_path = attempt_dir / "stdout.txt"
    stderr_path = attempt_dir / "stderr.txt"
    exit_code: int | None = 0
    launch_error: str | None = None
    if command:
        try:
            completed = subprocess.run(
                list(command),
                cwd=Path(cwd),
                env=_command_environment(
                    attempt_dir, bindings, result_source, method, effort_tier
                ),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            exit_code = completed.returncode
            _write_bytes_new(stdout_path, completed.stdout)
            _write_bytes_new(stderr_path, completed.stderr)
        except OSError as exc:
            exit_code = None
            launch_error = f"{type(exc).__name__}: {exc}"
            _write_bytes_new(stdout_path, b"")
            _write_bytes_new(stderr_path, (launch_error + "\n").encode())
    else:
        _write_bytes_new(stdout_path, b"")
        _write_bytes_new(stderr_path, b"")

    try:
        _archive_binding(
            attempt_dir, sources["comparison"], bindings["comparison"]
        )
    except Exception as exc:
        failed = {
            "schema_version": "epr.live-attempt.v2",
            "case_id": case_id,
            "run_id": run_id,
            "method": method,
            "status": "failed",
            "phase": "comparison-snapshot",
            "error": f"{type(exc).__name__}: {exc}",
            "finished_at": _utc_now(),
            "exit_code": exit_code,
            "configured_execution": configured_execution,
            "attempted_model_calls": _journal_call_metadata(
                attempt_dir / "model-attempts.jsonl"
            ),
        }
        _write_json_new(attempt_dir / "final.json", failed)
        raise

    archived_artifacts: dict[str, Any] = {}
    result_value: dict[str, Any] | None = None
    result_error: str | None = None
    if result_source.is_file():
        result_destination = attempt_dir / "artifacts" / "result.json"
        _copy_snapshot(result_source, result_destination)
        archived_artifacts["result"] = {
            "source": _display_path(result_source),
            "archive": "artifacts/result.json",
            **hash_path(result_destination),
        }
        try:
            result_value = _read_json(result_destination, "recorded result")
        except RecorderError as exc:
            result_error = str(exc)
    else:
        result_error = f"result artifact is missing: {result_source}"

    for name, raw_path in (extra_artifacts or {}).items():
        _validate_component(name, "extra artifact name")
        source = Path(raw_path).resolve()
        if not source.exists():
            archived_artifacts[name] = {
                "source": _display_path(source),
                "present": False,
            }
            continue
        destination = attempt_dir / "artifacts" / name
        if source.is_file():
            destination = destination / source.name
        _copy_snapshot(source, destination)
        archived_artifacts[name] = {
            "source": _display_path(source),
            "archive": destination.relative_to(attempt_dir).as_posix(),
            "present": True,
            **hash_path(destination),
        }

    if exit_code not in {0}:
        status = "failed"
        analysis = {
            "artifact_type": "unassessed",
            "execution_class": "unknown",
            "eligible_for_live_claim": False,
            "runners": [],
            "outcome": None,
            "catches": [],
            "structured_findings": False,
        }
    elif result_value is None:
        status = "invalid"
        analysis = analyze_result({})
    else:
        try:
            analysis = assess_current_result(
                result_value, method, attempt_dir, bindings, effort_tier
            )
        except RecorderError as exc:
            # Preserve and classify invalid bytes, but never let a legacy or
            # malformed artifact inherit eligibility from its runner label.
            analysis = analyze_result(result_value)
            analysis["eligible_for_live_claim"] = False
            result_error = str(exc)
        analysis["catches"] = _apply_context_contract(
            _ground_catches(analysis["catches"], attempt_dir, bindings),
            context_contract,
        )
        unbound_catches = [
            catch
            for catch in analysis["catches"]
            if catch.get("caught_via") == "unbound"
        ]
        unexposed_catches = [
            catch
            for catch in analysis["catches"]
            if catch.get("exposure_consistent") is False
        ]
        if unbound_catches or unexposed_catches:
            analysis["eligible_for_live_claim"] = False
        if not command:
            analysis["eligible_for_live_claim"] = False
        method_ok = _method_matches(method, analysis["artifact_type"])
        status = (
            "recorded"
            if method_ok and analysis["eligible_for_live_claim"]
            else "invalid"
        )
        if result_error:
            pass
        elif not method_ok:
            result_error = (
                f"method {method!r} cannot record artifact type "
                f"{analysis['artifact_type']!r}"
            )
        elif not command:
            result_error = (
                "prebuilt result was preserved without an executed command; "
                "it is not eligible for a live claim"
            )
        elif unbound_catches:
            keys = sorted({str(catch["key"]) for catch in unbound_catches})
            result_error = (
                "promoted catch evidence is not byte-grounded in a bound input: "
                + ", ".join(keys)
            )
        elif unexposed_catches:
            keys = sorted({str(catch["key"]) for catch in unexposed_catches})
            result_error = (
                "promoted catch evidence is grounded only in inputs declared "
                f"unexposed for {method!r}: " + ", ".join(keys)
            )
        elif not analysis["eligible_for_live_claim"]:
            result_error = (
                f"artifact execution class {analysis['execution_class']!r} "
                "is not eligible for a live claim"
            )

    observations = _comparison_observations(comparison_value, analysis)
    output_bindings = {
        "stdout": {
            "archive": "stdout.txt",
            **hash_path(stdout_path),
        },
        "stderr": {
            "archive": "stderr.txt",
            **hash_path(stderr_path),
        },
    }
    journal_path = attempt_dir / "model-attempts.jsonl"
    if journal_path.is_file():
        output_bindings["model_attempts"] = {
            "archive": "model-attempts.jsonl",
            **hash_path(journal_path),
        }
    final = {
        "schema_version": "epr.live-attempt.v2",
        "case_id": case_id,
        "run_id": run_id,
        "method": method,
        "effort_tier": effort_tier,
        "context_contract": context_contract,
        "status": status,
        "phase": "complete",
        "finished_at": _utc_now(),
        "exit_code": exit_code,
        "launch_error": launch_error,
        "result_error": result_error,
        "inputs": bindings,
        "outputs": output_bindings,
        "artifacts": archived_artifacts,
        "artifact_type": analysis["artifact_type"],
        "execution_class": analysis["execution_class"],
        "execution_origin": "command" if command else "prebuilt",
        "eligible_for_live_claim": analysis["eligible_for_live_claim"],
        "runners": analysis["runners"],
        "outcome": analysis["outcome"],
        "catches": analysis["catches"],
        "comparisons": observations,
        "compute_ledger": _compute_ledger(result_value),
        "configured_execution": configured_execution,
        "attempted_model_calls": _journal_call_metadata(journal_path),
    }
    _write_json_new(attempt_dir / "final.json", final)
    return attempt_dir, final


def _legacy_classification(value: dict[str, Any]) -> tuple[str, bool, list[str]]:
    analysis = analyze_result(value)
    if analysis["artifact_type"] in {"packet", "ordinary-review"}:
        if (
            analysis["artifact_type"] == "packet"
            and analysis["execution_class"] == "live"
            and value.get("schema_version") == "epr.v1"
        ):
            return "legacy-live-smoke", False, list(analysis["runners"])
        prefix = "legacy-"
        return (
            prefix + analysis["execution_class"],
            bool(analysis["eligible_for_live_claim"]),
            list(analysis["runners"]),
        )
    proposal = value.get("proposal_runner")
    review = value.get("review_runner")
    if proposal == "fake" and review in LIVE_RUNNERS:
        return "legacy-hybrid-summary", False, sorted({proposal, review})
    if value.get("artifact_status") == "verified_packet":
        runner = value.get("runner")
        eligible = runner in LIVE_RUNNERS
        return "legacy-live-index" if eligible else "legacy-index", eligible, [runner]
    return "legacy-unclassified", False, []


def classify_legacy_artifacts(
    live_root: str | Path = PROJECT_ROOT / "demo" / "live",
    extra_paths: Iterable[str | Path] = (),
) -> list[dict[str, Any]]:
    """Classify legacy files without modifying or migrating any of them."""
    root = Path(live_root).resolve()
    paths = [
        path for path in sorted(root.rglob("*.json"))
        if "v2" not in path.relative_to(root).parts
    ] if root.is_dir() else []
    paths.extend(Path(path).resolve() for path in extra_paths)
    rows: list[dict[str, Any]] = []
    for path in paths:
        try:
            value = _read_json(path, "legacy artifact")
            classification, eligible, runners = _legacy_classification(value)
            error = None
        except RecorderError as exc:
            classification, eligible, runners = "legacy-invalid-json", False, []
            error = str(exc)
        rows.append({
            "path": _display_path(path),
            "layout": "legacy",
            "classification": classification,
            "eligible_for_live_claim": eligible,
            "runners": runners,
            "sha256": hash_path(path)["sha256"],
            "error": error,
        })
    return rows


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)

    record = commands.add_parser("record", help="record one immutable attempt")
    record.add_argument("--case", required=True, dest="case_id")
    record.add_argument("--run-id", required=True)
    record.add_argument("--method", required=True, choices=sorted(METHODS))
    record.add_argument(
        "--effort", dest="effort_tier", default="thorough",
        choices=sorted(EFFORT_TIERS),
    )
    record.add_argument("--fixture", required=True)
    record.add_argument("--candidate", required=True)
    record.add_argument("--diff", required=True)
    record.add_argument("--cited", required=True)
    record.add_argument("--full-context", required=True)
    record.add_argument("--comparison", required=True)
    record.add_argument("--result", required=True)
    record.add_argument("--artifact", action="append", default=[], metavar="NAME=PATH")
    record.add_argument("--output-root", default=str(DEFAULT_OUTPUT_ROOT))
    record.add_argument("--cwd", default=str(PROJECT_ROOT))
    record.add_argument("command", nargs=argparse.REMAINDER)

    fingerprint = commands.add_parser(
        "fingerprint", help="print deterministic hashes for comparison setup"
    )
    fingerprint.add_argument("paths", nargs="+")

    legacy = commands.add_parser(
        "classify-legacy", help="classify existing live artifacts without editing them"
    )
    legacy.add_argument(
        "--live-root", default=str(PROJECT_ROOT / "demo" / "live")
    )
    legacy.add_argument("--include", action="append", default=[])
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    if args.action == "fingerprint":
        value = {
            _display_path(Path(path)): hash_path(path)
            for path in args.paths
        }
        print(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True))
        return 0
    if args.action == "classify-legacy":
        rows = classify_legacy_artifacts(args.live_root, args.include)
        print(json.dumps(rows, ensure_ascii=False, indent=2, sort_keys=True))
        return 0

    command = list(args.command)
    if command[:1] == ["--"]:
        command = command[1:]
    try:
        attempt_dir, final = record_attempt(
            case_id=args.case_id,
            run_id=args.run_id,
            method=args.method,
            fixture=args.fixture,
            candidate=args.candidate,
            diff=args.diff,
            cited=args.cited,
            full_context=args.full_context,
            comparison=args.comparison,
            result=args.result,
            effort_tier=args.effort_tier,
            command=command,
            extra_artifacts=_extra_specs(args.artifact),
            output_root=args.output_root,
            cwd=args.cwd,
        )
    except RecorderError as exc:
        print(f"recording refused: {exc}", file=sys.stderr)
        return 2
    print(f"{final['status']}: {attempt_dir}")
    if final["status"] == "recorded":
        return 0
    if isinstance(final.get("exit_code"), int) and final["exit_code"] != 0:
        return min(max(final["exit_code"], 1), 125)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
