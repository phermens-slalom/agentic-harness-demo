import unittest

from harness.control_plane.decisions import MergeGateDecisions
from harness.control_plane.nodes import merge_gate
from harness.control_plane.policy import RiskPolicy
from harness.models import BuildResult, Decision, GateResult, ReviewResult
from harness.ports import DecisionPort

GREEN = {
    "lint": True,
    "tests": True,
    "evals_no_regression": True,
    "secret_scan": True,
    "coverage": True,
    "quality": True,
}


def _build(files: list[str], lines: int = 10, checks: dict[str, bool] | None = None) -> BuildResult:
    return BuildResult(
        pr_number=1,
        changed_files=files,
        lines_changed=lines,
        ci_green=True,
        checks=GREEN if checks is None else checks,
    )


class MergeGateDecisionsTests(unittest.TestCase):
    def setUp(self):
        self.policy = RiskPolicy.load(phase=3)
        self.port: DecisionPort = MergeGateDecisions(self.policy)  # ty checks the port is satisfied

    def test_answers_exactly_what_the_merge_gate_answers(self):
        cases = [
            (_build(["tests/test_x.py"]), ReviewResult(approved=True)),
            (_build([".github/workflows/ci.yml"], 8), ReviewResult(approved=True)),
            (_build(["tests/test_x.py"], 900), ReviewResult(approved=True)),
            (_build(["tests/test_x.py"], checks={"lint": True}), ReviewResult(approved=True)),
            (_build(["tests/test_x.py"]), ReviewResult(approved=False, blocking_findings=["no"])),
        ]
        for build, review in cases:
            with self.subTest(files=build.changed_files, lines=build.lines_changed):
                got = self.port.decide(build, review, egress_hosts=("api.example.com",))
                want = merge_gate.decide(self.policy, build, review, egress_hosts=("api.example.com",))
                self.assertIsInstance(got, GateResult)
                self.assertEqual(got, want)

    def test_a_control_file_change_never_auto_merges(self):
        got = self.port.decide(_build([".github/workflows/ci.yml"], 8), ReviewResult(approved=True))
        self.assertEqual((got.decision, got.tier), (Decision.HUMAN_APPROVAL, 3))

    def test_builder_id_is_passed_through(self):
        got = self.port.decide(
            _build(["tests/test_x.py"]),
            ReviewResult(approved=True, reviewer_id="same-agent"),
            builder_id="same-agent",
        )
        self.assertNotEqual(got.decision, Decision.AUTO_MERGE)
