"""Baseline arms for the nine pre-registered challenges.

The nine live challenges already carry a pre-committed would_substantiate /
would_rebut criterion and a committed thorough-tier packet. That makes them a
question set with an answer key, and this script runs the *unstructured* arms
on it: one tool-less model call per challenge, given the whole knowledge base.

The baseline is deliberately advantaged on context. The protocol grants its own
reviewers a bounded scan; here the reviewer gets every claim, source, and topic
in the KB, plus the pinned raw text of the target claim's cited sources. The
honest question is whether the protocol's structure adds anything once context
is free, and the only way to answer it is to stack that axis against ourselves.

Plan and metrics: demo/challenge-arms/preregistration.json, committed first.

Usage::

    uv run python demo/run_challenge_arms.py --arm b-opus
    uv run python demo/run_challenge_arms.py --arm b-codex --only lhc-1,lhc-2
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "src"))

from epr import kb as kb_mod  # noqa: E402
from epr.model import _normalized_match_key  # noqa: E402
from epr.runner import resolve as resolve_runner  # noqa: E402
from epr.stages import BaselineReview, prompt_text, prompt_version  # noqa: E402

ARMS_DIR = PROJECT_ROOT / "demo" / "challenge-arms"
PREREG = ARMS_DIR / "preregistration.json"
KB_RUNS = PROJECT_ROOT / "demo" / "kb-runs"
SCHEMA = "epr.challenge-arm-result.v1"

# One call, whole KB, no protocol. The framing mirrors prompts/baseline_review.md
# — a careful reviewer with an ordinary prompt and the same material — but the
# task here is a challenge to an existing claim rather than a review of a diff.
PROMPT_HEADER = """\
# Baseline: careful off-the-shelf review of a challenge

(This prompt is a comparison arm, not part of the Epistemic PR pipeline.)

Someone has raised a doubt about one claim in a markdown knowledge base. You
are given the challenge, the full knowledge base (every claim, source, and
topic), and the pinned full text of the sources the challenged claim cites.

Decide whether the doubt is substantiated, and say what should change. The
challenger may be wrong: if the knowledge base already handles the concern, or
the evidence does not support the doubt, say so plainly and recommend no
change. Do not agree with the challenge merely because it was raised.

Return a `BaselineReview`: your reasoning as `review_markdown`, a
`recommendation`, and a `findings` list with one entry per concrete concern.
Each finding needs a short stable `finding_key`, the affected target, severity,
allegation, the smallest adequate fix, and an `evidence_quote` copied
byte-for-byte from the knowledge base or source text you were given. If the
challenge is unsubstantiated and nothing else is wrong, return an empty
findings list. Never infer or invent a quote that is absent from the input.

Recommendation, for this arm, means: `merge` = the challenge is substantiated
and the change it implies should be made; `reject` = the challenge is
unsubstantiated and the knowledge base should stand as it is; `request changes`
= something should change, but not what the challenger proposed.
"""


def _json_hash(value: Any) -> str:
    return hashlib.sha256(json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
    ).encode()).hexdigest()


def _prereg() -> dict:
    return json.loads(PREREG.read_text())


def challenge_message(run_id: str) -> str:
    """The exact doubt the protocol was given, from its committed packet."""
    packet = json.loads((KB_RUNS / run_id / "packet.json").read_text())
    trigger = packet["trigger"]
    if trigger["kind"] != "question":
        raise SystemExit(f"{run_id}: not a challenge packet")
    return trigger["note"]


def kb_payload(kb_id: str, target_ref: str) -> dict:
    """Whole KB as text, plus pinned raw text for the target's cited sources.

    Deliberately more than the protocol grants a reviewer: no scan bound, no
    candidate cap. If structure earns anything, it has to earn it against this.
    """
    root = PROJECT_ROOT / "kbs" / kb_id
    loaded = kb_mod.load(root)
    kind, _, target_id = target_ref.partition(":")
    target = loaded.get(kind, target_id)
    if target is None:
        raise SystemExit(f"{kb_id}: target {target_ref} not found")

    def entity_text(entity) -> dict:
        return {"kind": entity.kind, "id": entity.id, "path": entity.path,
                "front": json.loads(json.dumps(entity.front, default=str)),
                "body": entity.body}

    entities = [entity_text(e) for e in sorted(
        loaded.entities.values(), key=lambda e: (e.kind, e.id))]

    raw_root = root / "sources" / "raw"
    cited: dict[str, str] = {}
    for link_kind, link_id in sorted(target.links()):
        if link_kind != "source":
            continue
        raw = raw_root / f"{kb_mod.sanitize_source_id(link_id)}.txt"
        if raw.is_file():
            cited[link_id] = raw.read_text()

    coverage = root / "coverage.yaml"
    return {
        "knowledge_base": kb_id,
        "target": target_ref,
        "coverage_contract": coverage.read_text() if coverage.is_file() else "",
        "entities": entities,
        "cited_source_texts": cited,
    }


def payload_corpus(payload: dict) -> str:
    """Every byte of prose the arm was actually shown, as plain text.

    Deliberately NOT json.dumps(payload): a JSON encoding turns each literal
    newline into the two characters \\ and n, neither of which is whitespace,
    so a normalized comparison would reject any quote spanning a line break.
    An early version of this checker did exactly that and reported three real,
    correctly-copied quotes as unverifiable.
    """
    parts = [payload.get("challenge", ""), payload.get("coverage_contract", "")]
    for entity in payload["entities"]:
        parts += [entity["id"], entity["path"],
                  json.dumps(entity["front"], ensure_ascii=False, indent=2),
                  entity["body"]]
    parts += list(payload["cited_source_texts"].values())
    return "\n".join(parts)


def verify_quotes(review: dict, payload: dict) -> dict:
    """Run epr's own verbatim check on the arm's quotes, post hoc.

    The pipeline does this inside the run and acts on the result. A baseline
    review has no such gate, so checking it here measures what an unstructured
    review would have shipped.
    """
    corpus_key, _ = _normalized_match_key(payload_corpus(payload))
    checked, unverified = [], []
    for finding in review.get("findings", []):
        quote = finding.get("evidence_quote", "")
        quote_key, _ = _normalized_match_key(quote)
        found = bool(quote_key) and quote_key in corpus_key
        checked.append({"finding_key": finding.get("finding_key"),
                        "verbatim": found})
        if not found:
            unverified.append({"finding_key": finding.get("finding_key"),
                               "quote": quote})
    return {"checked": len(checked), "verbatim": sum(
        1 for c in checked if c["verbatim"]), "unverified": unverified,
        "per_finding": checked}


def run_question(arm: dict, question: dict, runner_kind: str,
                 model: str | None) -> dict:
    message = challenge_message(question["id"])
    payload = kb_payload(question["kb"], question["target"])
    payload["challenge"] = message
    prompt = PROMPT_HEADER

    runner = resolve_runner(runner_kind, model=model)
    result = runner.run("baseline-challenge", "ordinary-reviewer", prompt,
                        payload, BaselineReview, pass_index=0)
    review = BaselineReview.model_validate(result.output).model_dump(mode="json")
    quotes = verify_quotes(review, payload)
    print(f"  {question['id']}: {review['recommendation']} "
          f"({len(review.get('findings', []))} finding(s), "
          f"{quotes['verbatim']}/{quotes['checked']} quotes verbatim)")
    return {
        "question_id": question["id"],
        "kb": question["kb"],
        "target": question["target"],
        "challenge_message": message,
        "payload_sha256": _json_hash(payload),
        "payload_bytes": len(json.dumps(payload, ensure_ascii=False)),
        "entities_in_payload": len(payload["entities"]),
        "cited_source_texts": sorted(payload["cited_source_texts"]),
        "runner": runner.kind,
        "model": result.model,
        "attempts": result.attempts,
        "usage": result.usage.model_dump(mode="json") if result.usage else None,
        "recommendation": review["recommendation"],
        "finding_keys": [f["finding_key"] for f in review.get("findings", [])],
        "quote_verification": quotes,
        "review": review,
        "review_sha256": _json_hash(review),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--arm", required=True, help="arm id from the preregistration")
    parser.add_argument("--only", default="", help="comma-separated question ids")
    args = parser.parse_args(argv)

    prereg = _prereg()
    arms = {arm["id"]: arm for arm in prereg["arms"]}
    if args.arm not in arms:
        raise SystemExit(f"unknown arm {args.arm}; choose from {sorted(arms)}")
    arm = arms[args.arm]
    if arm["context"] != "full_kb":
        raise SystemExit(
            f"{args.arm} is a pipeline arm; run it with `epr challenge`, not this script")

    questions = prereg["question_set"]
    if args.only:
        wanted = {q.strip() for q in args.only.split(",")}
        questions = [q for q in questions if q["id"] in wanted]

    print(f"arm {arm['id']}: {len(questions)} question(s) through "
          f"{arm['runner']} ({arm.get('model') or 'default model'})")

    out_path = ARMS_DIR / f"{arm['id']}.json"
    existing = json.loads(out_path.read_text()) if out_path.is_file() else {}
    observations = {o["question_id"]: o for o in existing.get("observations", [])}
    for question in questions:
        observations[question["id"]] = run_question(
            arm, question, arm["runner"], arm.get("model"))

    record = {
        "schema_version": SCHEMA,
        "arm": arm["id"],
        "label": arm.get("label", arm["id"]),
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "preregistration": "demo/challenge-arms/preregistration.json",
        "prompt_sha256": hashlib.sha256(PROMPT_HEADER.encode()).hexdigest(),
        "baseline_prompt_version_reference": prompt_version("baseline_review"),
        "structure": arm["structure"],
        "context": arm["context"],
        "in_head_to_head_ledger": False,
        "observations": [observations[k] for k in sorted(observations)],
    }
    out_path.write_text(json.dumps(record, indent=2, ensure_ascii=False,
                                   sort_keys=True) + "\n")
    print(f"wrote {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
