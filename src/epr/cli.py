"""epr — Epistemic PRs CLI.

The two judge-facing doors:
  epr new <ref> -m "should we add this?"          # new evidence arrives
  epr challenge <target> -m "I think X is wrong"  # doubt arrives

Plus the plumbing: init, run (committed scenarios), decide, audit, and history.
Model execution defaults to Codex; committed demo scenarios default to
deterministic FakeRunner replay.
"""

from __future__ import annotations

import argparse
import datetime as dt
import difflib
import json
import os
import re
import subprocess
import sys
import webbrowser
from pathlib import Path

from . import gitops, ingest as ingest_mod, kb as kbmod, pipeline
from .model import DecisionRecord, Effort, IssueRecord, Packet, Trigger
from .pipeline import EFFORT, EFFORT_AXES, PRContext
from .runner import CodexRunner, resolve as resolve_runner

ROOT = Path.cwd()
DEMO_KB = ROOT / "work" / "kb"
FIXTURE = ROOT / "fixtures" / "attention-wiki"    # demo-only: repo checkout
GOLDENS = ROOT / "demo" / "goldens"               # demo-only: repo checkout
WORK_KB = DEMO_KB          # rebound per invocation by _resolve_paths()
RUNS = ROOT / "work" / "runs"
CODEX_REASONING_EFFORT = "high"
RUNNER_CHOICES = ["codex", "openrouter", "fake", "claude-code", "claude"]


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="epr", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--kb", default=None,
                   help="path to the knowledge base "
                        "(default: $EPR_KB, else a KB at cwd, else ./work/kb)")
    sub = p.add_subparsers(dest="cmd", required=True)

    init = sub.add_parser(
        "init", help="adopt the KB at cwd (or --kb); --demo scaffolds the demo KB")
    init.add_argument("--demo", action="store_true",
                      help="scaffold the demo working KB from a pinned fixture "
                           "(repo checkout only)")
    init.add_argument("--force", action="store_true",
                      help="with --demo: replace an existing demo KB (destructive)")
    init.add_argument("--fixture", default="attention-wiki",
                      help="with --demo: fixture directory name under fixtures/ "
                           "(default: attention-wiki)")

    new = sub.add_parser("new", help="propose a PR from a new source (arxiv/URL/file)")
    new.add_argument("ref")
    _common(new)

    ch = sub.add_parser("challenge", help="challenge a claim/source/topic")
    ch.add_argument("target", help="claim:<id> | source:<id> | topic:<id> | fuzzy text")
    _common(ch)

    run = sub.add_parser("run", help="replay a committed zero-key demo scenario")
    run.add_argument("scenario", help="directory name under demo/goldens/")
    _common(run, has_message=False, default_runner="fake")

    dec = sub.add_parser("decide", help="record the human decision")
    dec.add_argument("pr_id")
    dec.add_argument("decision", choices=["merge", "narrow", "request_changes", "open_issue"])
    dec.add_argument("-m", "--message", default="")
    dec.add_argument("--by", default="reviewer")

    aud = sub.add_parser("audit", help="re-review a merged PR against the current KB")
    aud.add_argument("source_pr_id", help="merged Epistemic PR id to audit")
    _common(aud, has_message=False)

    view = sub.add_parser("view", help="bake a self-contained viewer for the KB")
    view.add_argument("--output", default=None,
                      help="output HTML path (default: <kb>/.epistemic/viewer.html)")
    view.add_argument("--open", action="store_true", help="open it in a browser")

    sub.add_parser("history", help="decision history from git")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    _resolve_paths(args.kb)
    recover_run = (
        args.cmd in {"new", "challenge", "run", "audit"}
        and _run_starts_from_main())
    try:
        return {"init": cmd_init, "new": cmd_new, "challenge": cmd_challenge,
                "run": cmd_run, "decide": cmd_decide, "audit": cmd_audit,
                "view": cmd_view, "history": cmd_history}[args.cmd](args)
    except (RuntimeError, ValueError) as exc:
        recovery_error = ""
        if recover_run:
            try:
                gitops.return_to_main(WORK_KB)
            except RuntimeError as recovery_exc:
                recovery_error = str(recovery_exc)
        print(f"epr: {exc}", file=sys.stderr)
        if recovery_error:
            print(f"epr: could not return working KB to main: {recovery_error}",
                  file=sys.stderr)
        return 1


def _common(sp: argparse.ArgumentParser, has_message: bool = True,
            default_runner: str = "codex") -> None:
    if has_message:
        sp.add_argument("-m", "--message", default="", help="your framing question/concern")
    sp.add_argument("--effort", choices=list(EFFORT), default="focused",
                    help="named preset (default: focused); the knobs below "
                         "override one axis each and mark the run `custom`")
    sp.add_argument("--roles", type=int, default=None, metavar="N",
                    help=f"distinct reviewer roles to enable "
                         f"(1-{EFFORT_AXES['roles'][2]}; bounded by the "
                         f"defined roles, not a slider)")
    sp.add_argument("--samples", type=int, default=None, metavar="N",
                    help="fresh samples per role; a within-role majority "
                         "becomes that role's raise")
    sp.add_argument("--adversary", type=int, default=None, metavar="N",
                    help="independent refutation attempts")
    sp.add_argument("--hops", type=int, default=None, metavar="N",
                    help="ripple-scan hop limit")
    sp.add_argument("--candidates", type=int, default=None, metavar="N",
                    help="ripple-scan candidate limit")
    sp.add_argument("--runner", default=default_runner, choices=RUNNER_CHOICES)
    sp.add_argument("--reasoning-effort", default=None,
                    choices=list(CodexRunner.EFFORTS),
                    help="codex per-call reasoning setting (default: high)")
    sp.add_argument("--model", default=None, help="provider model override")
    sp.add_argument("--open", action="store_true",
                    help="rebuild and open the viewer with the new packet")
    sp.add_argument("--id", dest="pr_id", default=None, help="explicit PR id")


def _effort(args) -> Effort:
    """Resolve `--effort` plus any axis overrides into one Effort.

    Called before a command does anything, so a bad knob costs nothing: no
    branch, no ingestion, no model call. Any override makes the run `custom`.
    """
    if getattr(args, "reasoning_effort", None) is not None and args.runner != "codex":
        raise ValueError(
            f"--reasoning-effort applies to the codex runner only; "
            f"--runner {args.runner} ignores it")
    return pipeline.resolve_effort(
        args.effort, **{name: getattr(args, name, None) for name in EFFORT_AXES})


# --- commands ---------------------------------------------------------------------

def _kb_layout_missing(root: Path) -> list[str]:
    return [d for d in gitops.KB_LAYOUT if not (root / d).is_dir()]


def _resolve_paths(kb_arg: str | None) -> None:
    """Bind this invocation to one KB: --kb, $EPR_KB, a KB at cwd, or the demo KB.

    Run transcripts stay out of git either way: the demo keeps them in
    work/runs beside the demo KB; an adopted KB keeps them under
    .epistemic/runs, which adoption gitignores.
    """
    global WORK_KB, RUNS
    explicit = kb_arg or os.environ.get("EPR_KB")
    if explicit:
        WORK_KB = Path(explicit).expanduser().resolve()
    elif not _kb_layout_missing(ROOT):
        WORK_KB = ROOT
    else:
        WORK_KB = DEMO_KB
    RUNS = (ROOT / "work" / "runs" if WORK_KB == DEMO_KB
            else WORK_KB / ".epistemic" / "runs")


def cmd_init(args) -> int:
    if getattr(args, "demo", False):
        if WORK_KB == ROOT:
            print("refusing to scaffold the demo over the KB at the current "
                  "directory; run --demo from a repo checkout or pass --kb",
                  file=sys.stderr)
            return 2
        try:
            fixture = _fixture_path(getattr(args, "fixture", "attention-wiki"))
            base = gitops.init_kb(fixture, WORK_KB, force=args.force)
        except FileExistsError as exc:
            print(str(exc), file=sys.stderr)
            return 2
        print(f"working KB at {WORK_KB} (baseline {base[:12]})")
        return 0

    # `epr init` in a non-KB directory should complain about cwd, not work/kb
    target = ROOT if (WORK_KB == DEMO_KB and not WORK_KB.is_dir()) else WORK_KB
    try:
        base, created = gitops.adopt_kb(target)
    except ValueError as exc:
        print(f"{exc}\n(to scaffold the bundled demo instead: epr init --demo)",
              file=sys.stderr)
        return 2
    kb = kbmod.load(target)
    for failure in kb.parse_failures:
        print(f"warning: could not parse {failure}", file=sys.stderr)
    counts = {kind: sum(1 for e in kb.entities.values() if e.kind == kind)
              for kind in ("claim", "source", "topic")}
    print(f"adopted KB at {target} (baseline {base[:12]}) — "
          f"{counts['claim']} claims, {counts['source']} sources, "
          f"{counts['topic']} topics")
    if created:
        print("created: " + ", ".join(created))
    return 0


def cmd_new(args) -> int:
    _require_kb()
    effort = _effort(args)
    today = dt.date.today().isoformat()
    ing = ingest_mod.ingest(args.ref, today)
    pr_id = args.pr_id or _slug(f"new-{ing.source_id}")
    ctx = _start(pr_id, title=f"New source: {ing.title[:80]}",
                 trigger=Trigger(kind="new_source", ref=args.ref, note=args.message),
                 effort=effort)
    ingest_mod.save_raw(WORK_KB, ing)
    gitops.commit_all(WORK_KB, f"epr: ingest raw {ing.source_id}")

    runner = _runner(args, ctx)
    base_kb = kbmod.load(WORK_KB)
    targets = _new_source_targets(
        base_kb, ing.source_id, ing.title, ing.raw_text)
    proposal = pipeline.run_propose(ctx, runner, source_text=ing.raw_text,
                                    targets=targets,
                                    expected_source_id=ing.source_id)
    return _finish(ctx, runner, proposal, open_viewer=args.open)


def cmd_challenge(args) -> int:
    _require_kb()
    effort = _effort(args)
    kind, eid = _resolve_target(args.target)
    pr_id = args.pr_id or _slug(f"challenge-{eid}")
    ctx = _start(pr_id, title=f"Challenge: {eid}",
                 trigger=Trigger(kind="question", ref=f"{kind}:{eid}", note=args.message),
                 effort=effort)
    runner = _runner(args, ctx)
    proposal = pipeline.run_propose(ctx, runner, challenge=True,
                                    targets=[(kind, eid)])
    return _finish(ctx, runner, proposal, open_viewer=args.open)


def cmd_run(args) -> int:
    """Replay one committed scenario through the same propose/review pipeline."""
    effort = _effort(args)
    scenario_dir = (GOLDENS / args.scenario).resolve()
    try:
        relative_scenario = scenario_dir.relative_to(GOLDENS.resolve())
    except ValueError as exc:
        raise SystemExit("scenario must be a directory under demo/goldens/") from exc
    if len(relative_scenario.parts) != 1:
        raise SystemExit("scenario must be one directory name under demo/goldens/")
    scenario_path = scenario_dir / "scenario.json"
    if not scenario_path.is_file():
        raise SystemExit(f"unknown scenario {args.scenario!r}: missing {scenario_path}")
    try:
        spec = json.loads(scenario_path.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        raise SystemExit(f"invalid scenario file {scenario_path}: {exc}") from exc
    if not isinstance(spec, dict) or "title" not in spec or "trigger" not in spec:
        raise SystemExit("scenario.json requires `title` and `trigger`")

    title = spec["title"]
    if not isinstance(title, str) or not title.strip():
        raise SystemExit("scenario `title` must be a non-empty string")
    trigger = Trigger.model_validate(spec["trigger"])
    source_text = spec.get("source_text")
    if source_text is not None and not isinstance(source_text, str):
        raise SystemExit("scenario `source_text` must be a string")
    raw_sources = spec.get("raw_sources", {})
    if (not isinstance(raw_sources, dict) or
            any(not isinstance(k, str) or not k or not isinstance(v, str)
                for k, v in raw_sources.items())):
        raise SystemExit("scenario `raw_sources` must map source IDs to text")
    raw_names = {kbmod.sanitize_source_id(source_id) for source_id in raw_sources}
    if len(raw_names) != len(raw_sources):
        raise SystemExit("scenario `raw_sources` contains colliding source IDs")
    mode = spec.get("mode", "propose")
    if mode not in {"propose", "challenge"}:
        raise SystemExit("scenario `mode` must be `propose` or `challenge`")
    fixture_name = spec.get("fixture", "attention-wiki")
    if not isinstance(fixture_name, str):
        raise SystemExit("scenario `fixture` must be a fixture directory name")
    fixture_path = _fixture_path(fixture_name)
    targets = _scenario_targets(spec.get("targets", []))

    if not WORK_KB.exists():
        base = gitops.init_kb(fixture_path, WORK_KB)
        print(f"initialized working KB at {WORK_KB} (baseline {base[:12]})")

    current_kb = kbmod.load(WORK_KB)
    missing_targets = [f"{kind}:{entity_id}" for kind, entity_id in targets
                       if current_kb.get(kind, entity_id) is None]
    if missing_targets:
        raise RuntimeError(
            f"scenario {args.scenario!r} expects fixture {fixture_name!r}, but the "
            f"current working KB lacks {', '.join(missing_targets)}; intentionally "
            f"replace it with `epr init --force --fixture {fixture_name}`")

    pr_id = args.pr_id or f"{_slug(args.scenario)}-{effort.tier}"
    ctx = _start(pr_id, title=title, trigger=trigger, effort=effort)
    if raw_sources:
        raw_dir = WORK_KB / "sources" / "raw"
        raw_dir.mkdir(parents=True, exist_ok=True)
        for source_id, text in raw_sources.items():
            (raw_dir / f"{kbmod.sanitize_source_id(source_id)}.txt").write_text(text)
        gitops.commit_all(WORK_KB, "epr: bind authoritative scenario source bytes")
    runner = _runner(args, ctx, golden_dir=scenario_dir)
    proposal = pipeline.run_propose(
        ctx, runner,
        challenge=mode == "challenge",
        source_text=source_text,
        targets=targets,
        raw_source_ids=set(raw_sources),
    )
    return _finish(ctx, runner, proposal, open_viewer=args.open)


def cmd_decide(args) -> int:
    packet, _ = gitops.load_branch_packet(WORK_KB, args.pr_id)
    record = DecisionRecord(
        pr_id=args.pr_id, packet_sha256=packet.sha256(), decision=args.decision,
        by=args.by, at=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        rationale=args.message)
    record = gitops.decide(WORK_KB, packet, record)
    if args.decision == "open_issue":
        qs = packet.open_questions or []
        issue = IssueRecord(
            issue_id=f"issue-{args.pr_id}", opened_by=args.pr_id,
            packet_sha256=record.packet_sha256,
            targets=[d.claim_id for d in packet.deltas],
            question=(qs[0].question if qs else args.message or packet.title),
            would_resolve=(qs[0].would_resolve if qs else ""))
        path = gitops.open_issue(WORK_KB, issue)
        print(f"issue opened: {path.relative_to(WORK_KB)}")
    print(f"decision recorded: {args.decision}"
          + (f" (merge commit {record.merge_commit[:12]})" if record.merge_commit else ""))
    return 0


def cmd_audit(args) -> int:
    """Challenge the current descendants of an earlier merged packet.

    Historical deltas are context, not new changes: an audit proposes a fresh
    correction or records a genuine no-change result against today's KB.
    """
    _require_kb()
    effort = _effort(args)
    packet = _load_packet(args.source_pr_id)
    packet_hash = packet.sha256()
    targets = _audit_targets(packet)
    if not targets:
        raise SystemExit(
            f"audit target {args.source_pr_id!r} has no entities in the current KB")

    pr_id = args.pr_id or _slug(f"audit-{args.source_pr_id}")
    ctx = _start(pr_id, title=f"Audit of merged {args.source_pr_id}",
                 trigger=Trigger(
                     kind="audit",
                     ref=f"{args.source_pr_id}@{packet_hash}",
                     note=(f"Re-evaluate merged Epistemic PR {args.source_pr_id} "
                           f"(packet {packet_hash}) against the current KB.")),
                 effort=effort)
    runner = _runner(args, ctx)
    proposal = pipeline.run_propose(ctx, runner, challenge=True, targets=targets)
    return _finish(ctx, runner, proposal, open_viewer=args.open)


def cmd_view(args) -> int:
    """Bake the two-layer viewer (KB browser + Epistemic PR register)."""
    _require_kb()
    from . import viewer as viewer_mod
    output = Path(args.output).expanduser() if args.output else None
    path = viewer_mod.build_kb_view(WORK_KB, output)
    print(path)
    if args.open:
        webbrowser.open(path.resolve().as_uri())
    return 0


def cmd_history(args) -> int:
    _require_kb()
    for h in gitops.history(WORK_KB):
        print(f"{h['commit'][:12]}  {h['subject']}")
    return 0


# --- helpers ------------------------------------------------------------------------

def _fixture_path(name: str) -> Path:
    """Resolve one fixture directory without permitting path traversal."""
    if not name or Path(name).name != name or name in {".", ".."}:
        raise SystemExit("fixture must be one directory name under fixtures/")
    path = FIXTURE if name == "attention-wiki" else ROOT / "fixtures" / name
    path = path.resolve()
    if name != "attention-wiki" and not path.is_relative_to((ROOT / "fixtures").resolve()):
        raise SystemExit("fixture must be one directory name under fixtures/")
    if not path.is_dir():
        raise SystemExit(f"unknown fixture {name!r}: missing {path}")
    return path


def _run_starts_from_main() -> bool:
    """Only unwind branches created by this invocation, never prior work."""
    if not (WORK_KB / ".git").is_dir():
        return True
    try:
        return gitops._git(WORK_KB, "rev-parse", "--abbrev-ref", "HEAD") == "main"
    except RuntimeError:
        return False


def _require_kb() -> None:
    if not WORK_KB.exists():
        print("no working KB — run `epr init` first (inside your KB to adopt "
              "it, or `epr init --demo` from a repo checkout)", file=sys.stderr)
        raise SystemExit(1)


def _start(pr_id: str, title: str, trigger: Trigger, effort: Effort) -> PRContext:
    gitops.validate_pr_id(pr_id)
    base = gitops.start_pr(WORK_KB, pr_id)
    ctx = PRContext(work_kb=WORK_KB, run_dir=RUNS / pr_id, pr_id=pr_id,
                    title=title, trigger=trigger, effort=effort,
                    base_commit=base)
    ctx.run_dir.mkdir(parents=True, exist_ok=True)
    return ctx


def _runner(args, ctx: PRContext, *, golden_dir: Path | None = None):
    if args.runner == "fake":
        return resolve_runner("fake", golden_dir=golden_dir or ctx.run_dir / "golden")
    model = getattr(args, "model", None)
    if args.runner == "codex":
        return resolve_runner(
            "codex", model=model,
            reasoning_effort=(getattr(args, "reasoning_effort", None)
                              or CODEX_REASONING_EFFORT))
    return resolve_runner(args.runner, model=model)


def _finish(ctx: PRContext, runner, proposal, *, open_viewer: bool = False) -> int:
    raw_dir = WORK_KB / "sources" / "raw"
    packet = pipeline.run_review(ctx, runner, proposal,
                                 raw_dir=raw_dir if raw_dir.exists() else None)
    path = gitops.write_packet(WORK_KB, packet)
    gitops.commit_all(WORK_KB, f"packet for {ctx.pr_id}")
    _summarize(packet)
    print(f"\npacket: {path}\nnext: epr decide {ctx.pr_id} "
          f"merge|narrow|request_changes|open_issue")
    if open_viewer:
        _open_viewer(path)
    return 0


def _open_viewer(packet_path: Path) -> None:
    builder = ROOT / "viewer" / "build.py"
    if not builder.is_file():
        raise RuntimeError(f"viewer builder not found: {builder}")
    subprocess.run(
        [sys.executable, str(builder), "--extra-packet", str(packet_path.resolve())],
        cwd=ROOT, check=True)
    viewer = ROOT / "dist" / "index.html"
    webbrowser.open(viewer.resolve().as_uri())
    print(f"viewer: {viewer}")


def _summarize(p: Packet) -> None:
    print(f"\n━━ Epistemic PR {p.pr_id} ━━ {p.title}")
    e = p.effort
    print(f"effort {e.tier} ({e.check_passes} role×{e.check_samples} sample, "
          f"{e.adversary_passes} adversary, {e.hop_limit} hop/"
          f"{e.candidate_limit} candidates) · "
          f"suggested: {p.suggested_disposition.upper()}")
    if p.no_change:
        print(f"\nNO CHANGE — {p.no_change.reason}")
    for d in p.deltas:
        arrow = f"{d.status.before or '·'}→{d.status.after}" if d.status.after else ""
        print(f"\nΔ {d.op} claim {d.claim_id} {arrow}")
        if d.statement.after:
            print(f"  “{d.statement.after[:100]}”")
        print(f"  {d.rationale[:140]}")
    hard_fails = [h for h in p.checks.hard if h.status == "fail"]
    concerns = [f for f in p.checks.model if f.status == "concern"]
    print(f"\nchecks: {len(p.checks.hard) - len(hard_fails)}/{len(p.checks.hard)} hard pass"
          f" · {len(concerns)} model concern(s)")
    for h in hard_fails:
        print(f"  ✗ {h.check}: {h.detail[:120]}")
    for f in sorted(concerns, key=lambda x: -len(x.corroboration.raised_by))[:5]:
        pips = len(f.corroboration.raised_by)
        print(f"  ⚠ [{f.severity}] {f.target} ({pips} raise{'s' if pips > 1 else ''}): "
              f"{f.allegation[:110]}")
    affected = [i for i in p.impact if i.affected == "yes"]
    if affected:
        print(f"impact: {len(affected)} affected — " +
              ", ".join(i.target for i in affected[:6]))
    for a in p.adversary.attacks:
        print(f"  ⚔ {a.kind} on {a.target_delta}: {a.outcome} (raised by {a.raised_by})")
    for q in p.open_questions[:3]:
        print(f"  ? {q.question[:120]}")


def _scenario_targets(raw: object) -> list[tuple[str, str]]:
    if not isinstance(raw, list):
        raise SystemExit("scenario `targets` must be an array of [kind, id] arrays")
    targets: list[tuple[str, str]] = []
    for item in raw:
        if not isinstance(item, list) or len(item) != 2:
            raise SystemExit("each scenario target must be [kind, id]")
        kind, entity_id = item
        if kind not in {"claim", "source", "topic"} or not isinstance(entity_id, str):
            raise SystemExit("scenario target kind must be claim/source/topic and id a string")
        targets.append((kind, entity_id))
    return targets


_LEXICAL_STOP = {
    "about", "after", "also", "and", "are", "been", "being", "between",
    "from", "have", "into", "not", "only", "our", "that", "the", "their",
    "these", "this", "through", "using", "was", "were", "what", "when",
    "where", "which", "while", "with", "without",
}


def _lexical_terms(text: str) -> set[str]:
    return {token for token in re.findall(r"[a-z0-9][a-z0-9-]{2,}", text.lower())
            if token not in _LEXICAL_STOP}


def _new_source_targets(base_kb: kbmod.KB, source_id: str, title: str,
                        raw_text: str, limit: int = 8) -> list[tuple[str, str]]:
    """Bound the new-source proposal context with a deterministic lexical rank."""
    direct = [e for e in base_kb.backlinks("source", source_id) if e.kind == "claim"]
    chosen = {e.id for e in direct}
    title_terms = _lexical_terms(title)
    source_terms = _lexical_terms(raw_text[:50_000])
    ranked = []
    for claim in base_kb.claims():
        if claim.id in chosen:
            continue
        front = claim.front
        candidate_text = " ".join([
            claim.id.replace("-", " "),
            str(front.get("statement", "")),
            str(front.get("topic", "")),
            " ".join(str(tag) for tag in (front.get("tags") or [])),
            claim.body[:2_000],
        ])
        terms = _lexical_terms(candidate_text)
        title_hits = len(title_terms & terms)
        source_hits = len(source_terms & terms)
        score = 4 * title_hits + source_hits
        if score:
            ranked.append((score, title_hits, source_hits, claim.id))
    ranked.sort(key=lambda row: (-row[0], -row[1], -row[2], row[3]))
    ids = [e.id for e in direct]
    ids.extend(row[3] for row in ranked[:max(0, limit - len(ids))])
    return [("claim", entity_id) for entity_id in ids[:limit]]


def _audit_targets(packet: Packet) -> list[tuple[str, str]]:
    current = kbmod.load(WORK_KB)
    candidates = ([('claim', d.claim_id) for d in packet.deltas] +
                  [('source', d.source_id) for d in packet.source_deltas])
    for root in packet.scan.roots:
        kind, sep, entity_id = root.partition(":")
        if sep and kind in {"claim", "source", "topic"}:
            candidates.append((kind, entity_id))

    seen: set[tuple[str, str]] = set()
    targets = []
    for target in candidates:
        if target not in seen and current.get(*target):
            seen.add(target)
            targets.append(target)
    return targets


def _resolve_target(spec: str) -> tuple[str, str]:
    base_kb = kbmod.load(WORK_KB)
    m = re.match(r"^(claim|source|topic):(.+)$", spec)
    if m and base_kb.get(m.group(1), m.group(2)):
        return m.group(1), m.group(2)

    exact_ids = [e for e in base_kb.entities.values() if e.id == spec]
    if len(exact_ids) == 1:
        return exact_ids[0].kind, exact_ids[0].id

    by_path = {Path(e.path).as_posix(): (e.kind, e.id)
               for e in base_kb.entities.values()}
    direct = Path(spec).as_posix().removeprefix("./")
    if direct in by_path:
        return by_path[direct]

    supplied = Path(spec).expanduser()
    path_candidates = [supplied] if supplied.is_absolute() else [
        WORK_KB / supplied,
        ROOT / supplied,
    ]
    for candidate in path_candidates:
        try:
            relative = candidate.resolve().relative_to(WORK_KB.resolve()).as_posix()
        except ValueError:
            continue
        if relative in by_path:
            return by_path[relative]
    if supplied.suffix.lower() == ".md":
        raise SystemExit(f"target path is not a KB entity: {spec}")

    # fuzzy: match against ids and claim statements
    universe = {f"{e.kind}:{e.id}": f"{e.id} {e.front.get('statement', '')}"
                for e in base_kb.entities.values()}
    scored = difflib.get_close_matches(
        spec.lower(), [v.lower() for v in universe.values()], n=3, cutoff=0.2)
    matches = [k for k, v in universe.items() if v.lower() in scored]
    if len(matches) == 1:
        kind, eid = matches[0].split(":", 1)
        print(f"resolved target: {kind}:{eid}")
        return kind, eid
    hint = "; ".join(matches[:3]) if matches else "no close match"
    raise SystemExit(f"ambiguous target {spec!r} — did you mean: {hint}")


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:48]


def _load_packet(pr_id: str) -> Packet:
    gitops.validate_pr_id(pr_id)
    path = WORK_KB / ".epistemic" / "packets" / f"{pr_id}.json"
    if not path.exists():
        raise SystemExit(f"no packet for {pr_id}")
    return Packet.model_validate_json(path.read_text())


if __name__ == "__main__":
    raise SystemExit(main())
