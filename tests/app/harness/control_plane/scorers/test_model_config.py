from __future__ import annotations

import unittest

from harness.control_plane.scorers import (
    ScorerAgent,
    run_scorers,
)
from harness.factory.adapters.fakes import (
    ScriptedScorerLLM,
)
from harness.models import (
    AdapterError,
)

from tests.app.harness.control_plane.scorers.helpers import BASE, finished_outcome, parse, run


class ModelConfig(unittest.TestCase):
    def test_model_comes_from_config(self):
        env = {"HARNESS_MODEL_DEFAULT": "base", "HARNESS_MODEL_SCORER": "judge"}
        self.assertEqual(ScorerAgent(ScriptedScorerLLM(), env).model_id, "judge")
        self.assertEqual(ScorerAgent(ScriptedScorerLLM(), {"HARNESS_MODEL_DEFAULT": "base"}).model_id, "base")
        with self.assertRaises(AdapterError):
            ScorerAgent(ScriptedScorerLLM(), {})

    def test_bad_thinking_value_fails_at_start_up(self):
        env = {"HARNESS_MODEL_DEFAULT": "m", "HARNESS_THINKING_SCORER": "loud"}
        with self.assertRaises(AdapterError):
            ScorerAgent(ScriptedScorerLLM(), env)
        ScorerAgent(ScriptedScorerLLM(), {**env, "HARNESS_THINKING_SCORER": "low"})

    def test_warns_when_the_scorer_shares_the_model_of_the_scored_role(self):
        defs = {"demo": parse(BASE)}
        out = finished_outcome(role_models={"planner": "same", "reviewer": "other"})
        [r] = run(run_scorers(out, defs, ScriptedScorerLLM(), "t1", model_id="same"))
        self.assertEqual(len(r.trace), 1)
        self.assertEqual(r.trace[0].detail["roles"], ["planner"])
        self.assertIn("warning", r.trace[0].detail)
        self.assertEqual(out.trace, [])  # the run's own trace is untouched

    def test_no_warning_for_a_different_model_or_a_different_role(self):
        defs = {"demo": parse(BASE)}
        [a] = run(
            run_scorers(
                finished_outcome(role_models={"planner": "p"}), defs, ScriptedScorerLLM(), "t", model_id="j"
            )
        )
        [b] = run(
            run_scorers(
                finished_outcome(role_models={"reviewer": "j"}), defs, ScriptedScorerLLM(), "t", model_id="j"
            )
        )
        self.assertEqual(
            (a.trace, b.trace), ([], [])
        )  # the scorer targets the planner; the reviewer shares only a model

    def test_task_scope_warns_for_any_role(self):
        defs = {"demo": parse(BASE.replace("workers: [planner]", "scopeMode: task"))}
        out = finished_outcome(role_models={"reviewer": "j", "planner": "p"})
        [r] = run(run_scorers(out, defs, ScriptedScorerLLM(), "t", model_id="j"))
        self.assertEqual(r.trace[0].detail["roles"], ["reviewer"])
