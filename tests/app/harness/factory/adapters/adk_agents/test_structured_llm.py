import asyncio
import sys
import unittest
from types import ModuleType, SimpleNamespace
from unittest import mock

from harness.control_plane.model_calls import ask_structured
from harness.control_plane.residency import ResidencyError
from harness.factory.adapters.adk_agents import (
    AdkStructuredLLM,
    TriageOut,
)
from harness.models import (
    AdapterError,
    AgentOutputError,
)
from pydantic import ValidationError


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
