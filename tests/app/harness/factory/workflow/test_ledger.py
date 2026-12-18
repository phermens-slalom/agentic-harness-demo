import asyncio
import unittest

from harness.control_plane.evidence.gate import GateRecorder
from harness.control_plane.policy import RiskPolicy
from harness.factory.adapters.fakes import (
    FakePlanner,
    FakeTriager,
    RecordingHuman,
    ScriptedBuilder,
    ScriptedReviewer,
)
from harness.factory.workflow import IssueToMerge
from harness.models import AuditWriteError, Decision

from tests.app.harness.control_plane.evidence.helpers import MemoryLedger
from tests.app.harness.factory.workflow.helpers import GREEN_TESTS, ISSUE, RED


def run(builds, recorder=None, reviewer=None):
    human = RecordingHuman()
    wf = IssueToMerge(
        triager=FakeTriager("s"),
        planner=FakePlanner(),
        builder=ScriptedBuilder(builds),
        reviewer=reviewer or ScriptedReviewer(),
        human=human,
        policy=RiskPolicy.load(phase=3),
        gate_recorder=recorder,
    )
    return asyncio.run(wf.run(ISSUE)), human


class LedgerOnAndOff(unittest.TestCase):
    def test_the_gate_decision_is_identical_with_the_ledger_on_and_off(self):
        for build in (GREEN_TESTS, RED):
            off, _ = run([build] * 3)
            led = MemoryLedger()
            on, _ = run([build] * 3, GateRecorder(led, "agent-1"))
            for field in (
                "decision",
                "tier",
                "reason",
                "required_approvers",
                "build_iterations",
                "tokens_used",
                "pr_number",
            ):
                self.assertEqual(getattr(on, field), getattr(off, field), field)
            self.assertEqual([(e.node, e.detail) for e in on.trace], [(e.node, e.detail) for e in off.trace])

    def test_one_record_per_gate_decision_and_it_matches_the_outcome(self):
        led = MemoryLedger()
        out, _ = run([GREEN_TESTS], GateRecorder(led, "agent-1"))
        (rec,) = led.records
        self.assertEqual(rec.decision["outcome"], out.decision.value)
        self.assertEqual(rec.inputs["tier"], out.tier)
        self.assertEqual(rec.decision["required_approvers"], out.required_approvers)

    def test_a_run_that_never_reaches_the_gate_writes_no_record(self):
        led = MemoryLedger()
        run(
            [RED], GateRecorder(led, "agent-1")
        )  # CI never goes green, so the build loop ends before the gate
        self.assertEqual(led.records, [])


class FailedLedgerWriteFailsClosed(unittest.TestCase):
    def test_the_step_is_escalated_and_nobody_is_told_it_is_ready(self):
        led = MemoryLedger(fail=AuditWriteError("ledger down"))
        out, human = run([GREEN_TESTS], GateRecorder(led, "agent-1"))
        self.assertEqual(out.decision, Decision.ESCALATED)
        self.assertIn("ledger write failed", out.reason)
        self.assertNotEqual(out.decision, Decision.AUTO_MERGE)
        self.assertFalse([m for m in human.messages if "ready for review" in m])
