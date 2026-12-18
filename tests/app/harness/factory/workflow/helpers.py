import asyncio

from harness.control_plane.nodes.input_guard import InputGuard
from harness.control_plane.policy import RiskPolicy
from harness.factory.adapters.fakes import (
    FakeGitHub,
    FakePlanner,
    FakeScanner,
    FakeTriager,
    RecordingHuman,
    ScriptedBuilder,
    ScriptedReviewer,
)
from harness.factory.workflow import IssueToMerge
from harness.models import BuildResult, Issue

ISSUE = Issue(repo="example-org/quotes", number=42, title="Fix rounding", body="...", labels=["agent:bugfix"])


GREEN_CHECKS = {
    "lint": True,
    "tests": True,
    "evals_no_regression": True,
    "secret_scan": True,
    "coverage": True,
    "quality": True,
}


GREEN_TESTS = BuildResult(
    pr_number=7,
    changed_files=["tests/test_round.py"],
    lines_changed=30,
    ci_green=True,
    tokens_used=1000,
    checks=GREEN_CHECKS,
)


RED = BuildResult(
    pr_number=7,
    changed_files=["svc/quote.py"],
    lines_changed=40,
    ci_green=False,
    ci_summary="test_round failed",
    tokens_used=1000,
    checks={"tests": False},
)


def run(builder, reviewer=None, human=None, issue=ISSUE, phase=None, planner=None, **kw):
    wf = IssueToMerge(
        triager=FakeTriager(kw.get("size", "s")),
        planner=planner or FakePlanner(),
        builder=builder,
        reviewer=reviewer or ScriptedReviewer(),
        human=human or RecordingHuman(),
        policy=RiskPolicy.load(phase=phase),
    )
    return asyncio.run(wf.run(issue))


CHANNELS = {
    "issue": "message",
    "build_feedback": "tool_output",
    "review_feedback": "tool_output",
    "pr_comment": "message",
    "repo_context": "file",
}


def run_with_context(files, *, triage_files=(), guard_mode=None, planner=None, reviewer=None, triager=None):
    gh = FakeGitHub([], files=files)
    planner = planner or FakePlanner()
    reviewer = reviewer or ScriptedReviewer()
    wf = IssueToMerge(
        triager=triager or FakeTriager(files=list(triage_files)),
        planner=planner,
        builder=ScriptedBuilder([GREEN_TESTS]),
        reviewer=reviewer,
        human=RecordingHuman(),
        policy=RiskPolicy.load(phase=3),
        guard=InputGuard(FakeScanner(), CHANNELS, mode=guard_mode) if guard_mode else None,
        repo=gh,
    )
    return asyncio.run(wf.run(ISSUE)), planner, reviewer, gh
