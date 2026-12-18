"""Plain data types passed between workflow nodes. No framework imports here."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import NoReturn, SupportsIndex


class Decision(str, Enum):
    AUTO_MERGE = "auto_merge"
    HUMAN_APPROVAL = "human_approval"
    REJECT_TO_PLANNING = "reject_to_planning"
    ESCALATED = "escalated"
    IGNORED = "ignored"


@dataclass
class Issue:
    repo: str
    number: int
    title: str
    body: str
    labels: list[str] = field(default_factory=list)


class AdapterError(RuntimeError):
    """An adapter could not do its job safely (bad config, unpinned skill, unusable model output).
    The workflow escalates on it. Messages must never contain model output or repo content."""


class ProblemCategory(str, Enum):
    """Why an unattended agent says it cannot do its job properly. A fixed set, so the category is safe to
    put in an escalation reason or an exception message; the agent's own words never are."""

    MISSING_CONTEXT = "missing_context"
    AMBIGUOUS_OR_CONTRADICTORY_ISSUE = "ambiguous_or_contradictory_issue"
    OUT_OF_SCOPE = "out_of_scope"
    ENVIRONMENT_FAILURE = "environment_failure"
    OTHER = "other"


@dataclass
class AgentProblem:
    """A problem an agent reported instead of guessing. It can only add human involvement (see D-04's
    principle): it never skips a step, lowers a tier or changes approvers.

    `detail` is untrusted model text. Escalation reasons, notifications and exception messages use
    `category` only; `detail` reaches the trace only after an input-guard scan comes back clean."""

    category: ProblemCategory
    detail: str = ""


class AuditWriteError(AdapterError):
    """The ledger did not store a record. The message never contains record content."""


class AgentOutputError(AdapterError):
    """An LLM agent could not produce output matching its schema (after the one allowed retry).
    The workflow escalates; it never guesses at a partial result."""


@dataclass
class TriageResult:
    workflow: str | None  # from routing.yaml, None = not for the harness
    summary: str
    estimated_size: str  # "s" | "m" | "l"
    # Repo paths the issue names. Untrusted model output: the context builder validates them.
    files: list[str] = field(default_factory=list)
    problem: AgentProblem | None = None


@dataclass
class Plan:
    steps: list[str]
    acceptance_criteria: list[str]
    files: list[str] = field(default_factory=list)
    needs_human_approval: bool = False
    problem: AgentProblem | None = None


@dataclass
class BuildResult:
    pr_number: int | None
    changed_files: list[str]
    lines_changed: int
    ci_green: bool
    tokens_used: int = 0
    ci_summary: str = ""
    # Per required check (lint, tests, coverage, quality, evals_no_regression, secret_scan). The merge gate
    # requires every configured check to be explicitly green; an empty report is unknown.
    checks: dict[str, bool] = field(default_factory=dict)
    previous_paths: list[str] = field(default_factory=list)
    diff: str = ""
    # PR comment text from the GitHub client. Attacker-influenceable and read by the builder
    # (Copilot reads PR comments), so the workflow scans it before anything else happens.
    comments: list[str] = field(default_factory=list)

    @property
    def failing_checks(self) -> list[str]:
        return sorted(name for name, ok in self.checks.items() if not ok)

    @property
    def passed(self) -> bool:
        return self.ci_green and not self.failing_checks


@dataclass
class PRSnapshot:
    """What a GitHub client reports about a PR once its checks have finished."""

    pr_number: int
    changed_files: list[str]
    lines_changed: int
    checks: dict[str, bool]
    summary: str = ""
    previous_paths: list[str] = field(default_factory=list)
    diff: str = ""
    comments: list[str] = field(default_factory=list)


@dataclass
class ReviewResult:
    approved: bool
    blocking_findings: list[str] = field(default_factory=list)
    reviewer_id: str = "reviewer-agent"
    problem: AgentProblem | None = None


@dataclass
class ScanVerdict:
    """What an input scanner says about one piece of untrusted text. `complete=False` means part of
    the input was not read, which is never treated as clean."""

    blocked: bool
    complete: bool = True
    rule_ids: list[str] = field(default_factory=list)
    severity: str = "none"

    @property
    def clean(self) -> bool:
        return self.complete and not self.blocked


@dataclass
class TraceEvent:
    node: str
    detail: dict
    stage: str | None = None  # golden-workflow stage id, from policy/golden_workflow.yaml


_NO_COPY = "RunArtefacts is in-memory only and must never be copied or serialised"


class RunArtefacts:
    """What a finished run produced, kept in memory so advisory scorers (O4, D-19) can grade it.

    It holds issue text and model output, so it must never reach a trace, an audit row or a report. It is a
    plain class, not a dataclass, so `dataclasses.asdict`, `copy`, `deepcopy` and `pickle` all fail loudly
    instead of copying it into a payload, and its repr shows no content. `diff` stays empty until the
    reviewer sees the diff (TODO(R7)): a scorer must not judge the reviewer on evidence it never had.
    `role_models` holds model ids by role (names only) so a scorer can warn when it shares a model.
    """

    __slots__ = ("changed_files", "diff", "issue", "plan", "review_findings", "role_models", "triage")

    def __init__(self, issue: Issue) -> None:
        self.issue = issue
        self.triage: TriageResult | None = None
        self.plan: Plan | None = None
        self.changed_files: list[str] | None = None
        self.review_findings: list[str] | None = None  # None = no review ran; [] = reviewer approved outright
        self.diff = ""
        self.role_models: dict[str, str] = {}

    def __repr__(self) -> str:
        return "RunArtefacts(<in memory only; never serialised>)"

    def __copy__(self) -> NoReturn:
        raise TypeError(_NO_COPY)

    def __deepcopy__(self, memo: object) -> NoReturn:
        raise TypeError(_NO_COPY)

    def __reduce_ex__(
        self, protocol: SupportsIndex
    ) -> NoReturn:  # pickle, copy and asdict all go through this
        raise TypeError(_NO_COPY)


@dataclass
class TaskOutcome:
    issue: Issue
    decision: Decision
    tier: int | None = None
    pr_number: int | None = None
    build_iterations: int = 0
    tokens_used: int = 0
    reason: str = ""
    required_approvers: list[str] = field(default_factory=list)
    trace: list[TraceEvent] = field(default_factory=list)
    # In memory only, for advisory scorers (O4). Never traced, audited or reported; it has no effect on the decision.
    artefacts: RunArtefacts | None = field(default=None, repr=False, compare=False)
    # One per run (a UUID), put in the gate record and in every score record for the run, so they can be joined.
    run_id: str | None = field(default=None, compare=False)


@dataclass(frozen=True)
class GateResult:
    """What the merge gate decided: the decision, the tier, why, and who must approve."""

    decision: Decision
    tier: int
    reason: str
    required_approvers: list[str] = field(default_factory=list)
    new_capabilities: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class PolicySource:
    """Where the declared policy came from. `commit_sha` is None for a working tree.
    TODO(AI governance team): pinning policy to a commit SHA is later control-plane work; nothing pins it today."""

    directory: str
    commit_sha: str | None = None
