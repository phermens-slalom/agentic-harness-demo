from __future__ import annotations

import copy
import dataclasses
import json
import pickle
import unittest

from harness.control_plane.policy import RiskPolicy
from harness.control_plane.scorers import (
    load_scorers,
    run_scorers,
    scorer_report,
)
from harness.factory.adapters.fakes import (
    FakePlanner,
    FakeTriager,
    RecordingHuman,
    ScriptedBuilder,
    ScriptedReviewer,
    ScriptedScorerLLM,
)
from harness.factory.workflow import IssueToMerge
from harness.models import (
    BuildResult,
    Issue,
    Plan,
    ReviewResult,
)

from tests.app.harness.control_plane.scorers.helpers import GOOD_CHECKS, finished_outcome, run


class Artefacts(unittest.TestCase):
    def test_in_memory_only(self):
        out = finished_outcome(findings=["FINDING-MARKER"])
        self.assertNotIn("RunArtefacts", repr(out))  # not a field in the outcome's repr
        self.assertNotIn("FINDING-MARKER", repr(out.artefacts))
        self.assertNotIn("ISSUE-BODY-MARKER", repr(out.artefacts))
        self.assertEqual(out, dataclasses.replace(out, artefacts=None))  # not part of equality
        for fn in (copy.copy, copy.deepcopy, pickle.dumps):
            with self.assertRaises(TypeError, msg=fn.__name__):
                fn(out.artefacts)
        with self.assertRaises(TypeError):  # an audit dump of the whole outcome fails loudly
            dataclasses.asdict(out)

    def test_never_in_the_trace_or_the_report(self):
        markers = {
            "body": "BODY-MARKER-1",
            "step": "STEP-MARKER-2",
            "finding": "FINDING-MARKER-3",
            "criterion": "CRITERION-MARKER-4",
        }
        issue = Issue("example-org/quotes", 5, "t", markers["body"], ["agent:bugfix"])
        planner = FakePlanner()

        async def plan(issue, triage, context=""):
            return Plan([markers["step"]], [markers["criterion"]], ["tests/test_a.py"])

        planner.plan = plan  # type: ignore[method-assign]
        wf = IssueToMerge(
            triager=FakeTriager(),
            planner=planner,
            builder=ScriptedBuilder([BuildResult(1, ["tests/test_a.py"], 5, True, checks=dict(GOOD_CHECKS))]),
            reviewer=ScriptedReviewer([ReviewResult(False, [markers["finding"]]), ReviewResult(True)]),
            human=RecordingHuman(),
            policy=RiskPolicy.load(phase=3),
        )
        out = run(wf.run(issue))
        dumped = json.dumps([dataclasses.asdict(e) for e in out.trace], default=str)
        for name, marker in markers.items():
            self.assertNotIn(marker, dumped, name)
        # ...but the scorer can see them, in memory.
        llm = ScriptedScorerLLM()
        run(run_scorers(out, load_scorers(), llm, "t", model_id="m"))
        seen = " ".join(c[2] for c in llm.calls)
        self.assertIn(markers["step"], seen)
        self.assertIn(markers["body"], seen)
        # The report built from those results carries no rationale or artefact text.
        report = scorer_report(
            "scripted", load_scorers(), run(run_scorers(out, load_scorers(), llm, "t", model_id="m"))
        )
        text = json.dumps(report)
        for marker in markers.values():
            self.assertNotIn(marker, text)
        self.assertNotIn("plumbing check only", text)
