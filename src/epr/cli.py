"""epr — Epistemic PRs CLI.

The two judge-facing doors:
  epr new <ref> -m "should we add this?"          # new evidence arrives
  epr challenge <target> -m "I think X is wrong"  # doubt arrives

Plus the plumbing: init, run (seed scripts), resume (manual runner), decide,
audit, history.
"""

from __future__ import annotations

import argparse
import datetime as dt
import difflib
import json
import re
import sys
from pathlib import Path

from . import gitops, ingest as ingest_mod, kb as kbmod, pipeline, stages
from .model import DecisionRecord, IssueRecord, Packet, Trigger
from .pipeline import EFFORT, PRContext
from .runner import ManualPending, resolve as resolve_runner

ROOT = Path.cwd()
WORK_KB = ROOT / "work" / "kb"
RUNS = ROOT / "work" / "runs"
FIXTURE = ROOT / "fixtures" / "attention-wiki"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="epr", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("init", help="create the working KB from the pinned fixture")

    new = sub.add_parser("new", help="propose a PR from a new source (arxiv/URL/file)")
    new.add_argument("ref")
    _common(new)

    ch = sub.add_parser("challenge", help="challenge a claim/source/topic")
    ch.add_argument("target", help="claim:<id> | source:<id> | topic:<id> | fuzzy text")
    _common(ch)

    res = sub.add_parser("resume", help="continue a PR paused on manual output")
    res.add_argument("pr_id")

    dec = sub.add_parser("decide", help="record the human decision")
    dec.add_argument("pr_id")
    dec.add_argument("decision", choices=["merge", "narrow", "request_changes", "open_issue"])
    dec.add_argument("-m", "--message", default="")
    dec.add_argument("--by", default="reviewer")

    aud = sub.add_parser("audit", help="re-review a merged PR against the current KB")
    aud.add_argument("pr_id")
    _common(aud, has_message=False)

    sub.add_parser("history", help="decision history from git")

    args = p.parse_args(argv)
    try:
        return {"init": cmd_init, "new": cmd_new, "challenge": cmd_challenge,
                "resume": cmd_resume, "decide": cmd_decide, "audit": cmd_audit,
                "history": cmd_history}[args.cmd](args)
    except ManualPending as mp:
        print(f"\n⏸  waiting for manual stage output:\n   {mp.bundle_path}\n"
              f"   Fill output.json (see bundle.json), then: epr resume <pr-id>")
        return 3


def _common(sp: argparse.ArgumentParser, has_message: bool = True) -> None:
    if has_message:
        sp.add_argument("-m", "--message", default="", help="your framing question/concern")
    sp.add_argument("--effort", choices=list(EFFORT), default="focused")
    sp.add_argument("--runner", default="claude-code",
                    choices=["claude-code", "claude", "codex", "openrouter", "fake", "manual"])
    sp.add_argument("--id", dest="pr_id", default=None, help="explicit PR id")


# --- commands ---------------------------------------------------------------------

def cmd_init(args) -> int:
    base = gitops.init_kb(FIXTURE, WORK_KB)
    print(f"working KB at {WORK_KB} (baseline {base[:12]})")
    return 0


def cmd_new(args) -> int:
    _require_kb()
    today = dt.date.today().isoformat()
    ing = ingest_mod.ingest(args.ref, today)
    pr_id = args.pr_id or _slug(f"new-{ing.source_id}")
    ctx = _start(pr_id, title=f"New source: {ing.title[:80]}",
                 trigger=Trigger(kind="new_source", ref=args.ref, note=args.message),
                 effort=args.effort)
    ingest_mod.save_raw(WORK_KB, ing)
    gitops.commit_all(WORK_KB, f"epr: ingest raw {ing.source_id}")

    runner = _runner(args, ctx)
    base_kb = kbmod.load(WORK_KB)
    # target = claims already citing this source, if any (correction case)
    targets = [("claim", e.id) for e in base_kb.backlinks("source", ing.source_id)
               if e.kind == "claim"]
    proposal = pipeline.run_propose(ctx, runner, source_text=ing.raw_text,
                                    targets=targets)
    return _finish(ctx, runner, proposal)


def cmd_challenge(args) -> int:
    _require_kb()
    kind, eid = _resolve_target(args.target)
    pr_id = args.pr_id or _slug(f"challenge-{eid}")
    ctx = _start(pr_id, title=f"Challenge: {eid}",
                 trigger=Trigger(kind="question", ref=f"{kind}:{eid}", note=args.message),
                 effort=args.effort)
    runner = _runner(args, ctx)
    proposal = pipeline.run_propose(ctx, runner, challenge=True,
                                    targets=[(kind, eid)])
    return _finish(ctx, runner, proposal)


def cmd_resume(args) -> int:
    state_file = RUNS / args.pr_id / "state.json"
    if not state_file.exists():
        print(f"no paused run for {args.pr_id}", file=sys.stderr)
        return 1
    state = json.loads(state_file.read_text())
    ctx = PRContext(work_kb=WORK_KB, run_dir=RUNS / args.pr_id,
                    pr_id=args.pr_id, title=state["title"],
                    trigger=Trigger.model_validate(state["trigger"]),
                    effort=pipeline.EFFORT[state["effort"]],
                    base_commit=state["base_commit"])
    runner = resolve_runner("manual", run_dir=ctx.run_dir)
    gitops._git(WORK_KB, "checkout", "-q", f"epr/{args.pr_id}")
    proposal = pipeline.run_propose(ctx, runner, challenge=state.get("challenge", False),
                                    source_text=state.get("source_text"),
                                    targets=[tuple(t) for t in state.get("targets", [])])
    return _finish(ctx, runner, proposal)


def cmd_decide(args) -> int:
    packet = _load_packet(args.pr_id)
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
    """Re-run checks + adversary for an already-merged PR against today's KB."""
    packet = _load_packet(args.pr_id)
    pr_id = f"audit-{args.pr_id}"
    ctx = _start(pr_id, title=f"Audit of merged {args.pr_id}",
                 trigger=Trigger(kind="audit", ref=args.pr_id, note=""),
                 effort=args.effort)
    runner = _runner(args, ctx)
    proposal = stages.ProposeOutput(
        deltas=packet.deltas, source_deltas=packet.source_deltas,
        grounding=packet.grounding, open_questions=packet.open_questions,
        no_change=packet.no_change)
    return _finish(ctx, runner, proposal)


def cmd_history(args) -> int:
    for h in gitops.history(WORK_KB):
        print(f"{h['commit'][:12]}  {h['subject']}")
    return 0


# --- helpers ------------------------------------------------------------------------

def _require_kb() -> None:
    if not WORK_KB.exists():
        print("no working KB — run `epr init` first", file=sys.stderr)
        raise SystemExit(1)


def _start(pr_id: str, title: str, trigger: Trigger, effort: str) -> PRContext:
    base = gitops.start_pr(WORK_KB, pr_id)
    ctx = PRContext(work_kb=WORK_KB, run_dir=RUNS / pr_id, pr_id=pr_id,
                    title=title, trigger=trigger, effort=EFFORT[effort],
                    base_commit=base)
    ctx.run_dir.mkdir(parents=True, exist_ok=True)
    return ctx


def _runner(args, ctx: PRContext):
    if args.runner == "manual":
        return resolve_runner("manual", run_dir=ctx.run_dir)
    if args.runner == "fake":
        return resolve_runner("fake", golden_dir=ctx.run_dir / "golden")
    return resolve_runner(args.runner)


def _finish(ctx: PRContext, runner, proposal) -> int:
    raw_dir = WORK_KB / "sources" / "raw"
    packet = pipeline.run_review(ctx, runner, proposal,
                                 raw_dir=raw_dir if raw_dir.exists() else None)
    path = gitops.write_packet(WORK_KB, packet)
    gitops.commit_all(WORK_KB, f"packet for {ctx.pr_id}")
    _summarize(packet)
    print(f"\npacket: {path}\nnext: epr decide {ctx.pr_id} "
          f"merge|narrow|request_changes|open_issue")
    return 0


def _summarize(p: Packet) -> None:
    print(f"\n━━ Epistemic PR {p.pr_id} ━━ {p.title}")
    print(f"effort {p.effort.tier} · suggested: {p.suggested_disposition.upper()}")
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


def _resolve_target(spec: str) -> tuple[str, str]:
    base_kb = kbmod.load(WORK_KB)
    m = re.match(r"^(claim|source|topic):(.+)$", spec)
    if m and base_kb.get(m.group(1), m.group(2)):
        return m.group(1), m.group(2)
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
    path = WORK_KB / ".epistemic" / "packets" / f"{pr_id}.json"
    if not path.exists():
        raise SystemExit(f"no packet for {pr_id}")
    return Packet.model_validate_json(path.read_text())


if __name__ == "__main__":
    raise SystemExit(main())
