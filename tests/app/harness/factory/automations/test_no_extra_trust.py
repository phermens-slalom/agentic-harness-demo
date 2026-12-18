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
from harness.models import BuildResult, Decision, Issue

from tests.app.harness.factory.automations.helpers import CHECKS, run


class NoExtraTrustTests(unittest.TestCase):
    """An automation-opened issue is an ordinary issue: the label adds nothing and removes nothing."""

    def outcome(self, labels, phase, files):
        build = BuildResult(pr_number=7, changed_files=files, lines_changed=20, ci_green=True, checks=CHECKS)
        human = RecordingHuman()
        wf = IssueToMerge(
            triager=FakeTriager(),
            planner=FakePlanner(files=files),
            builder=ScriptedBuilder([build]),
            reviewer=ScriptedReviewer(),
            human=human,
            policy=RiskPolicy.load(phase=phase),
        )
        issue = Issue("example-org/quotes", 5, "Weekly dependency check", "body", labels)
        out = run(wf.run(issue))
        return out, human

    def test_same_outcome_with_and_without_the_provenance_label(self):
        cases = [
            (1, ["tests/test_x.py"]),
            (3, ["tests/test_x.py"]),  # tier 1: may auto-merge at phase 3
            (3, ["svc/quote.py"]),  # tier 2: plan approval and human merge
            (3, ["policy/routing.yaml"]),  # tier 3
            (3, ["uv.lock"]),
        ]
        for phase, files in cases:
            with self.subTest(phase=phase, files=files):
                human_out, human_h = self.outcome(["agent:deps"], phase, files)
                auto_out, auto_h = self.outcome(
                    ["agent:deps", "automation:weekly-dependency-check"], phase, files
                )
                self.assertEqual(
                    (auto_out.decision, auto_out.tier, auto_out.required_approvers, auto_out.reason),
                    (human_out.decision, human_out.tier, human_out.required_approvers, human_out.reason),
                )
                self.assertEqual(auto_h.plan_approvals, human_h.plan_approvals)

    def test_plan_approval_is_still_asked_for_an_automation_issue(self):
        out, human = self.outcome(["agent:deps", "automation:x"], 1, ["tests/test_x.py"])
        self.assertEqual(human.plan_approvals, 1)
        out, human = self.outcome(["agent:deps", "automation:x"], 3, ["svc/quote.py"])
        self.assertEqual(human.plan_approvals, 1)
        self.assertEqual(out.decision, Decision.HUMAN_APPROVAL)

    def test_a_rejected_plan_still_escalates(self):
        wf = IssueToMerge(
            triager=FakeTriager(),
            planner=FakePlanner(),
            builder=ScriptedBuilder([]),
            reviewer=ScriptedReviewer(),
            human=RecordingHuman(approve=False),
            policy=RiskPolicy.load(phase=1),
        )
        out = run(wf.run(Issue("o/r", 1, "t", "b", ["agent:deps", "automation:x"])))
        self.assertEqual(out.decision, Decision.ESCALATED)

    def test_the_provenance_label_alone_does_not_route(self):
        out, _ = self.outcome(["automation:weekly-dependency-check"], 3, ["tests/test_x.py"])
        self.assertEqual(out.decision, Decision.IGNORED)
