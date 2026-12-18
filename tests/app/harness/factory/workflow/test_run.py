import unittest

from harness.control_plane.nodes.merge_gate import decide
from harness.control_plane.policy import RiskPolicy
from harness.factory.adapters.fakes import (
    FakePlanner,
    RecordingHuman,
    ScriptedBuilder,
    ScriptedReviewer,
)
from harness.models import BuildResult, Decision, Issue, ReviewResult

from tests.app.harness.factory.workflow.helpers import GREEN_CHECKS, GREEN_TESTS, RED, run

GREEN_SVC = BuildResult(
    pr_number=8,
    changed_files=["svc/quote.py"],
    lines_changed=40,
    ci_green=True,
    tokens_used=1000,
    checks=GREEN_CHECKS,
)


class WorkflowTests(unittest.TestCase):
    def test_phase_1_never_auto_merges(self):
        out = run(ScriptedBuilder([GREEN_TESTS]))
        self.assertEqual(out.decision, Decision.HUMAN_APPROVAL)
        self.assertEqual(out.tier, 1)
        self.assertEqual(out.required_approvers, ["app_team", "ai_governance"])

    def test_phase_3_tier_1_auto_merges(self):
        out = run(ScriptedBuilder([GREEN_TESTS]), phase=3)
        self.assertEqual(out.decision, Decision.AUTO_MERGE)

    def test_terraform_change_needs_platform_team(self):
        tf = BuildResult(
            pr_number=3,
            changed_files=["infra/main.tf"],
            lines_changed=10,
            ci_green=True,
            checks=GREEN_CHECKS,
        )
        out = run(ScriptedBuilder([tf]), phase=3)
        self.assertEqual(out.decision, Decision.HUMAN_APPROVAL)
        self.assertIn("platform_team", out.required_approvers)

    def test_eval_regression_feeds_back(self):
        reg = BuildResult(
            pr_number=7,
            changed_files=["svc/a.py"],
            lines_changed=10,
            ci_green=True,
            checks={
                "lint": True,
                "tests": True,
                "evals_no_regression": False,
                "secret_scan": True,
                "coverage": True,
                "quality": True,
            },
        )
        b = ScriptedBuilder([reg, GREEN_SVC])
        out = run(b)
        self.assertEqual(out.build_iterations, 2)
        self.assertIn("evals_no_regression", b.calls[1] or "")

    def test_trace_carries_golden_stage(self):
        out = run(ScriptedBuilder([GREEN_SVC]))
        stages = {e.node: e.stage for e in out.trace}
        self.assertEqual(stages["triage"], "build")
        self.assertEqual(stages["merge_gate"], "verify")

    def test_tier_2_goes_to_human(self):
        human = RecordingHuman()
        out = run(ScriptedBuilder([GREEN_SVC]), human=human)
        self.assertEqual(out.decision, Decision.HUMAN_APPROVAL)
        self.assertIn("PR #8", human.messages[0])

    def test_ci_failure_feeds_back_then_succeeds(self):
        b = ScriptedBuilder([RED, GREEN_SVC])
        out = run(b)
        self.assertEqual(out.build_iterations, 2)
        self.assertIn("test_round failed", b.calls[1] or "")

    def test_loop_cap_escalates(self):
        out = run(ScriptedBuilder([RED]))
        self.assertEqual(out.decision, Decision.ESCALATED)
        self.assertIn("cap", out.reason)

    def test_unlabelled_issue_ignored(self):
        issue = Issue(repo="r", number=1, title="t", body="b", labels=["bug"])
        self.assertEqual(run(ScriptedBuilder([GREEN_TESTS]), issue=issue).decision, Decision.IGNORED)

    def test_large_task_escalated_at_triage(self):
        self.assertEqual(run(ScriptedBuilder([GREEN_TESTS]), size="l").decision, Decision.ESCALATED)

    def test_reviewer_lockout(self):
        out = run(
            ScriptedBuilder([GREEN_TESTS]),
            reviewer=ScriptedReviewer([ReviewResult(approved=True, reviewer_id="builder-agent")]),
        )
        self.assertEqual(out.decision, Decision.ESCALATED)
        self.assertIn("lockout", out.reason)

    def test_oversized_pr_rejected_to_planning(self):
        big = BuildResult(
            pr_number=9,
            changed_files=["svc/a.py"],
            lines_changed=900,
            ci_green=True,
            checks=GREEN_CHECKS,
        )
        self.assertEqual(run(ScriptedBuilder([big])).decision, Decision.REJECT_TO_PLANNING)

    def test_empty_check_report_never_auto_merges(self):
        unknown = BuildResult(
            pr_number=10,
            changed_files=["tests/test_round.py"],
            lines_changed=20,
            ci_green=False,
        )
        out = run(ScriptedBuilder([unknown]), phase=3)
        self.assertEqual(out.decision, Decision.ESCALATED)
        self.assertIn("lint", out.reason)

    def test_false_required_check_is_named(self):
        failed = BuildResult(
            pr_number=12,
            changed_files=["tests/test_round.py"],
            lines_changed=20,
            ci_green=False,
            checks={
                "lint": True,
                "tests": False,
                "evals_no_regression": True,
                "secret_scan": True,
                "coverage": True,
                "quality": True,
            },
        )
        result = decide(RiskPolicy.load(phase=3), failed, ReviewResult(approved=True))
        self.assertEqual(result.decision, Decision.ESCALATED)
        self.assertIn("tests", result.reason)

    def test_policy_requires_plan_approval_even_if_planner_does_not(self):
        human = RecordingHuman()
        out = run(
            ScriptedBuilder([GREEN_TESTS]),
            human=human,
            phase=3,
            planner=FakePlanner(needs_approval=False, files=["svc/quote.py"]),
        )
        self.assertEqual(human.plan_approvals, 1)
        self.assertTrue(any(event.detail.get("approval_rule") == "tier_at_least_2" for event in out.trace))

    def test_planner_can_add_but_not_remove_plan_approval(self):
        human = RecordingHuman()
        run(
            ScriptedBuilder([GREEN_TESTS]),
            human=human,
            phase=3,
            planner=FakePlanner(needs_approval=True, files=["tests/test_round.py"]),
        )
        self.assertEqual(human.plan_approvals, 1)

    def test_previous_sensitive_path_controls_final_gate(self):
        renamed = BuildResult(
            pr_number=11,
            changed_files=["src/refund.py"],
            previous_paths=["payments/refund.py"],
            lines_changed=20,
            ci_green=True,
            checks=GREEN_CHECKS,
        )
        out = run(ScriptedBuilder([renamed]), phase=3)
        self.assertEqual(out.decision, Decision.HUMAN_APPROVAL)
        self.assertIn("security", out.required_approvers)
