"""Automations (R8, D-18): a schedule or an alert may only open a GitHub issue.

An automation renders one issue with exactly two labels, its `agent:*` route label and `automation:<name>`,
and hands it to the GitHub port. It cannot set a model, skills, budgets, phase, tier, approvers or any other
label, and the issue it opens is treated exactly like one a person raised: the input guard, routing, triage,
plan approval, merge gate and approvers all still apply. See docs/tech/AUTOMATIONS.md.

Scheduling is a string match, not a cron engine: GitHub runs the workflow at the times in its `on.schedule`
and tells us which cron string fired (`github.event.schedule`). Alert payloads are untrusted: only the
automation's `alert_fields` are used, each size-capped, flattened to one line and shown in a code span, and
the allowlisted text is scanned by the input guard (surface `alert`) before anything is rendered.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

from ..control_plane.nodes.input_guard import InputGuard
from ..control_plane.policy import POLICY_DIR
from ..control_plane.policy_validation import (
    PLACEHOLDER,
    AutomationRegistry,
    Routing,
    load_policy_file,
    parse_automation_template,
    validate_automations,
)
from ..ports import GitHubPort

LABEL_PREFIX = "automation:"
MISSING = "(missing)"


@dataclass(frozen=True)
class AutomationDef:
    name: str
    description: str
    enabled: bool
    schedule: str | None
    alert: str | None
    repos: tuple[str, ...]
    route_label: str
    max_open_issues: int
    alert_fields: tuple[str, ...]
    title: str
    body: str
    max_title_chars: int
    max_body_chars: int
    max_alert_field_chars: int

    @property
    def provenance_label(self) -> str:
        return f"{LABEL_PREFIX}{self.name}"


@dataclass(frozen=True)
class Rendered:
    title: str
    body: str
    labels: tuple[str, ...]  # always exactly (route label, provenance label)


class FireStatus(str, Enum):
    CREATED = "created"
    DRY_RUN = "dry_run"  # would have been created
    SKIPPED_DISABLED = "skipped_disabled"
    SKIPPED_OPEN = "skipped_open"
    BLOCKED = "blocked"  # the alert payload was refused (guard, no guard, or a bad request)
    FAILED = "failed"  # the port raised; nothing is retried here


@dataclass
class FireResult:
    """What happened for one repo. `reason` is a category or rule ids, never payload text."""

    automation: str
    repo: str
    status: FireStatus
    reason: str = ""
    issue_number: int | None = None
    rendered: Rendered | None = None
    guard_shadow_hit: bool = False
    rule_ids: tuple[str, ...] = ()
    open_check: bool = True  # False = the open-issue lookup was not made (dry-run with no port)

    @property
    def ok(self) -> bool:
        return self.status not in (FireStatus.BLOCKED, FireStatus.FAILED)


@dataclass
class Registry:
    automations: list[AutomationDef] = field(default_factory=list)

    def get(self, name: str) -> AutomationDef | None:
        return next((a for a in self.automations if a.name == name), None)

    def enabled_schedules(self) -> set[str]:
        return {a.schedule for a in self.automations if a.enabled and a.schedule}

    def due(self, cron: str) -> list[AutomationDef]:
        """Enabled schedule automations whose cron string is exactly `cron` (github.event.schedule)."""
        return [a for a in self.automations if a.enabled and a.schedule == cron]


def load(policy_dir: Path | None = None) -> Registry:
    """Load and validate the registry and every template. Raises ValueError on anything out of shape."""
    directory = policy_dir or POLICY_DIR
    data = load_policy_file(directory / "automations.yaml", AutomationRegistry)
    routes = set(load_policy_file(directory / "routing.yaml", Routing)["routes"])
    validate_automations(directory, data, routes)
    limits = data["limits"]
    out = []
    for a in data["automations"]:
        meta, body = parse_automation_template(directory / "automations" / f"{a['name']}.md")
        out.append(
            AutomationDef(
                name=a["name"],
                description=a["description"],
                enabled=a["enabled"],
                schedule=a["trigger"]["schedule"],
                alert=a["trigger"]["alert"],
                repos=tuple(a["repos"]),
                route_label=a["route_label"],
                max_open_issues=a["max_open_issues"],
                alert_fields=tuple(a["alert_fields"]),
                title=meta.title,
                body=body,
                max_title_chars=limits["max_title_chars"],
                max_body_chars=limits["max_body_chars"],
                max_alert_field_chars=limits["max_alert_field_chars"],
            )
        )
    return Registry(out)


def _allowlisted(a: AutomationDef, payload: dict) -> dict[str, str]:
    """Only the automation's alert_fields, scalar values only, each cut to the size cap. Not yet cleaned."""
    out: dict[str, str] = {}
    for name in a.alert_fields:
        value = payload.get(name)
        if isinstance(value, str | int | float | bool):
            out[name] = str(value)[: a.max_alert_field_chars]
    return out


def _clean(value: str) -> str:
    """One line, printable characters only, no backticks: safe inside an inline code span."""
    printable = "".join(ch if ch.isprintable() else " " for ch in value)
    return " ".join(printable.replace("`", "'").split())


def render(a: AutomationDef, payload: dict | None = None) -> Rendered:
    """Fill the template. Labels come only from the definition. Payload text can fill placeholders and nothing else:
    substitution is one pass, so a payload that contains `{{ alert.x }}` is not expanded again."""
    values = {k: _clean(v) for k, v in _allowlisted(a, payload or {}).items()}

    def fill(text: str) -> str:
        def one(m):
            field_name = m[1].strip().removeprefix("alert.").strip()
            return f"`{values.get(field_name) or MISSING}`"

        return PLACEHOLDER.sub(one, text)

    title = " ".join(fill(a.title).split())[: a.max_title_chars]
    body = fill(a.body)[: a.max_body_chars]
    return Rendered(title, body, (a.route_label, a.provenance_label))


async def fire(
    a: AutomationDef,
    port: GitHubPort | None,
    *,
    payload: dict | None = None,
    guard: InputGuard | None = None,
    dry_run: bool = True,
) -> list[FireResult]:
    """Fire one automation for each of its repos. Dry-run (the default) renders and checks but creates nothing.

    `port` may be None only in a dry-run: the open-issue lookup is then skipped and the result says so.
    """
    if not a.enabled:
        return [FireResult(a.name, "", FireStatus.SKIPPED_DISABLED, "automation is disabled")]
    shadow_hit, rule_ids = False, ()
    if a.alert is not None:
        if payload is None:
            return [FireResult(a.name, "", FireStatus.BLOCKED, "alert automation fired without a payload")]
        if guard is None:
            # Alert text is untrusted and no one has read it. Stricter than the workflow: refuse, don't skip the scan.
            return [
                FireResult(a.name, "", FireStatus.BLOCKED, "alert payload cannot be scanned: no input guard")
            ]
        text = "\n".join(_allowlisted(a, payload).values())
        g = await asyncio.to_thread(guard.check, "alert", text)
        shadow_hit, rule_ids = g.shadow_hit, g.rule_ids
        if not g.ok:
            return [FireResult(a.name, "", FireStatus.BLOCKED, g.reason, rule_ids=rule_ids)]
    elif payload is not None:
        return [FireResult(a.name, "", FireStatus.BLOCKED, "a payload was given to a schedule automation")]
    rendered = render(a, payload)
    results = []
    for repo in a.repos:
        r = FireResult(a.name, repo, FireStatus.DRY_RUN, rendered=rendered, guard_shadow_hit=shadow_hit)
        r.rule_ids = rule_ids
        if port is None:
            r.open_check = False
        else:
            try:
                open_now = await port.find_open_issues(repo, a.provenance_label)
            except Exception as e:  # noqa: BLE001 - can't tell if one is open: skip rather than open a duplicate
                r.status, r.reason = FireStatus.FAILED, f"open-issue lookup failed ({type(e).__name__})"
                results.append(r)
                continue
            if len(open_now) >= a.max_open_issues:
                r.status, r.reason = (
                    FireStatus.SKIPPED_OPEN,
                    f"{len(open_now)} open (limit {a.max_open_issues})",
                )
                results.append(r)
                continue
        if not dry_run:
            assert port is not None, "a live fire needs a port"
            try:
                r.issue_number = await port.create_issue(
                    repo, rendered.title, rendered.body, list(rendered.labels)
                )
                r.status = FireStatus.CREATED
            except Exception as e:  # noqa: BLE001 - report the category only; never retry blindly
                r.status, r.reason = FireStatus.FAILED, f"create_issue failed ({type(e).__name__})"
        results.append(r)
    return results
