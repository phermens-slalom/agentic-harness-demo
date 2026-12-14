"""Strict schemas for the core policy files, plus the shared base model and constants."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    StrictBool,
    StrictInt,
    StrictStr,
)

POLICY_DIR = Path(__file__).resolve().parents[3] / "policy"
TEMPLATE_WORKFLOW = (
    Path(__file__).resolve().parents[3] / "agent-template" / ".github" / "workflows" / "agent-checks.yml"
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
