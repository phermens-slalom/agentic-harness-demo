import asyncio
import unittest

from harness.control_plane.policy import RiskPolicy
from harness.factory.adapters.fakes import (
    FakePlanner,
    FakeTriager,
    RecordingHuman,
    ScriptedBuilder,
    ScriptedReviewer,
)
from harness.factory.workflow import IssueToMerge
from harness.models import BuildResult, Decision, GateResult, ReviewResult

from tests.app.harness.factory.workflow.helpers import GREEN_TESTS, ISSUE


class RecordingDecisions:
    """A DecisionPort that records what the workflow asks and answers with a fixed, cautious decision."""

    def __init__(self) -> None:
        self.asked: list[tuple[BuildResult, ReviewResult, tuple[str, ...]]] = []

    def decide(self, build, review, *, builder_id="builder-agent", egress_hosts=()):
        self.asked.append((build, review, tuple(egress_hosts)))
        return GateResult(Decision.HUMAN_APPROVAL, 3, "asked the port", ["security"])


class WorkflowAsksTheDecisionPort(unittest.TestCase):
    def test_the_merge_decision_comes_from_the_port(self):
        port = RecordingDecisions()
        wf = IssueToMerge(
            triager=FakeTriager("s"),
            planner=FakePlanner(),
            builder=ScriptedBuilder([GREEN_TESTS]),
            reviewer=ScriptedReviewer(),
            human=RecordingHuman(),
            policy=RiskPolicy.load(phase=3),
            egress_hosts=["api.example.com"],
            decisions=port,
        )
        out = asyncio.run(wf.run(ISSUE))
        self.assertEqual(len(port.asked), 1)
        self.assertEqual(port.asked[0][2], ("api.example.com",))
        self.assertEqual(
            (out.decision, out.tier, out.required_approvers), (Decision.HUMAN_APPROVAL, 3, ["security"])
        )
