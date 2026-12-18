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


class EffectiveDecisionAndEveryFailure(unittest.TestCase):
    def test_the_record_holds_the_decision_after_a_reviewer_problem_hold(self):
        from harness.models import AgentProblem, ProblemCategory, ReviewResult

        reviewer = ScriptedReviewer(
            [ReviewResult(approved=True, problem=AgentProblem(ProblemCategory.MISSING_CONTEXT))]
        )
        led = MemoryLedger()
        out, human = run([GREEN_TESTS], GateRecorder(led, "agent-1"), reviewer)
        (rec,) = led.records
        self.assertEqual(out.decision, Decision.HUMAN_APPROVAL)
        self.assertEqual(rec.decision["outcome"], "human_approval")  # not the gate's own auto_merge
        self.assertEqual(rec.decision["gate_outcome"], "auto_merge")
        self.assertIn("reviewer reported a problem", rec.decision["reason"])
        self.assertEqual(rec.decision["required_approvers"], out.required_approvers)
        self.assertTrue(any("ready for review" in m for m in human.messages))

    def test_a_hold_does_not_change_the_outcome_with_the_ledger_on(self):
        from harness.models import AgentProblem, ProblemCategory, ReviewResult

        def reviewer():
            return ScriptedReviewer(
                [ReviewResult(approved=True, problem=AgentProblem(ProblemCategory.MISSING_CONTEXT))]
            )

        off, _ = run([GREEN_TESTS], None, reviewer())
        on, _ = run([GREEN_TESTS], GateRecorder(MemoryLedger(), "agent-1"), reviewer())
        for field in ("decision", "tier", "reason", "required_approvers"):
            self.assertEqual(getattr(on, field), getattr(off, field), field)

    def test_a_record_that_cannot_even_be_built_escalates_with_the_type_only(self):
        class Exploding(GateRecorder):
            def record(self, *a, **k):
                raise ValueError("SECRET-DETAIL from a rejected input")

        out, human = run([GREEN_TESTS], Exploding(MemoryLedger(), "agent-1"))
        self.assertEqual(out.decision, Decision.ESCALATED)
        self.assertIn("ledger write failed (ValueError)", out.reason)
        self.assertNotIn("SECRET-DETAIL", out.reason)
        self.assertFalse([m for m in human.messages if "ready for review" in m])

    def test_the_write_runs_off_the_event_loop_thread(self):
        import threading

        seen = []

        class Spy(GateRecorder):
            def record(self, *a, **k):
                seen.append(threading.current_thread())
                return super().record(*a, **k)

        run([GREEN_TESTS], Spy(MemoryLedger(), "agent-1"))
        self.assertEqual(len(seen), 1)
        self.assertIsNot(seen[0], threading.main_thread())

    def test_the_gate_record_carries_the_runs_id(self):
        led = MemoryLedger()
        out, _ = run([GREEN_TESTS], GateRecorder(led, "agent-1"))
        self.assertTrue(out.run_id)
        self.assertEqual(led.records[0].inputs["run_id"], out.run_id)


class TracePrefix(unittest.TestCase):
    def test_events_from_before_the_run_are_in_the_trace_the_gate_record_reads(self):
        from harness.models import TraceEvent

        led = MemoryLedger()
        wf = IssueToMerge(
            triager=FakeTriager("s"),
            planner=FakePlanner(),
            builder=ScriptedBuilder([GREEN_TESTS] * 3),
            reviewer=ScriptedReviewer(),
            human=RecordingHuman(),
            policy=RiskPolicy.load(phase=3),
            gate_recorder=GateRecorder(led, "agent-1"),
        )
        hit = TraceEvent(
            "input_guard", {"surface": "alert", "blocked": False, "shadow": True, "rules": ["r-1"]}
        )
        out = asyncio.run(wf.run(ISSUE, trace_prefix=[hit]))
        self.assertIs(out.trace[0], hit)
        self.assertEqual(led.records[0].inputs["guard_findings"]["rule_ids"], ["r-1"])
