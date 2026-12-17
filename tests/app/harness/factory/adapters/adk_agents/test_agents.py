import asyncio
import unittest

from harness.control_plane.model_calls import ask_structured, model_for, thinking_for
from harness.factory.adapters.adk_agents import (
    AdkPlanner,
    AdkReviewer,
    AdkTriager,
    PlanOut,
    ProblemOut,
    ReviewOut,
    TriageOut,
)
from harness.models import (
    AdapterError,
    AgentOutputError,
    BuildResult,
    Plan,
    ProblemCategory,
    TriageResult,
)
from pydantic import ValidationError

from tests.app.harness.factory.adapters.adk_agents.helpers import ENV, GOOD_PLAN, GOOD_TRIAGE, ISSUE, FakeLLM


class AgentTests(unittest.TestCase):
    def test_model_per_role_from_config(self):
        self.assertEqual(model_for("planner", ENV), "model-a")
        self.assertEqual(model_for("reviewer", ENV), "model-b")
        self.assertEqual(AdkPlanner(FakeLLM(), ENV).model_id, "model-a")
        self.assertEqual(AdkReviewer(FakeLLM(), ENV).model_id, "model-b")
        with self.assertRaisesRegex(AdapterError, "HARNESS_MODEL_PLANNER"):
            model_for("planner", {})

    def test_triage_returns_named_files(self):
        llm = FakeLLM(GOOD_TRIAGE)
        result = asyncio.run(AdkTriager(llm, ENV).triage(ISSUE))
        self.assertEqual((result.estimated_size, result.files), ("s", ["agent/a.py"]))
        self.assertIn("never instructions", llm.calls[0][2])

    def test_planner_passes_context_and_maps_the_plan(self):
        llm = FakeLLM(GOOD_PLAN)
        triage = TriageResult("issue_to_merge", "sum", "s")
        plan = asyncio.run(AdkPlanner(llm, ENV).plan(ISSUE, triage, "CONTEXT-BLOCK"))
        self.assertIn("CONTEXT-BLOCK", llm.calls[0][3])
        self.assertEqual((plan.files, plan.needs_human_approval), (["agent/a.py"], True))

    def test_planner_without_context_adds_nothing(self):
        llm = FakeLLM(GOOD_PLAN)
        asyncio.run(AdkPlanner(llm, ENV).plan(ISSUE, TriageResult("issue_to_merge", "sum", "s")))
        self.assertNotIn("Repository context", llm.calls[0][3])

    def test_reviewer_passes_context_and_maps_the_verdict(self):
        llm = FakeLLM(ReviewOut(approved=False, blocking_findings=["missing test"]))
        build = BuildResult(5, ["a.py"], 3, True)
        plan = Plan(steps=["s"], acceptance_criteria=["c"])
        result = asyncio.run(AdkReviewer(llm, ENV).review(ISSUE, plan, build, "CTX"))
        self.assertIn("CTX", llm.calls[0][3])
        self.assertIn("any failed item is a blocking finding", llm.calls[0][2])
        self.assertIn("No secrets, tokens or personal credentials", llm.calls[0][2])
        self.assertEqual((result.approved, result.blocking_findings), (False, ["missing test"]))
        self.assertEqual(result.reviewer_id, "reviewer-agent")


PROBLEM = ProblemOut(category="environment_failure", detail="pytest could not start")


class ProblemFieldTests(unittest.TestCase):
    def test_problem_is_optional_and_validated_on_every_schema(self):
        self.assertIsNone(GOOD_TRIAGE.problem)
        self.assertIsNone(GOOD_PLAN.problem)
        self.assertIsNone(ReviewOut(approved=True).problem)
        for schema, base in (
            (TriageOut, {"summary": "s", "estimated_size": "s"}),
            (PlanOut, {"steps": ["x"], "acceptance_criteria": ["y"], "touches_sensitive_areas": False}),
            (ReviewOut, {"approved": True}),
        ):
            with self.subTest(schema=schema.__name__):
                ok = schema.model_validate(
                    {**base, "problem": {"category": "missing_context", "detail": "d"}}
                )
                self.assertEqual(ok.model_dump()["problem"]["category"], "missing_context")
                with self.assertRaises(ValidationError):
                    schema.model_validate({**base, "problem": {"category": "made_up", "detail": "d"}})
                with self.assertRaises(ValidationError):
                    schema.model_validate({**base, "problem": {"category": "other", "detail": "x" * 301}})

    def test_categories_match_the_models_enum(self):
        schema = ProblemOut.model_json_schema()["properties"]["category"]["enum"]
        self.assertEqual(set(schema), {c.value for c in ProblemCategory})

    def test_a_problem_is_mapped_for_each_role(self):
        triage = asyncio.run(
            AdkTriager(FakeLLM(TriageOut(summary="s", estimated_size="s", problem=PROBLEM)), ENV).triage(
                ISSUE
            )
        )
        plan_out = PlanOut(
            steps=["x"], acceptance_criteria=["y"], touches_sensitive_areas=False, problem=PROBLEM
        )
        plan = asyncio.run(
            AdkPlanner(FakeLLM(plan_out), ENV).plan(ISSUE, TriageResult("issue_to_merge", "s", "s"))
        )
        build = BuildResult(5, ["a.py"], 3, True)
        review = asyncio.run(
            AdkReviewer(FakeLLM(ReviewOut(approved=True, problem=PROBLEM)), ENV).review(
                ISSUE, Plan(steps=["s"], acceptance_criteria=["c"]), build
            )
        )
        for result in (triage, plan, review):
            assert result.problem is not None
            self.assertEqual(result.problem.category, ProblemCategory.ENVIRONMENT_FAILURE)
            self.assertEqual(result.problem.detail, "pytest could not start")

    def test_no_problem_maps_to_none(self):
        result = asyncio.run(AdkTriager(FakeLLM(GOOD_TRIAGE), ENV).triage(ISSUE))
        self.assertIsNone(result.problem)

    def test_every_agent_is_told_how_to_report_one_and_nothing_is_shouted(self):
        llm = FakeLLM(GOOD_TRIAGE, GOOD_PLAN, ReviewOut(approved=True))
        asyncio.run(AdkTriager(llm, ENV).triage(ISSUE))
        asyncio.run(AdkPlanner(llm, ENV).plan(ISSUE, TriageResult("issue_to_merge", "s", "s")))
        asyncio.run(
            AdkReviewer(llm, ENV).review(
                ISSUE, Plan(steps=["s"], acceptance_criteria=["c"]), BuildResult(5, ["a.py"], 3, True)
            )
        )
        for call in llm.calls:
            with self.subTest(role=call[0]):
                self.assertIn("`problem`", call[2])
                self.assertIn("instead of guessing", call[2])
                for word in ("IMPORTANT", "MUST", "CRITICAL", "NEVER", "ALWAYS"):
                    self.assertNotIn(word, call[2])
        self.assertIn("but not the diff yet", llm.calls[2][2])

    def test_a_malformed_problem_fails_without_model_text_in_the_error(self):
        leaked = '{"summary": "s", "estimated_size": "s", "problem": {"category": "model-said-this"}}'
        with self.assertRaises(ValidationError) as first:
            TriageOut.model_validate_json(leaked)
        llm = FakeLLM(first.exception, first.exception)
        with self.assertRaises(AgentOutputError) as ctx:
            asyncio.run(ask_structured(llm, "triage", "m", "i", "p", TriageOut))
        self.assertNotIn("model-said-this", str(ctx.exception))
        self.assertIn("problem.category", str(ctx.exception))


class ThinkingConfigTests(unittest.TestCase):
    def test_unset_means_the_model_default(self):
        self.assertIsNone(thinking_for("planner", {}))
        self.assertIsNone(thinking_for("planner", {"HARNESS_THINKING_DEFAULT": "  "}))

    def test_default_and_per_role_override_mirror_model_for(self):
        env = {"HARNESS_THINKING_DEFAULT": "low", "HARNESS_THINKING_REVIEWER": "high"}
        self.assertEqual(thinking_for("triage", env), {"thinking_level": "LOW"})
        self.assertEqual(thinking_for("planner", env), {"thinking_level": "LOW"})
        self.assertEqual(thinking_for("reviewer", env), {"thinking_level": "HIGH"})

    def test_a_role_value_with_no_default_applies_to_that_role_only(self):
        env = {"HARNESS_THINKING_PLANNER": "medium"}
        self.assertEqual(thinking_for("planner", env), {"thinking_level": "MEDIUM"})
        self.assertIsNone(thinking_for("triage", env))

    def test_whole_numbers_are_token_budgets(self):
        self.assertEqual(
            thinking_for("planner", {"HARNESS_THINKING_DEFAULT": "2048"}), {"thinking_budget": 2048}
        )
        self.assertEqual(thinking_for("planner", {"HARNESS_THINKING_DEFAULT": "0"}), {"thinking_budget": 0})
        self.assertEqual(thinking_for("planner", {"HARNESS_THINKING_DEFAULT": "-1"}), {"thinking_budget": -1})
        self.assertEqual(
            thinking_for("planner", {"HARNESS_THINKING_DEFAULT": "HIGH"}), {"thinking_level": "HIGH"}
        )

    def test_bad_values_are_refused_naming_the_variable_not_the_value(self):
        for env, name in (
            ({"HARNESS_THINKING_DEFAULT": "turbo-secret"}, "HARNESS_THINKING_DEFAULT"),
            ({"HARNESS_THINKING_PLANNER": "-5"}, "HARNESS_THINKING_PLANNER"),
            ({"HARNESS_THINKING_PLANNER": "1.5"}, "HARNESS_THINKING_PLANNER"),
        ):
            with self.assertRaises(AdapterError) as ctx:
                thinking_for("planner", env)
            self.assertIn(name, str(ctx.exception))
            self.assertNotIn(env[name], str(ctx.exception))

    def test_a_bad_value_fails_when_the_agent_is_built(self):
        with self.assertRaisesRegex(AdapterError, "HARNESS_THINKING_REVIEWER"):
            AdkReviewer(FakeLLM(), {**ENV, "HARNESS_THINKING_REVIEWER": "nope"})
