"""Interfaces the workflow depends on. Real implementations live in adapters/
(ADK + Gemini, Cloud Run sandbox, GitHub App); fakes are used for tests/evals.
Keeping the workflow behind these ports lets you swap the coding agent
(GitHub Copilot by default; Cloud Run sandbox optional) or the model without touching
orchestration."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Protocol, TypeVar

from pydantic import BaseModel

from .evidence import EvidenceV1
from .inventory import AgentInventoryEntry
from .models import (
    BuildResult,
    GateResult,
    Issue,
    Plan,
    PolicySource,
    PRSnapshot,
    ReviewResult,
    ScanVerdict,
    TriageResult,
)

T = TypeVar("T", bound=BaseModel)


class StructuredLLM(Protocol):
    """One structured model call. Raises pydantic.ValidationError when the reply does not match."""

    async def ask(self, role: str, model: str, instruction: str, prompt: str, schema: type[T]) -> T: ...


class Triager(Protocol):
    async def triage(self, issue: Issue) -> TriageResult: ...


class Planner(Protocol):
    """`context` is size-capped, input-guard-scanned repo context (AGENTS.md, file tree, named files)."""

    async def plan(self, issue: Issue, triage: TriageResult, context: str = "") -> Plan: ...


class GitHubPort(Protocol):
    """The slice of GitHub (via the GitHub App, never a personal token) the builder needs."""

    async def assign_to_copilot(
        self, repo: str, issue_number: int, instructions: str, custom_agent: str | None = None
    ) -> int:
        """Hand the issue to the Copilot coding agent; return the PR number it opens.

        `custom_agent` names a repo custom agent profile (`.github/agents/<name>.agent.md`)."""

    async def comment(self, repo: str, pr_number: int, body: str) -> None:
        """Comment on the PR (Copilot picks up review feedback from comments)."""

    async def wait_for_checks(self, repo: str, pr_number: int) -> PRSnapshot:
        """Block until the PR's required checks finish; return files, size and results."""

    async def read_file(self, repo: str, path: str, ref: str | None = None) -> str | None:
        """Read one file from the default branch (or `ref`); None if it does not exist.
        Read-only: the GitHub App needs contents:read for this and nothing more."""

    async def list_files(self, repo: str, ref: str | None = None) -> list[str]:
        """Repo-relative file paths on the default branch (or `ref`)."""

    async def create_issue(self, repo: str, title: str, body: str, labels: list[str]) -> int:
        """Open an issue with exactly these labels; return its number. Used only by automations (R8, D-18).
        TODO(R2): the real client needs issues:write on the GitHub App, and nothing else for this call."""

    async def find_open_issues(self, repo: str, label: str) -> list[int]:
        """Numbers of open issues carrying `label`. Raises if it cannot tell: automations then skip.
        TODO(R2): count only issues the harness's GitHub App opened, because anyone with triage access can
        add an `automation:<name>` label and would otherwise stop an automation firing."""


class RequesterAccess(Protocol):
    """Trusted repository access lookup for an authenticated human issue author.

    Implementations must verify both the author's human identity and current access to the exact
    repository. They must raise an error if access cannot be determined, rather than guess.
    """

    def has_access(self, repo: str, requester: str) -> bool: ...


class Builder(Protocol):
    """Runs the coding agent; ends with a PR whose checks have finished.
    `feedback` carries CI failures or review findings from the last loop."""

    async def build(self, issue: Issue, plan: Plan, feedback: str | None) -> BuildResult: ...


class Reviewer(Protocol):
    async def review(
        self, issue: Issue, plan: Plan, build: BuildResult, context: str = ""
    ) -> ReviewResult: ...


class HumanGate(Protocol):
    """HITL breakpoint. In production this pauses the workflow until a human acts."""

    async def approve_plan(self, issue: Issue, plan: Plan) -> bool: ...
    async def notify(self, issue: Issue, message: str) -> None: ...


class InputScanner(Protocol):
    """Deterministic scan of untrusted text before an LLM reads it (defence in depth: it narrows what
    reaches the model; it never replaces the merge gate or human approval). May raise on failure."""

    def scan(self, text: str, channel: str) -> ScanVerdict: ...


class DecisionPort(Protocol):
    """Reference implementation -> control plane: "here is the build and its review; what is the decision?"

    Answered by deterministic code, never a model. Stage-aware decisions come with CP4; today the one stage
    asked about is the merge gate.
    """

    def decide(
        self,
        build: BuildResult,
        review: ReviewResult,
        *,
        builder_id: str = "builder-agent",
        egress_hosts: Sequence[str] = (),
    ) -> GateResult: ...


class PolicyPort(Protocol):
    """The declared policy, read-only. The control plane implements it; callers never write policy."""

    def source(self) -> PolicySource: ...

    def document(self, name: str) -> Mapping[str, Any]:
        """One validated policy file by name, for example `risk_tiers.yaml`. Raises KeyError for an unknown name."""
        ...


class AuditPort(Protocol):
    """Control plane -> ledger: write one evidence record, insert-only (CP2, D-07).

    There is no update and no delete: a correction is a new record whose `supersedes` points at the old one.
    Raises `AuditWriteError` when the record was not stored; the caller decides what that blocks (D-01: a gate
    decision fails closed).
    """

    def write(self, record: EvidenceV1, /) -> None: ...


class InventoryPort(Protocol):
    """The declared agent inventory, read-only (CP3). The control plane implements it; callers never write it.

    A change to an entry is a reviewed, tier-3 PR to `policy/inventory/`. Nothing here sets an approver: the
    merge gate does not read the inventory, and the lane is a declaration only (D-16 stays DP8).
    """

    def get(self, agent_id: str) -> AgentInventoryEntry | None:
        """One agent's validated record, or None when the agent has no entry."""
        ...

    def list_ids(self) -> Sequence[str]:
        """The agent ids with an entry, sorted."""
        ...
