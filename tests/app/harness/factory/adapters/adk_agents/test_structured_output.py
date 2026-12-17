import asyncio
import unittest

from harness.control_plane.model_calls import ask_structured
from harness.factory.adapters.adk_agents import (
    PlanOut,
    ReviewOut,
    TriageOut,
)
from harness.models import (
    AgentOutputError,
)
from pydantic import ValidationError

from tests.app.harness.factory.adapters.adk_agents.helpers import GOOD_TRIAGE, FakeLLM, invalid


class StructuredRetryTests(unittest.TestCase):
    def ask(self, llm):
        return asyncio.run(ask_structured(llm, "triage", "m", "instr", "prompt", TriageOut))

    def test_valid_reply_is_returned_without_retry(self):
        llm = FakeLLM(GOOD_TRIAGE)
        self.assertEqual(self.ask(llm), GOOD_TRIAGE)
        self.assertEqual(len(llm.calls), 1)

    def test_schema_failure_is_retried_once_with_field_names_only(self):
        llm = FakeLLM(invalid(TriageOut), GOOD_TRIAGE)
        self.assertEqual(self.ask(llm), GOOD_TRIAGE)
        self.assertEqual(len(llm.calls), 2)
        repair = llm.calls[1][3]
        self.assertTrue(repair.startswith("prompt"))
        self.assertIn("summary", repair)
        self.assertNotIn("model-said-this", repair)

    def test_second_schema_failure_raises_agent_output_error_without_model_output(self):
        llm = FakeLLM(invalid(TriageOut), invalid(TriageOut), GOOD_TRIAGE)
        with self.assertRaises(AgentOutputError) as ctx:
            self.ask(llm)
        self.assertEqual(len(llm.calls), 2)  # one retry, never more
        self.assertIn("after one retry", str(ctx.exception))
        self.assertNotIn("model-said-this", str(ctx.exception))

    def test_other_errors_are_not_retried_or_swallowed(self):
        llm = FakeLLM(TimeoutError("network"), GOOD_TRIAGE)
        with self.assertRaises(TimeoutError):
            self.ask(llm)
        self.assertEqual(len(llm.calls), 1)


class SchemaTests(unittest.TestCase):
    def test_review_must_be_consistent(self):
        self.assertTrue(ReviewOut(approved=True).approved)
        self.assertFalse(ReviewOut(approved=False, blocking_findings=["x"]).approved)
        with self.assertRaises(ValidationError):
            ReviewOut(approved=True, blocking_findings=["x"])
        with self.assertRaises(ValidationError):
            ReviewOut(approved=False)

    def test_bounds_and_enum_are_enforced(self):
        with self.assertRaises(ValidationError):
            TriageOut.model_validate({"summary": "s", "estimated_size": "xl"})
        with self.assertRaises(ValidationError):
            PlanOut(steps=[], acceptance_criteria=["y"], touches_sensitive_areas=False)
