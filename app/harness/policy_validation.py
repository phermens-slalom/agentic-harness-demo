"""Strict schemas and cross-file checks for the repository's policy YAML."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Literal

import yaml
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StrictInt,
    StrictStr,
    ValidationError,
    field_validator,
    model_validator,
)

POLICY_DIR = Path(__file__).resolve().parents[2] / "policy"
TEMPLATE_WORKFLOW = (
    Path(__file__).resolve().parents[2] / "agent-template" / ".github" / "workflows" / "agent-checks.yml"
)
KNOWN_WORKFLOWS = {"issue_to_merge"}
# Every surface the workflow scans. A surface missing from input_guard.yaml is silently not scanned.
GUARD_SURFACES = {
    "issue",
    "build_feedback",
    "review_feedback",
    "pr_comment",
    "repo_context",
    "agent_problem",
    "alert",
}
RACI_VALUES = {"", "R", "A", "C", "I", "R/A", "approves"}


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Phase(StrictModel):
    plan_approval: Literal["always", "tier_at_least_2"]
    auto_merge_tiers: list[StrictInt]


class RiskRule(StrictModel):
    name: StrictStr
    tier: StrictInt
    paths: list[StrictStr]
    approvers: list[StrictStr] = []


class Limits(StrictModel):
    max_lines_for_tier_1: StrictInt
    max_lines_any_tier: StrictInt


class RiskTiers(StrictModel):
    default_tier: StrictInt
    phase: StrictInt
    phases: dict[int, Phase]
    base_approvers: list[StrictStr]
    required_checks: list[StrictStr]
    rules: list[RiskRule]
    limits: Limits


class RaciActivity(StrictModel):
    name: StrictStr
    app_team: StrictStr
    ai_governance: StrictStr
    platform_team: StrictStr
    security: StrictStr
    product_owner: StrictStr
    architecture: StrictStr


class Raci(StrictModel):
    roles: list[StrictStr]
    activities: list[RaciActivity]


class WorkflowStage(StrictModel):
    id: StrictStr
    title: StrictStr
    steps: list[StrictInt]
    kind: Literal[
        "deterministic",
        "non_deterministic",
        "mixed",
        "deterministic_checks_on_non_deterministic_output",
    ]
    raises: StrictStr
    approves: list[StrictStr]
    gates: list[Literal["person", "check"]]
    nodes: list[StrictStr]
    harness: StrictStr


class GoldenWorkflow(StrictModel):
    stages: list[WorkflowStage]


class Budgets(StrictModel):
    max_build_iterations: StrictInt
    max_tokens_per_task: StrictInt


class RepoContext(StrictModel):
    max_files: StrictInt
    max_bytes_per_file: StrictInt
    max_total_bytes: StrictInt
    max_tree_entries: StrictInt
    deny_paths: list[StrictStr]


class Routing(StrictModel):
    routes: dict[StrictStr, StrictStr]
    budgets: Budgets
    repo_context: RepoContext
    skills: dict[StrictStr, list[StrictStr]]


class LockedSkill(StrictModel):
    sha256: StrictStr
    capabilities: list[Literal["instructions"]]
    owner: StrictStr


class SkillsLock(StrictModel):
    source: StrictStr
    revision: StrictStr
    skills: dict[StrictStr, LockedSkill]


class Residency(StrictModel):
    allowed_locations: list[StrictStr]
    known_gaps: list[StrictStr]


class ModelArmorPolicy(StrictModel):
    require_outside_local: StrictBool


class InputGuard(StrictModel):
    enabled: StrictBool
    mode: Literal["shadow", "enforce"]
    fail_closed: StrictBool
    surfaces: dict[StrictStr, StrictStr]
    model_armor: ModelArmorPolicy


# ---- Automations (R8, D-18): a schedule or an alert may only open an issue ----------------------------

AUTOMATION_SLUG = re.compile(r"[a-z][a-z0-9-]{0,39}")  # becomes the label automation:<slug> (50-char limit)
ALERT_SOURCE = re.compile(r"[a-z][a-z0-9_]{0,39}")
ALERT_FIELD = re.compile(r"[a-z][a-z0-9_]{0,39}")
REPO_NAME = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")  # exact owner/name, no globs
PLACEHOLDER = re.compile(r"\{\{(.*?)\}\}")
ALERT_PLACEHOLDER = re.compile(r"\s*alert\.([a-z][a-z0-9_]*)\s*")
AUTOMATION_LABEL_PREFIX = "automation:"
# What an automation must never set (SPEC section 5.4 forbids per-run overrides). Anything else unknown is
# rejected too, but these get a clear message.
FORBIDDEN_OVERRIDES = (
    "model",
    "skills",
    "budgets",
    "phase",
    "tier",
    "approvers",
    "labels",
    "route_label",
    "enabled",
    "repos",
    "trigger",
)
_CRON_RANGES = [(0, 59), (0, 23), (1, 31), (1, 12), (0, 6)]  # minute hour day-of-month month day-of-week


def validate_cron(expr: str) -> None:
    """Strict 5-field numeric cron (UTC). Raises ValueError. Names (MON, JAN) are not accepted.

    The minute must be one number, so an automation can fire at most hourly. That is a conservative
    starting value: TODO(AI governance team) confirm it. R5's caps stay the real limit on volume.
    """
    fields = expr.split(" ")
    if len(fields) != 5 or any(not f for f in fields):
        raise ValueError(
            f"schedule {expr!r}: expected 5 space-separated fields (minute hour day month weekday)"
        )
    for field, (lo, hi) in zip(fields, _CRON_RANGES, strict=True):
        for part in field.split(","):
            base, slash, step = part.partition("/")
            if slash and not re.fullmatch(r"[1-9][0-9]*", step):
                raise ValueError(f"schedule {expr!r}: bad step in {part!r}")
            if base == "*":
                continue
            m = re.fullmatch(r"([0-9]+)(?:-([0-9]+))?", base)
            if not m:
                raise ValueError(f"schedule {expr!r}: {part!r} is not a number, range or *")
            a, b = int(m[1]), int(m[2] if m[2] is not None else m[1])
            if not (lo <= a <= b <= hi):
                raise ValueError(f"schedule {expr!r}: {part!r} is outside {lo}-{hi}")
    if not re.fullmatch(r"[0-9]+", fields[0]):
        raise ValueError(f"schedule {expr!r}: the minute must be a single number (at most hourly)")


class AutomationLimits(StrictModel):
    max_title_chars: StrictInt = Field(gt=0)
    max_body_chars: StrictInt = Field(gt=0)
    max_alert_field_chars: StrictInt = Field(gt=0)


class AutomationTrigger(StrictModel):
    schedule: StrictStr | None = None
    alert: StrictStr | None = None

    @model_validator(mode="after")
    def _exactly_one(self) -> AutomationTrigger:
        if (self.schedule is None) == (self.alert is None):
            raise ValueError("trigger needs exactly one of schedule or alert")
        if self.schedule is not None:
            validate_cron(self.schedule)
        if self.alert is not None and not ALERT_SOURCE.fullmatch(self.alert):
            raise ValueError(f"alert source {self.alert!r} must be a lowercase slug (a-z, 0-9, _)")
        return self


class Automation(StrictModel):
    name: StrictStr
    description: StrictStr
    enabled: StrictBool
    trigger: AutomationTrigger
    repos: list[StrictStr] = Field(min_length=1)
    route_label: StrictStr
    max_open_issues: StrictInt = Field(default=1, ge=1)
    alert_fields: list[StrictStr] = []

    @model_validator(mode="after")
    def _check(self) -> Automation:
        if not AUTOMATION_SLUG.fullmatch(self.name):
            raise ValueError(
                f"name {self.name!r} must be a lowercase slug (a-z, 0-9, -), at most 40 characters"
            )
        if len(set(self.repos)) != len(self.repos) or not all(REPO_NAME.fullmatch(r) for r in self.repos):
            raise ValueError(f"{self.name}: repos must be unique exact owner/name values (no wildcards)")
        if self.route_label.startswith(AUTOMATION_LABEL_PREFIX):
            raise ValueError(f"{self.name}: route_label must be an agent:* route label")
        fields = self.alert_fields
        if self.trigger.schedule is not None and fields:
            raise ValueError(f"{self.name}: alert_fields is only for alert triggers")
        if self.trigger.alert is not None and not fields:
            raise ValueError(f"{self.name}: an alert trigger must list the alert_fields it allows")
        if len(set(fields)) != len(fields) or not all(ALERT_FIELD.fullmatch(f) for f in fields):
            raise ValueError(f"{self.name}: alert_fields must be unique lowercase names")
        return self


class AutomationRegistry(StrictModel):
    limits: AutomationLimits
    automations: list[Automation]

    @field_validator("automations")
    @classmethod
    def _unique_names(cls, items: list[Automation]) -> list[Automation]:
        names = [a.name for a in items]
        dupes = sorted({n for n in names if names.count(n) > 1})
        if dupes:
            raise ValueError(f"duplicate automation name(s): {', '.join(dupes)}")
        return items


class AutomationTemplate(StrictModel):
    """Frontmatter of policy/automations/<name>.md. Only a name and an issue title: nothing else may be set."""

    name: StrictStr
    title: StrictStr


def parse_automation_template(path: Path) -> tuple[AutomationTemplate, str]:
    """Split `---` YAML frontmatter from the body and validate it. Overrides are named in the error."""
    text = path.read_text(encoding="utf-8")
    m = re.match(r"---\r?\n(.*?)\r?\n---\r?\n?(.*)\Z", text, re.DOTALL)
    if not m:
        raise ValueError(f"{path}: must start with a --- YAML frontmatter block")
    meta = yaml.safe_load(m[1])
    if not isinstance(meta, dict):
        raise TypeError(f"{path}: frontmatter must be a YAML mapping")
    for key in meta:
        if key in FORBIDDEN_OVERRIDES:
            raise ValueError(f"{path}: an automation cannot set {key!r}; it may only open an issue (D-18)")
    try:
        return AutomationTemplate.model_validate(meta), m[2].strip()
    except ValidationError as exc:
        raise ValueError(f"{path}: invalid automation template: {exc}") from exc


def placeholder_fields(text: str, where: str) -> set[str]:
    """Names used as {{ alert.<name> }}. Any other {{ ... }} is an error, never silently left in the issue."""
    found: set[str] = set()
    for m in PLACEHOLDER.finditer(text):
        a = ALERT_PLACEHOLDER.fullmatch(m[1])
        if not a:
            raise ValueError(
                f"{where}: unknown placeholder {m[0]!r}; only '{{{{ alert.<field> }}}}' is allowed"
            )
        found.add(a[1])
    return found


def validate_automations(policy_dir: Path, registry: dict, routes: set[str]) -> None:
    """Cross-checks for the registry: routes, template files, placeholders and size caps."""
    limits = registry["limits"]
    template_dir = policy_dir / "automations"
    listed = {a["name"] for a in registry["automations"]}
    on_disk = {p.stem for p in template_dir.glob("*.md")} if template_dir.is_dir() else set()
    if orphans := sorted(on_disk - listed):
        raise ValueError(
            f"automation template(s) not in automations.yaml (never enabled silently): {orphans}"
        )
    for a in registry["automations"]:
        name = a["name"]
        if a["route_label"] not in routes:
            raise ValueError(
                f"automation {name}: route_label {a['route_label']!r} is not in routing.yaml routes"
            )
        path = template_dir / f"{name}.md"
        if not path.is_file():
            raise ValueError(f"automation {name}: missing template policy/automations/{name}.md")
        meta, body = parse_automation_template(path)
        if meta.name != name:
            raise ValueError(f"{path}: frontmatter name {meta.name!r} must equal the file name {name!r}")
        if len(meta.title) > limits["max_title_chars"] or len(body) > limits["max_body_chars"]:
            raise ValueError(f"{path}: title or body is over the limits in automations.yaml")
        used = placeholder_fields(meta.title, str(path)) | placeholder_fields(body, str(path))
        if unlisted := sorted(used - set(a["alert_fields"])):
            raise ValueError(f"{path}: placeholder(s) not in this automation's alert_fields: {unlisted}")


class CapabilityApprovers(StrictModel):
    model: list[StrictStr]
    host: list[StrictStr]
    undeclared_host: list[StrictStr]
    region: list[StrictStr]
    data_store: list[StrictStr]
    dependency: list[StrictStr]
    tool_protocol: list[StrictStr]


class Capabilities(StrictModel):
    ignore_paths: list[StrictStr]
    allowed_models: list[StrictStr]
    allowed_hosts: list[StrictStr]
    allowed_regions: list[StrictStr]
    allowed_data_stores: list[Literal["bigquery", "firestore", "spanner", "gcs", "memory_bank"]]
    allowed_dependencies: list[StrictStr]
    approvers: CapabilityApprovers


class ReviewChecklist(StrictModel):
    items: list[StrictStr]


SCHEMAS: dict[str, type[BaseModel]] = {
    "risk_tiers.yaml": RiskTiers,
    "raci.yaml": Raci,
    "golden_workflow.yaml": GoldenWorkflow,
    "routing.yaml": Routing,
    "residency.yaml": Residency,
    "input_guard.yaml": InputGuard,
    "review_checklist.yaml": ReviewChecklist,
    "capabilities.yaml": Capabilities,
    "skills.lock.yaml": SkillsLock,
    "automations.yaml": AutomationRegistry,
}


def load_policy_file(path: Path, schema: type[BaseModel]) -> dict:
    """Load one YAML policy file and validate its shape, rejecting unknown keys."""
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise TypeError(f"{path}: expected a YAML mapping")
    try:
        return schema.model_validate(data).model_dump()
    except ValidationError as exc:
        raise ValueError(f"{path}: invalid policy: {exc}") from exc


def _read(directory: Path, filename: str) -> dict:
    return load_policy_file(directory / filename, SCHEMAS[filename])


def validate_policy_directory(directory: Path | None = None) -> None:
    """Validate all policy files and the role, check, and route references between them."""
    policy_dir = directory or POLICY_DIR
    files = {name: _read(policy_dir, name) for name in SCHEMAS}
    roles = set(files["raci.yaml"]["roles"])
    used_roles = set(files["risk_tiers.yaml"]["base_approvers"])
    for rule in files["risk_tiers.yaml"]["rules"]:
        used_roles.update(rule["approvers"])
    used_roles.update(r for roles_ in files["capabilities.yaml"]["approvers"].values() for r in roles_)
    for stage in files["golden_workflow.yaml"]["stages"]:
        used_roles.add(stage["raises"])
        used_roles.update(stage["approves"])
    unknown_roles = sorted(used_roles - roles)
    if unknown_roles:
        raise ValueError(f"policy references unknown RACI role(s): {', '.join(unknown_roles)}")

    check_workflow = TEMPLATE_WORKFLOW
    if directory is not None:
        check_workflow = directory.parent / "agent-template" / ".github" / "workflows" / "agent-checks.yml"
    jobs_data = yaml.safe_load(check_workflow.read_text(encoding="utf-8"))
    job_names = set((jobs_data or {}).get("jobs", {}))
    missing_jobs = sorted(set(files["risk_tiers.yaml"]["required_checks"]) - job_names)
    if missing_jobs:
        raise ValueError(f"required checks missing from agent-checks.yml jobs: {', '.join(missing_jobs)}")

    outside_residency = sorted(
        set(files["capabilities.yaml"]["allowed_regions"]) - set(files["residency.yaml"]["allowed_locations"])
    )
    if outside_residency:
        raise ValueError(
            "capabilities.yaml allowed_regions not in residency.yaml allowed_locations: "
            + ", ".join(outside_residency)
        )

    lock = files["skills.lock.yaml"]
    named = {n for names in files["routing.yaml"]["skills"].values() for n in names}
    unpinned = sorted(named - set(lock["skills"]))
    if unpinned:
        raise ValueError(f"routing.yaml skills not pinned in skills.lock.yaml: {', '.join(unpinned)}")
    if lock["skills"] and not re.fullmatch(r"[0-9a-f]{40}", lock["revision"]):
        raise ValueError(
            "skills.lock.yaml revision must be a full 40-character commit SHA, not a floating ref"
        )
    for skill_name, skill in lock["skills"].items():
        if not re.fullmatch(r"[0-9a-f]{64}", skill["sha256"]):
            raise ValueError(f"skills.lock.yaml {skill_name}: sha256 must be 64 hex characters")
        if skill["owner"] not in roles:
            raise ValueError(f"policy references unknown RACI role(s): {skill['owner']}")

    unscanned = sorted(GUARD_SURFACES - set(files["input_guard.yaml"]["surfaces"]))
    if unscanned:
        raise ValueError(f"input_guard.yaml surfaces missing (would not be scanned): {', '.join(unscanned)}")

    route_targets = set(files["routing.yaml"]["routes"].values())
    unknown_targets = sorted(route_targets - KNOWN_WORKFLOWS)
    if unknown_targets:
        raise ValueError(f"routing references unknown workflow(s): {', '.join(unknown_targets)}")

    validate_automations(policy_dir, files["automations.yaml"], set(files["routing.yaml"]["routes"]))

    for row in files["raci.yaml"]["activities"]:
        accountable = [v for k, v in row.items() if k != "name" and v in ("A", "R/A")]
        if len(accountable) != 1:
            raise ValueError(f"RACI row {row['name']!r}: needs exactly one A, has {len(accountable)}")
        invalid = sorted({v for k, v in row.items() if k != "name" and v not in RACI_VALUES})
        if invalid:
            raise ValueError(f"RACI row {row['name']!r}: invalid value(s) {invalid}")

    phase = files["risk_tiers.yaml"]["phase"]
    if phase not in files["risk_tiers.yaml"]["phases"]:
        raise ValueError(f"risk_tiers.yaml: active phase {phase} is not defined")
