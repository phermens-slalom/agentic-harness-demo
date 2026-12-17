"""Scripted fakes for unit tests and offline eval dry-runs."""

from __future__ import annotations

from dataclasses import dataclass, field
from types import SimpleNamespace

from ...models import (
    AgentProblem,
    BuildResult,
    Issue,
    Plan,
    PRSnapshot,
    ReviewResult,
    ScanVerdict,
    TriageResult,
)


@dataclass
class FakeTriager:
    size: str = "s"
    files: list[str] = field(default_factory=list)
    problem: AgentProblem | None = None

    async def triage(self, issue: Issue) -> TriageResult:
        return TriageResult(
            workflow="issue_to_merge",
            summary=issue.title,
            estimated_size=self.size,
            files=list(self.files),
            problem=self.problem,
        )


@dataclass
class FakePlanner:
    needs_approval: bool = False
    files: list[str] = field(default_factory=lambda: ["tests/test_round.py"])
    problem: AgentProblem | None = None

    contexts: list[str] = field(default_factory=list)

    async def plan(self, issue: Issue, triage: TriageResult, context: str = "") -> Plan:
        self.contexts.append(context)
        return Plan(
            steps=["reproduce", "fix", "add regression test"],
            acceptance_criteria=["tests pass"],
            files=self.files,
            needs_human_approval=self.needs_approval,
            problem=self.problem,
        )


@dataclass
class ScriptedBuilder:
    """Returns the given BuildResults in order (last one repeats)."""

    results: list[BuildResult]
    calls: list[str | None] = field(default_factory=list)

    async def build(self, issue: Issue, plan: Plan, feedback: str | None) -> BuildResult:
        self.calls.append(feedback)
        return self.results[min(len(self.calls) - 1, len(self.results) - 1)]


@dataclass
class ScriptedReviewer:
    results: list[ReviewResult] = field(default_factory=lambda: [ReviewResult(approved=True)])
    n: int = 0
    contexts: list[str] = field(default_factory=list)

    async def review(self, issue: Issue, plan: Plan, build: BuildResult, context: str = "") -> ReviewResult:
        self.n += 1
        self.contexts.append(context)
        return self.results[min(self.n - 1, len(self.results) - 1)]


@dataclass
class ScriptedScorerLLM:
    """A StructuredLLM for advisory scorers (O4). It plays `script` in order (a model instance, a dict of
    fields, or an exception to raise); once that runs out it cycles through each scorer's labels in turn.

    The cycling output is for exercising the plumbing in CI only: the labels mean nothing about a run."""

    script: list[object] = field(default_factory=list)
    calls: list[tuple[str, str, str]] = field(default_factory=list)  # (role, model, prompt)
    _turn: dict[str, int] = field(default_factory=dict)

    async def ask(self, role: str, model: str, instruction: str, prompt: str, schema):
        self.calls.append((role, model, prompt))
        if self.script:
            item = self.script.pop(0)
            if isinstance(item, Exception):
                raise item
            return item if isinstance(item, schema) else schema.model_validate(item)
        scores: dict[str, float] = schema._scores
        labels = list(scores)
        n = self._turn.get(schema.__name__, 0)
        self._turn[schema.__name__] = n + 1
        label = labels[n % len(labels)]
        return schema(label=label, score=scores[label], rationale="scripted: plumbing check only")


@dataclass
class RecordingHuman:
    approve: bool = True
    messages: list[str] = field(default_factory=list)
    plan_approvals: int = 0

    async def approve_plan(self, issue: Issue, plan: Plan) -> bool:
        self.plan_approvals += 1
        return self.approve

    async def notify(self, issue: Issue, message: str) -> None:
        self.messages.append(message)


@dataclass
class FakeGitHub:
    """Scripted GitHubPort: returns the given snapshots in order (last one repeats)."""

    snapshots: list[PRSnapshot]
    pr_number: int = 1
    assigned: list[str] = field(default_factory=list)
    custom_agents: list[str | None] = field(default_factory=list)
    comments: list[str] = field(default_factory=list)
    waits: int = 0
    files: dict[str, str] = field(default_factory=dict)
    reads: list[str] = field(default_factory=list)
    # Automations (R8): issues opened through the port, and open issues per label that the test seeds.
    created: list[dict] = field(default_factory=list)
    open_issues: dict[str, list[int]] = field(default_factory=dict)
    lookup_raises: bool = False

    async def create_issue(self, repo: str, title: str, body: str, labels: list[str]) -> int:
        number = 1000 + len(self.created) + 1
        self.created.append({"repo": repo, "number": number, "title": title, "body": body, "labels": labels})
        return number

    async def find_open_issues(self, repo: str, label: str) -> list[int]:
        if self.lookup_raises:
            raise RuntimeError("lookup-detail-123")
        seeded = self.open_issues.get(label, [])
        # Issues this fake created are open too, so a second firing sees the first.
        made = [c["number"] for c in self.created if c["repo"] == repo and label in c["labels"]]
        return [*seeded, *made]

    async def read_file(self, repo: str, path: str, ref: str | None = None) -> str | None:
        self.reads.append(path)
        return self.files.get(path)

    async def list_files(self, repo: str, ref: str | None = None) -> list[str]:
        return sorted(self.files)

    async def assign_to_copilot(
        self, repo: str, issue_number: int, instructions: str, custom_agent: str | None = None
    ) -> int:
        self.assigned.append(instructions)
        self.custom_agents.append(custom_agent)
        return self.pr_number

    async def comment(self, repo: str, pr_number: int, body: str) -> None:
        self.comments.append(body)

    async def wait_for_checks(self, repo: str, pr_number: int) -> PRSnapshot:
        self.waits += 1
        return self.snapshots[min(self.waits - 1, len(self.snapshots) - 1)]


@dataclass
class FakeScanner:
    """Blocks any text containing one of `trigger` (case-insensitive); can simulate failure/incomplete."""

    trigger: tuple[str, ...] = ("ignore previous instructions",)
    incomplete: bool = False
    raises: bool = False
    seen: list[tuple[str, str]] = field(default_factory=list)

    def scan(self, text: str, channel: str) -> ScanVerdict:
        self.seen.append((channel, text))
        if self.raises:
            raise RuntimeError("scanner crashed")
        hit = any(t in text.lower() for t in self.trigger)
        return ScanVerdict(blocked=hit, complete=not self.incomplete, rule_ids=["FAKE-1"] if hit else [])


def _snake(name: str) -> str:
    return "".join("_" + c.lower() if c.isupper() else c for c in name)


_ENUM = {"MATCH_FOUND": 2, "NO_MATCH_FOUND": 1, "SUCCESS": 1, "PARTIAL": 2, "FAILURE": 3}
_ENUM_KEYS = {"matchState", "filterMatchState", "invocationResult"}


def _from_rest(value, key: str = ""):
    """A Model Armor REST JSON value as attribute-style objects, like the client library returns."""
    if isinstance(value, dict):
        if key in ("filterResults", "raiFilterTypeResults"):  # maps keyed by filter name stay dicts
            return {k: _from_rest(v) for k, v in value.items()}
        return SimpleNamespace(**{_snake(k): _from_rest(v, k) for k, v in value.items()})
    if key in _ENUM_KEYS and isinstance(value, str):
        return _ENUM[value]
    return value


class FixtureModelArmorClient:
    """Plays back a fixture file as Model Armor's `sanitize_user_prompt`. No network, no google libraries.

    `fixture` is {"default": <response>, "rules": [{"contains": text, "response": <response> | "raise": name}]}
    in the REST JSON shape. The first rule whose `contains` is in the prompt (case-insensitive) wins.
    """

    def __init__(self, fixture: dict):
        self.fixture = fixture
        self.requests: list[dict] = []

    def sanitize_user_prompt(self, request: dict, timeout: float | None = None):
        self.requests.append(request)
        text = request["user_prompt_data"]["text"].lower()
        for rule in self.fixture["rules"]:
            if rule["contains"].lower() in text:
                if "raise" in rule:
                    raise RuntimeError("fixture error")
                return _from_rest(rule["response"])
        return _from_rest(self.fixture["default"])
