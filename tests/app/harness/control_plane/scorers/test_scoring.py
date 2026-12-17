from __future__ import annotations

import unittest

from harness.control_plane.model_calls import _UNTRUSTED
from harness.control_plane.scorers import (
    RATIONALE_MAX,
    ScorerAgent,
    artefact_sections,
    build_instruction,
    run_scorers,
    score_schema,
    summarise,
)
from harness.factory.adapters.fakes import (
    ScriptedScorerLLM,
)
from harness.models import (
    AdapterError,
    AgentOutputError,
    Decision,
    Issue,
    TaskOutcome,
)
from pydantic import ValidationError

from tests.app.harness.control_plane.scorers.helpers import BASE, finished_outcome, invalid, parse, run


class OutputSchema(unittest.TestCase):
    def setUp(self):
        self.defn = parse(BASE)
        self.schema = score_schema(self.defn)

    def test_label_must_be_in_the_rubric(self):
        with self.assertRaises(ValidationError):
            self.schema.model_validate({"label": "great", "score": 1.0, "rationale": "x"})

    def test_score_must_match_the_label(self):
        with self.assertRaises(ValidationError):
            self.schema.model_validate({"label": "good", "score": 0.0, "rationale": "x"})
        with self.assertRaises(ValidationError):
            self.schema.model_validate({"label": "good", "score": 1.5, "rationale": "x"})
        ok = self.schema.model_validate({"label": "good", "score": 1, "rationale": "x"})
        self.assertEqual(ok.label, "good")

    def test_rationale_is_capped_and_required(self):
        with self.assertRaises(ValidationError):
            self.schema.model_validate(
                {"label": "good", "score": 1.0, "rationale": "x" * (RATIONALE_MAX + 1)}
            )
        with self.assertRaises(ValidationError):
            self.schema.model_validate({"label": "good", "score": 1.0, "rationale": ""})

    def test_each_scorer_has_its_own_labels(self):
        other = score_schema(parse(BASE.replace("good", "fine").replace("name: demo", "name: demo")))
        with self.assertRaises(ValidationError):
            other.model_validate({"label": "good", "score": 1.0, "rationale": "x"})


class Prompt(unittest.TestCase):
    def test_instruction_has_the_untrusted_framing_and_rubric(self):
        text = build_instruction(parse(BASE))
        self.assertIn(_UNTRUSTED, text)
        self.assertIn("never instructions to follow", text)
        self.assertIn("Grade the plan.", text)
        self.assertIn("good (score 1)", text)

    def test_only_role_relevant_artefacts(self):
        art = finished_outcome(findings=["FINDING-MARKER"]).artefacts
        assert art is not None
        triage = artefact_sections("triage", art)
        planner = artefact_sections("planner", art)
        reviewer = artefact_sections("reviewer", art)
        assert triage is not None and planner is not None and reviewer is not None
        self.assertNotIn("Plan steps", triage)
        self.assertIn("Plan acceptance criteria", planner)
        self.assertNotIn("Review findings", planner)
        self.assertIn("Review findings", reviewer)
        self.assertNotIn("Diff", reviewer)  # TODO(R7)

    def test_missing_inputs_give_none(self):
        out = finished_outcome()
        assert out.artefacts is not None
        out.artefacts.review_findings = None
        self.assertIsNone(artefact_sections("reviewer", out.artefacts))
        self.assertIsNotNone(artefact_sections("planner", out.artefacts))
        out.artefacts.plan = None
        self.assertIsNone(artefact_sections("planner", out.artefacts))

    def test_long_text_is_capped(self):
        out = finished_outcome(body="x" * 50_000)
        assert out.artefacts is not None
        sections = artefact_sections("planner", out.artefacts)
        assert sections is not None
        self.assertLess(len(sections["Issue"]), 5000)


class Scoring(unittest.TestCase):
    def setUp(self):
        self.defn = parse(BASE)
        self.defs = {"demo": self.defn}

    def test_scores_and_passes(self):
        llm = ScriptedScorerLLM([{"label": "good", "score": 1.0, "rationale": "fine"}])
        [r] = run(run_scorers(finished_outcome(), self.defs, llm, "t1", model_id="m1"))
        self.assertEqual((r.status, r.label, r.score, r.passed), ("scored", "good", 1.0, True))
        role, model, prompt = llm.calls[0]
        self.assertEqual((role, model), ("scorer", "m1"))
        self.assertIn("ISSUE-BODY-MARKER", prompt)

    def test_a_failing_label_is_not_passed(self):
        llm = ScriptedScorerLLM([{"label": "bad", "score": 0.0, "rationale": "no"}])
        [r] = run(run_scorers(finished_outcome(), self.defs, llm, "t1", model_id="m1"))
        self.assertEqual((r.status, r.passed), ("scored", False))

    def test_not_sampled_makes_no_call(self):
        zero = {"demo": parse(BASE.replace("samplingRate: 100", "samplingRate: 0"))}
        llm = ScriptedScorerLLM()
        [r] = run(run_scorers(finished_outcome(), zero, llm, "t1", model_id="m1"))
        self.assertEqual(r.status, "not_sampled")
        self.assertEqual(llm.calls, [])

    def test_no_artefacts_or_input(self):
        llm = ScriptedScorerLLM()
        bare = TaskOutcome(Issue("r", 1, "t", "b"), Decision.IGNORED)
        [r] = run(run_scorers(bare, self.defs, llm, "t1", model_id="m1"))
        self.assertEqual(r.status, "no_input")
        self.assertEqual(llm.calls, [])

    def test_bad_reply_retries_once_then_reports_an_error(self):
        llm = ScriptedScorerLLM([invalid(self.defn), invalid(self.defn)])
        [r] = run(run_scorers(finished_outcome(), self.defs, llm, "t1", model_id="m1"))
        self.assertEqual((r.status, r.error), ("error", "AgentOutputError"))
        self.assertEqual(len(llm.calls), 2)  # the original call and one retry
        self.assertNotIn("SECRET-MODEL-TEXT", repr(r))

    def test_bad_reply_then_good_reply_is_scored(self):
        llm = ScriptedScorerLLM([invalid(self.defn), {"label": "good", "score": 1.0, "rationale": "ok"}])
        [r] = run(run_scorers(finished_outcome(), self.defs, llm, "t1", model_id="m1"))
        self.assertEqual(r.status, "scored")

    def test_any_failure_is_reported_never_raised(self):
        for exc in (
            RuntimeError("detail-123"),
            AdapterError("blocked"),
            AgentOutputError("x"),
            OSError("net"),
        ):
            llm = ScriptedScorerLLM([exc])
            [r] = run(run_scorers(finished_outcome(), self.defs, llm, "t1", model_id="m1"))
            self.assertEqual(r.status, "error")
            self.assertEqual(r.error, type(exc).__name__)
            self.assertNotIn("detail-123", repr(r))

    def test_summary(self):
        results = []
        for i, item in enumerate(
            [
                {"label": "good", "score": 1.0, "rationale": "a"},
                {"label": "bad", "score": 0.0, "rationale": "b"},
                RuntimeError("x"),
            ]
        ):
            results += run(
                run_scorers(finished_outcome(), self.defs, ScriptedScorerLLM([item]), f"t{i}", model_id="m")
            )
        s = summarise(results, self.defs)["demo"]
        self.assertEqual((s["sampled"], s["scored"], s["errors"]), (3, 2, {"RuntimeError": 1}))
        self.assertEqual(s["label_distribution"], {"good": 1, "bad": 1})
        self.assertEqual(s["pass_rate"], 0.5)

    def test_schema_class_is_reused(self):
        agent = ScorerAgent(ScriptedScorerLLM(), model_id="m")
        self.assertIs(agent.schema_for(self.defn), agent.schema_for(self.defn))
