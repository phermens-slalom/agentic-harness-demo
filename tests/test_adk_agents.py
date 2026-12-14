import asyncio
import sys
import unittest
from types import ModuleType, SimpleNamespace
from unittest import mock

from harness.adapters.adk_agents import (
    AdkPlanner,
    AdkReviewer,
    AdkStructuredLLM,
    AdkTriager,
    PlanOut,
    ProblemOut,
    ReviewOut,
    TriageOut,
    ask_structured,
    model_for,
    thinking_for,
)
from harness.models import (
    AdapterError,
    AgentOutputError,
    BuildResult,
    Issue,
    Plan,
    ProblemCategory,
    TriageResult,
)
from harness.residency import ResidencyError
from pydantic import ValidationError

ISSUE = Issue(repo="example-org/quotes", number=1, title="Fix rounding", body="secret-issue-body", labels=[])
ENV = {"HARNESS_MODEL_DEFAULT": "model-a", "HARNESS_MODEL_REVIEWER": "model-b"}


def invalid(schema):
    try:
        schema.model_validate_json('{"leaked": "model-said-this"}')
    except ValidationError as e:
        return e
    raise AssertionError("expected a validation error")


class FakeLLM:
    """Scripted StructuredLLM: each item is a model instance to return or an exception to raise."""

    def __init__(self, *script):
        self.script = list(script)
        self.calls: list[tuple[str, str, str, str]] = []

    async def ask(self, role, model, instruction, prompt, schema):
        self.calls.append((role, model, instruction, prompt))
        item = self.script.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


GOOD_TRIAGE = TriageOut(summary="s", estimated_size="s", files=["agent/a.py"])
GOOD_PLAN = PlanOut(
    steps=["x"], acceptance_criteria=["y"], files=["agent/a.py"], touches_sensitive_areas=True
)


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


class Made:
    def __init__(self):
        self.agents: list[dict] = []
        self.runners: list[object] = []
        self.created = 0
        self.deleted = 0
        self.apps: list[dict] = []
        self.plugin_configs: list[dict] = []


def fake_adk(events_per_call):
    """Install stand-ins for google.adk / google.genai so AdkStructuredLLM runs with no network."""
    made = Made()

    class LlmAgent:
        def __init__(self, **kwargs):
            made.agents.append(kwargs)

    class Sessions:
        async def create_session(self, **kwargs):
            made.created += 1
            return SimpleNamespace(id=f"s{made.created}")

        async def delete_session(self, **kwargs):
            made.deleted += 1

    class App:
        def __init__(self, **kwargs):
            self.kwargs = kwargs
            made.apps.append(kwargs)

    class ModelArmorConfig:
        def __init__(self, **kwargs):
            self.kwargs = kwargs
            made.plugin_configs.append(kwargs)

    class ModelArmorPlugin:
        def __init__(self, config):
            self.config = config

    class InMemoryRunner:
        def __init__(self, agent=None, app_name=None, app=None):
            self.app = app
            self.session_service = Sessions()
            made.runners.append(self)
            self.calls = 0

        async def run_async(self, **kwargs):
            events = events_per_call[min(self.calls, len(events_per_call) - 1)]
            self.calls += 1
            for event in events:
                yield event

    types = SimpleNamespace(
        Content=lambda role, parts: SimpleNamespace(role=role, parts=parts),
        Part=lambda text: SimpleNamespace(text=text),
        ThinkingConfig=lambda **kw: SimpleNamespace(kind="thinking", **kw),
        GenerateContentConfig=lambda **kw: SimpleNamespace(kind="config", **kw),
    )
    modules = {
        "google.adk": ModuleType("google.adk"),
        "google.adk.agents": SimpleNamespace(LlmAgent=LlmAgent),
        "google.adk.runners": SimpleNamespace(InMemoryRunner=InMemoryRunner),
        "google.adk.apps": SimpleNamespace(App=App),
        "google.adk.integrations": ModuleType("google.adk.integrations"),
        "google.adk.integrations.model_armor": SimpleNamespace(
            ModelArmorConfig=ModelArmorConfig, ModelArmorPlugin=ModelArmorPlugin
        ),
        "google.genai": ModuleType("google.genai"),
        "google.genai.types": types,
    }
    return made, mock.patch.dict(sys.modules, modules)


def final(text, thought=False):
    part = SimpleNamespace(text=text, thought=thought)
    return SimpleNamespace(is_final_response=lambda: True, content=SimpleNamespace(parts=[part]))


def partial(text):
    part = SimpleNamespace(text=text, thought=False)
    return SimpleNamespace(is_final_response=lambda: False, content=SimpleNamespace(parts=[part]))


PROMPT_T = "projects/p/locations/australia-southeast2/templates/prompt"
RESPONSE_T = "projects/p/locations/australia-southeast2/templates/response"
ARMOR = {
    "HARNESS_MODEL_ARMOR_PROMPT_TEMPLATE": PROMPT_T,
    "HARNESS_MODEL_ARMOR_RESPONSE_TEMPLATE": RESPONSE_T,
}
BASE = {"GOOGLE_GENAI_USE_VERTEXAI": "TRUE", "GOOGLE_CLOUD_LOCATION": "australia-southeast2"}
VERTEX = {**BASE, **ARMOR}  # what a deployed harness looks like: Vertex plus Model Armor templates
REPLY = '{"summary": "ok", "estimated_size": "s", "files": []}'


class AdkStructuredLLMTests(unittest.TestCase):
    def ask(self, llm, prompt="p", role="triage"):
        return asyncio.run(llm.ask(role, "model-a", "instr", prompt, TriageOut))

    def test_runner_is_reused_and_sessions_are_fresh_and_cleaned_up(self):
        made, patch = fake_adk([[final(REPLY)]])
        with patch:
            llm = AdkStructuredLLM(VERTEX)
            self.ask(llm, "one")
            self.ask(llm, "two")
        self.assertEqual(len(made.runners), 1)
        self.assertEqual((made.created, made.deleted), (2, 2))
        self.assertIs(made.agents[0]["output_schema"], TriageOut)

    def test_thinking_config_reaches_the_agent_per_role_and_is_off_by_default(self):
        made, patch = fake_adk([[final(REPLY)]])
        env = {**VERTEX, "HARNESS_THINKING_DEFAULT": "low", "HARNESS_THINKING_PLANNER": "4096"}
        with patch:
            llm = AdkStructuredLLM(env)
            self.ask(llm, role="triage")
            self.ask(llm, role="planner")
            self.ask(AdkStructuredLLM(VERTEX), role="reviewer")
        triage, planner, reviewer = made.agents
        self.assertEqual(triage["generate_content_config"].thinking_config.thinking_level, "LOW")
        self.assertEqual(planner["generate_content_config"].thinking_config.thinking_budget, 4096)
        self.assertNotIn("generate_content_config", reviewer)  # unset: the model's own default

    def test_a_changed_thinking_setting_builds_a_new_runner(self):
        made, patch = fake_adk([[final(REPLY)]])
        env = {**VERTEX, "HARNESS_THINKING_DEFAULT": "low"}
        with patch:
            llm = AdkStructuredLLM(env)
            self.ask(llm)
            self.ask(llm)
            env["HARNESS_THINKING_DEFAULT"] = "high"
            self.ask(llm)
        self.assertEqual(len(made.runners), 2)

    def test_separate_roles_get_separate_runners(self):
        made, patch = fake_adk([[final(REPLY)]])
        with patch:
            llm = AdkStructuredLLM(VERTEX)
            self.ask(llm, role="triage")
            self.ask(llm, role="planner")
        self.assertEqual(len(made.runners), 2)

    def test_only_the_final_non_thought_text_is_parsed(self):
        _, patch = fake_adk([[partial("garbage"), final(REPLY), final("thinking", thought=True)]])
        with patch:
            self.assertEqual(self.ask(AdkStructuredLLM(VERTEX)).summary, "ok")

    def test_invalid_json_raises_validation_error_for_the_retry_wrapper(self):
        _, patch = fake_adk([[final("here you go: {not json}")]])
        with patch, self.assertRaises(ValidationError):
            self.ask(AdkStructuredLLM(VERTEX))

    def test_retry_runs_through_the_real_wrapper(self):
        made, patch = fake_adk([[final("nope")], [final(REPLY)]])
        with patch:
            llm = AdkStructuredLLM(VERTEX)
            out = asyncio.run(ask_structured(llm, "triage", "m", "instr", "p", TriageOut))
        self.assertEqual(out.summary, "ok")
        self.assertEqual(made.created, 2)

    def test_model_armor_plugin_is_registered_on_the_app_for_input_and_output(self):
        made, patch = fake_adk([[final(REPLY)]])
        with patch:
            self.ask(AdkStructuredLLM(VERTEX))
        (app,) = made.apps
        self.assertEqual(len(app["plugins"]), 1)
        (config,) = made.plugin_configs
        self.assertEqual(config["prompt_template_name"], PROMPT_T)
        self.assertEqual(config["response_template_name"], RESPONSE_T)
        self.assertTrue(config["block_on_screening_failure"])
        self.assertIsNotNone(made.runners[0].app)

    def test_locally_without_templates_no_plugin_is_registered(self):
        made, patch = fake_adk([[final(REPLY)]])
        with patch:
            self.ask(AdkStructuredLLM({**BASE, "HARNESS_ENV": "local"}))
        self.assertEqual((made.apps, made.plugin_configs), ([], []))
        self.assertIsNone(made.runners[0].app)

    def test_outside_local_both_templates_are_required(self):
        made, patch = fake_adk([[final(REPLY)]])
        for env in (BASE, {**BASE, "HARNESS_MODEL_ARMOR_PROMPT_TEMPLATE": PROMPT_T}):
            with patch, self.assertRaisesRegex(AdapterError, "Model Armor is required"):
                self.ask(AdkStructuredLLM(env))
        self.assertEqual(made.runners, [])

    def test_a_template_outside_the_allowed_locations_is_refused(self):
        _, patch = fake_adk([[final(REPLY)]])
        bad = {
            **VERTEX,
            "HARNESS_MODEL_ARMOR_PROMPT_TEMPLATE": "projects/p/locations/us-central1/templates/t",
        }
        with patch, self.assertRaises(ResidencyError):
            self.ask(AdkStructuredLLM(bad))

    def test_a_model_armor_block_escalates_without_a_retry(self):
        blocked = SimpleNamespace(
            custom_metadata={"model_armor_blocked": True}, is_final_response=lambda: True, content=None
        )
        made, patch = fake_adk([[blocked], [final(REPLY)]])
        with patch:
            llm = AdkStructuredLLM(VERTEX)
            with self.assertRaisesRegex(AgentOutputError, "blocked by Model Armor"):
                asyncio.run(ask_structured(llm, "triage", "m", "instr", "p", TriageOut))
        self.assertEqual(made.created, 1)  # one call only: blocked content is never retried

    def test_residency_is_checked_before_any_model_call(self):
        made, patch = fake_adk([[final(REPLY)]])
        with patch:
            for env in ({}, {"GOOGLE_API_KEY": "k"}, {**VERTEX, "GOOGLE_CLOUD_LOCATION": "global"}):
                with self.assertRaises(ResidencyError):
                    self.ask(AdkStructuredLLM(env))
        self.assertEqual(made.runners, [])

    def test_backend_variable_names_new_old_both_and_conflicting(self):
        loc = {"GOOGLE_CLOUD_LOCATION": "australia-southeast2", **ARMOR}
        new = {**loc, "GOOGLE_GENAI_USE_ENTERPRISE": "TRUE"}
        old = {**loc, "GOOGLE_GENAI_USE_VERTEXAI": "TRUE"}
        both = {**new, "GOOGLE_GENAI_USE_VERTEXAI": "TRUE"}
        for env in (new, old, both):
            made, patch = fake_adk([[final(REPLY)]])
            with patch:
                self.assertEqual(self.ask(AdkStructuredLLM(env)).summary, "ok")
        for conflict in (
            {**new, "GOOGLE_GENAI_USE_VERTEXAI": "FALSE"},
            {**old, "GOOGLE_GENAI_USE_ENTERPRISE": "FALSE"},
        ):
            made, patch = fake_adk([[final(REPLY)]])
            with patch, self.assertRaisesRegex(ResidencyError, "disagree"):
                self.ask(AdkStructuredLLM(conflict))
            self.assertEqual(made.runners, [])

    def test_ai_studio_is_allowed_only_in_local(self):
        _, patch = fake_adk([[final(REPLY)]])
        with patch:
            llm = AdkStructuredLLM({"HARNESS_ENV": "local", "GOOGLE_API_KEY": "k"})
            self.assertEqual(self.ask(llm).summary, "ok")


if __name__ == "__main__":
    unittest.main()
