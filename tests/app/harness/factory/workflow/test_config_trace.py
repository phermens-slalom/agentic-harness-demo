import unittest

from harness.factory.adapters.fakes import (
    FakePlanner,
    ScriptedReviewer,
)
from harness.models import Decision

from tests.app.harness.factory.workflow.helpers import run_with_context


class ModelPlanner(FakePlanner):
    def __init__(self, model_id, provenance=()):
        super().__init__()
        self.model_id, self.provenance = model_id, list(provenance)


class ModelReviewer(ScriptedReviewer):
    def __init__(self, model_id):
        super().__init__()
        self.model_id, self.provenance = model_id, []


class ConfigTraceTests(unittest.TestCase):
    def agents(self, planner_model, reviewer_model, provenance=()):
        return ModelPlanner(planner_model, provenance), ModelReviewer(reviewer_model)

    def test_same_planner_and_reviewer_model_is_recorded_as_a_warning(self):
        planner, reviewer = self.agents("m1", "m1")
        out, *_ = run_with_context({}, planner=planner, reviewer=reviewer)
        warnings = [e for e in out.trace if e.node == "config"]
        self.assertEqual(len(warnings), 1)
        self.assertEqual(warnings[0].detail["model"], "m1")
        self.assertEqual(out.decision, Decision.AUTO_MERGE)  # a warning, not a block

    def test_different_models_record_nothing(self):
        planner, reviewer = self.agents("m1", "m2")
        out, *_ = run_with_context({}, planner=planner, reviewer=reviewer)
        self.assertFalse(any(e.node == "config" for e in out.trace))

    def test_skill_provenance_is_traced_without_skill_text(self):
        from harness.control_plane.skills import SkillProvenance

        skill = SkillProvenance("style", "src", "a" * 40, "b" * 64, ("instructions",), "ai_governance")
        planner, reviewer = self.agents("m1", "m2", provenance=[skill])
        out, *_ = run_with_context({}, planner=planner, reviewer=reviewer)
        (event,) = [e for e in out.trace if e.node == "behaviour_artefacts"]
        self.assertEqual(event.detail["role"], "planner")
        self.assertEqual(event.detail["skills"][0]["revision"], "a" * 40)
