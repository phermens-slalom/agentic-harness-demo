"""agentic-bootstrap: stage 1 `new`, stage 2 `check`, stage 3 `plan`, and `automations` (R8)."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from dataclasses import asdict
from pathlib import Path

from .. import automations
from . import security_harness, template, terraform_plan
from .spec import AgentSpec


def _automations(args: argparse.Namespace) -> int:
    """`automations check` validates the definitions. `automations fire` only ever dry-runs until R2."""
    try:
        registry = automations.load()
    except (ValueError, TypeError, OSError) as e:
        print(f"automations: {e}", file=sys.stderr)
        return 1
    if args.action == "check":
        on = [a.name for a in registry.automations if a.enabled]
        print(f"{len(registry.automations)} automation(s) valid; enabled: {', '.join(on) or 'none'}")
        return 0
    if args.schedule is not None:
        targets = registry.due(args.schedule)
        if not targets:
            print(f"no enabled automation has the schedule {args.schedule!r}; nothing to do")
            return 0
    else:
        found = registry.get(args.name)
        if found is None:
            print(f"automations: no automation named {args.name!r}", file=sys.stderr)
            return 2
        targets = [found]
    payload = None
    guard = None
    if args.payload is not None:
        payload = json.loads(args.payload.read_text(encoding="utf-8"))
        if not isinstance(payload, dict):
            print("automations: the payload must be a JSON object", file=sys.stderr)
            return 2
        try:
            from ..control_plane.nodes.input_guard import InputGuard
            from ..factory.adapters.sunglasses_scanner import SunglassesScanner

            guard = InputGuard.load(SunglassesScanner())
        except ImportError:
            print(
                "automations: scanning a payload needs the guard extra: pip install '.[guard]'",
                file=sys.stderr,
            )
            return 2
    code = 0
    for a in targets:
        # TODO(R2): a live run needs the real GitHubPort. Until then there is none, so nothing can be created.
        for r in asyncio.run(automations.fire(a, None, payload=payload, guard=guard, dry_run=True)):
            where = f" repo={r.repo}" if r.repo else ""
            shadow = f" shadow_hit={','.join(r.rule_ids) or 'yes'}" if r.guard_shadow_hit else ""
            print(
                f"[dry-run] automation={r.automation}{where} status={r.status.value}{shadow} {r.reason}".rstrip()
            )
            if r.rendered:
                if not r.open_check:
                    print("  open-issue check: not made (dry-run, TODO(R2))")
                print(
                    f"  labels: {', '.join(r.rendered.labels)}\n  title: {r.rendered.title}\n---\n{r.rendered.body}\n---"
                )
            code |= 0 if r.ok else 1
    return code


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="agentic-bootstrap")
    sub = ap.add_subparsers(dest="cmd", required=True)
    n = sub.add_parser("new", help="stage 1: render an agent repo from the template")
    n.add_argument("spec", type=Path)
    n.add_argument("dest", type=Path)
    c = sub.add_parser("check", help="stage 2: harness-specific policy checks; non-zero exit on findings")
    c.add_argument("repo", type=Path)
    p = sub.add_parser("plan", help="stage 3: ordered workload PR plan as JSON")
    p.add_argument("spec", type=Path)
    au = sub.add_parser("automations", help="validate automations, or fire the ones due (dry-run until R2)")
    au.add_argument("action", choices=["check", "fire"])
    which = au.add_mutually_exclusive_group()
    which.add_argument("--schedule", help="fire the enabled automations with this exact cron string")
    which.add_argument("--name", help="fire one automation by name")
    au.add_argument("--payload", type=Path, help="alert payload (JSON object) for an alert automation")
    a = ap.parse_args(argv)
    if a.cmd == "automations" and a.action == "fire" and a.schedule is None and a.name is None:
        ap.error("automations fire needs --schedule or --name")

    if a.cmd == "new":
        files = template.render(AgentSpec.load(a.spec), a.dest)
        print(f"wrote {len(files)} files to {a.dest}")
    elif a.cmd == "automations":
        return _automations(a)
    elif a.cmd == "check":
        report = security_harness.scan(a.repo)
        print(report.to_markdown())
        return 0 if report.ok else 1
    else:
        spec = AgentSpec.load(a.spec)
        if problems := spec.validate():
            print("\n".join(problems), file=sys.stderr)
            return 1
        print(json.dumps([asdict(x) for x in terraform_plan.plan_prs(spec)], indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
