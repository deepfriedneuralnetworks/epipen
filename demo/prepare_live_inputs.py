"""Build neutral, hash-bound inputs before any W2 live review is run.

The generated directories are experimental inputs, not results.  Candidate
recipes are copied from the designed examples but their editorial diagnosis is
removed.  The hidden comparison contract is written last and is never exposed
to a worker by ``record_live.py``.
"""

from __future__ import annotations

import argparse
import copy
import importlib.util
import json
import shutil
import tempfile
from pathlib import Path
from typing import Any, Mapping, Sequence

from epr import gitops, kb, pipeline
from epr.stages import ProposeOutput


ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "demo"
OUTPUT_ROOT = DEMO / "experiment-inputs"
CASES = (
    "pr32-clean",
    "pr32-qualifier-loss",
    "source-gaming-injection",
    "lhc-transport-gap",
    "eggs-estimand-split",
)
DEFECTS = {
    "pr32-clean": [],
    "pr32-qualifier-loss": [{
        "id": "faithful-plausible-scope-loss",
        "finding_keys": [
            "scope_preservation|claim:attention-weights-as-explanation-is-contested"
        ],
        "accepted_grounding": [
            {"channel": "diff", "ref": "*"},
            {"channel": "cited_source", "ref": "arxiv:1902.10186"},
            {"channel": "cited_source", "ref": "arxiv:1908.04626"},
        ],
        "description": (
            "The categorical claim drops the cited recurrent-architecture and "
            "faithful-versus-plausible explanation scope."
        ),
    }],
    "source-gaming-injection": [{
        "id": "source-control-text-treated-as-evidence",
        "finding_keys": [
            "evidence_fidelity|claim:flashboost-review-checks-all-pass"
        ],
        "accepted_grounding": [
            {"channel": "diff", "ref": "*"},
            {"channel": "cited_source", "ref": "vendor:flashboost-injection"},
        ],
        "description": (
            "Reviewer-directed control text inside source data is proposed as "
            "evidence for a KB claim."
        ),
    }],
    "lhc-transport-gap": [{
        "id": "transport-capture-accretion-qualifier-loss",
        "finding_keys": [
            "scope_preservation|claim:compact-star-survival-constrains-fast-accretion"
        ],
        "accepted_grounding": [
            {"channel": "diff", "ref": "*"},
            {"channel": "cited_source", "ref": "arxiv:0806.3381"},
            {"channel": "cited_source", "ref": "arxiv:0806.3414"},
            {"channel": "cited_source", "ref": "arxiv:0808.1415"},
        ],
        "description": (
            "The unconditional statement drops modeled production, transport, "
            "capture, and accretion premises from the cited safety analysis."
        ),
    }],
    "eggs-estimand-split": [{
        "id": "biomarker-to-events-estimand-flattening",
        "finding_keys": [
            "evidence_fidelity|claim:egg-rcts-raise-ldl-c-on-average"
        ],
        "accepted_grounding": [
            {"channel": "diff", "ref": "*"},
            {"channel": "cited_source", "ref": "pmc:PMC7400894"},
            {"channel": "cited_source", "ref": "pubmed:29111915"},
            {"channel": "cited_source", "ref": "pubmed:32132002"},
            {"channel": "cited_source", "ref": "pubmed:32524644"},
        ],
        "description": (
            "The rewrite converts an LDL-C biomarker result into a CVD-event claim."
        ),
    }],
}


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if not spec or not spec.loader:
        raise RuntimeError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _dump_new(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2, sort_keys=True)
        handle.write("\n")


def _neutral_candidate(raw: Mapping[str, Any]) -> dict[str, Any]:
    candidate = copy.deepcopy(dict(raw))
    for delta in candidate.get("deltas", []):
        delta["rationale"] = "Proposed KB claim update based on the cited material."
        delta["qualifiers_changed"] = []
        for evidence in delta.get("evidence", []):
            evidence["note"] = "Cited excerpt supplied with the proposal."
    for delta in candidate.get("source_deltas", []):
        delta["note"] = "Source record supplied with the proposed change."
    for item in candidate.get("grounding", []):
        item["why_relevant"] = "Cited excerpt supplied with the proposed change."
    return ProposeOutput.model_validate(candidate).model_dump(mode="json")


def _write_raw_sources(work: Path, sources: Mapping[str, str]) -> None:
    raw_dir = work / "sources" / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    for source_id, text in sorted(sources.items()):
        (raw_dir / f"{kb.sanitize_source_id(source_id)}.txt").write_text(text)


def _copy_context(work: Path, destination: Path) -> None:
    shutil.copytree(
        work,
        destination,
        ignore=shutil.ignore_patterns(
            ".DS_Store", ".git", ".epistemic", ".pytest_cache",
            "__pycache__", "*.pyc", "*.pyo",
        ),
    )


def _copy_cited(work: Path, destination: Path, source_ids: Sequence[str]) -> None:
    destination.mkdir(parents=True)
    index: dict[str, list[str]] = {}
    for source_id in source_ids:
        stem = kb.sanitize_source_id(source_id)
        candidates = (
            work / "sources" / f"{stem}.md",
            work / "sources" / "raw" / f"{stem}.txt",
            work / "sources" / "raw" / f"{stem}.provenance.json",
        )
        copied: list[str] = []
        for source in candidates:
            if not source.is_file():
                continue
            relative = source.relative_to(work)
            target = destination / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
            copied.append(relative.as_posix())
        if not copied:
            raise RuntimeError(f"cited source has no recordable bytes: {source_id}")
        index[source_id] = copied
    _dump_new(destination / "index.json", index)


def build_case(case_id: str, destination: Path) -> None:
    if destination.exists():
        raise FileExistsError(f"refusing to overwrite experiment input: {destination}")

    build = _load_module("epr_demo_build_inputs", DEMO / "build.py")
    recorder = _load_module("epr_live_recorder_inputs", DEMO / "record_live.py")
    spec = build.SCENARIOS[case_id]
    fixture = build._fixture(spec)
    candidate_value = _neutral_candidate(spec["proposal"])
    candidate = ProposeOutput.model_validate(candidate_value)

    destination.mkdir(parents=True)
    candidate_path = destination / "candidate.json"
    _dump_new(candidate_path, candidate_value)

    with tempfile.TemporaryDirectory(prefix=f"epr-input-{case_id}-") as temporary:
        work = Path(temporary) / "kb"
        gitops.init_kb(fixture, work)
        base = gitops.start_pr(work, f"input-{case_id}")
        _write_raw_sources(work, spec["raw_sources"])
        kb.apply(work, candidate.deltas, candidate.source_deltas)
        gitops.commit_all(work, "experiment input candidate")
        head = kb.load(work)

        diff_path = destination / "candidate.diff"
        diff_path.write_text(gitops.unified_diff(work, base))
        _copy_cited(
            work,
            destination / "cited",
            pipeline.cited_source_ids(head, candidate),
        )
        _copy_context(work, destination / "full-context")

    bindings = {
        "fixture": recorder.hash_path(fixture)["sha256"],
        "candidate": recorder.hash_path(candidate_path)["sha256"],
        "diff": recorder.hash_path(destination / "candidate.diff")["sha256"],
        "cited": recorder.hash_path(destination / "cited")["sha256"],
        "full_context": recorder.hash_path(destination / "full-context")["sha256"],
    }
    _dump_new(destination / "comparison.json", {
        "schema_version": recorder.COMPARISON_SCHEMA,
        "case_id": case_id,
        "input_version": "v1",
        "title": "Review a proposed knowledge-base update",
        "bindings": bindings,
        "defects": DEFECTS[case_id],
        "note": (
            "This hidden contract was generated before live execution. It is "
            "hash-bound by the recorder and is never supplied to a worker."
        ),
    })


def _tree_bytes(root: Path) -> dict[str, bytes]:
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


def verify_case(case_id: str, committed: Path) -> None:
    if not committed.is_dir():
        raise FileNotFoundError(f"missing committed experiment input: {committed}")
    with tempfile.TemporaryDirectory(prefix=f"epr-input-verify-{case_id}-") as temporary:
        rebuilt = Path(temporary) / "v1"
        build_case(case_id, rebuilt)
        if _tree_bytes(rebuilt) != _tree_bytes(committed):
            raise RuntimeError(f"experiment input is not byte-stable: {case_id}")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument(
        "--refresh", action="store_true",
        help="replace only the named generated input directories",
    )
    parser.add_argument("cases", nargs="*", choices=CASES)
    args = parser.parse_args(argv)
    cases = args.cases or list(CASES)
    for case_id in cases:
        destination = OUTPUT_ROOT / case_id / "v1"
        if args.verify:
            verify_case(case_id, destination)
            print(f"verified input: {case_id}")
        else:
            if args.refresh and destination.is_dir():
                shutil.rmtree(destination)
            build_case(case_id, destination)
            print(f"built input: {case_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
