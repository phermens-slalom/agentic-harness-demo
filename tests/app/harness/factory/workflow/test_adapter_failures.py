import unittest

from harness.control_plane.residency import ResidencyError
from harness.models import AgentOutputError, Decision

from tests.app.harness.factory.workflow.helpers import run_with_context


class Failing:
    def __init__(self, error):
        self.error = error

    async def triage(self, issue):
        raise self.error

    async def plan(self, issue, triage, context=""):
        raise self.error

    async def review(self, issue, plan, build, context=""):
        raise self.error


class AdapterFailureTests(unittest.TestCase):
    def test_unusable_model_output_escalates_at_every_llm_step(self):
        error = AgentOutputError("reply did not match its schema after one retry (fields: summary)")
        for kwargs, step in (
            ({"triager": Failing(error)}, "triage"),
            ({"planner": Failing(error)}, "planning"),
            ({"reviewer": Failing(error)}, "review"),
        ):
            out, *_ = run_with_context({}, **kwargs)
            self.assertEqual(out.decision, Decision.ESCALATED, step)
            self.assertIn(f"{step} failed", out.reason)
            self.assertIn("after one retry", out.reason)

    def test_residency_failure_escalates_instead_of_crashing(self):
        out, *_ = run_with_context({}, planner=Failing(ResidencyError("location 'global' not allowed")))
        self.assertEqual(out.decision, Decision.ESCALATED)
        self.assertIn("not allowed", out.reason)
