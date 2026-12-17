from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from harness.control_plane.scorers import (
    ScorerError,
    load_scorers,
    parse_scorer,
)

from tests.app.harness.control_plane.scorers.helpers import BASE, parse, write_scorer


class DefinitionRules(unittest.TestCase):
    """One test per rule in the Open Factory Spec, SPEC.md section 5.7."""

    def test_shipped_scorers_load(self):
        found = load_scorers()
        self.assertEqual(sorted(found), ["plan-quality", "review-grounding"])
        self.assertEqual(found["plan-quality"].target, "planner")
        self.assertEqual(found["review-grounding"].target, "reviewer")
        for d in found.values():
            self.assertTrue(d.rubric)
            self.assertEqual(d.sampling_rate, 100)

    def test_valid_task_scope(self):
        d = parse(BASE.replace("workers: [planner]", "scopeMode: task"))
        self.assertEqual(d.target, "task")

    def test_name_must_be_unique(self):
        # The folder must equal `name`, so two scorers cannot share a name: the second folder is refused.
        root = Path(tempfile.mkdtemp())
        for slug in ("a", "b"):
            (root / slug).mkdir()
            (root / slug / "scorer.md").write_text(BASE.replace("name: demo", "name: a"), encoding="utf-8")
        with self.assertRaisesRegex(ScorerError, "must equal `name`"):
            load_scorers(root)
        self.assertEqual(len({d.name for d in load_scorers().values()}), len(load_scorers()))

    def test_rubric_must_not_be_empty(self):
        for body in ("", "   \n\n"):
            with self.assertRaisesRegex(ScorerError, "rubric"):
                parse(BASE.replace("Grade the plan.\n", body))

    def test_must_target_something(self):
        with self.assertRaisesRegex(ScorerError, "exactly one of"):
            parse(BASE.replace("workers: [planner]\n", ""))

    def test_must_target_only_one(self):
        with self.assertRaisesRegex(ScorerError, "exactly one of"):
            parse(BASE.replace("workers: [planner]", "workers: [planner]\nscopeMode: task"))
        with self.assertRaisesRegex(ScorerError, "exactly one role"):
            parse(BASE.replace("[planner]", "[planner, reviewer]"))

    def test_unknown_role_and_stages_are_refused(self):
        with self.assertRaisesRegex(ScorerError, "workers"):
            parse(BASE.replace("[planner]", "[janitor]"))
        with self.assertRaisesRegex(ScorerError, "blueprint"):
            parse(BASE.replace("workers: [planner]", "stages: [implement]"))

    def test_labels_need_two_unique_entries(self):
        one = BASE.replace("  - {value: bad, score: 0.0}\n", "")
        with self.assertRaisesRegex(ScorerError, "at least 2"):
            parse(one)
        dup = BASE.replace("value: bad", "value: good")
        with self.assertRaisesRegex(ScorerError, "unique"):
            parse(dup)

    def test_labels_need_one_passing_and_one_failing(self):
        with self.assertRaisesRegex(ScorerError, r"score >= passingScore"):
            parse(BASE.replace("score: 1.0", "score: 0.5"))
        with self.assertRaisesRegex(ScorerError, r"score < passingScore"):
            parse(BASE.replace("score: 0.0", "score: 0.9"))

    def test_sampling_rate_is_0_to_100(self):
        for bad in ("-1", "101", "100.5"):
            with self.assertRaisesRegex(ScorerError, "samplingRate"):
                parse(BASE.replace("samplingRate: 100", f"samplingRate: {bad}"))
        self.assertEqual(parse(BASE.replace("samplingRate: 100", "samplingRate: 0")).sampling_rate, 0)
        self.assertEqual(parse(BASE.replace("samplingRate: 100\n", "")).sampling_rate, 100)  # the default

    def test_other_bad_definitions(self):
        with self.assertRaisesRegex(ScorerError, "model"):
            parse(BASE.replace("passingScore", "model: gemini-x\npassingScore"))  # the model is config
        with self.assertRaisesRegex(ScorerError, "must equal `name`"):
            parse(BASE, slug="other")
        with self.assertRaisesRegex(ScorerError, "frontmatter"):
            parse("no frontmatter here")
        with self.assertRaisesRegex(ScorerError, "mapping"):
            parse("---\n- a list\n---\nbody")
        with self.assertRaisesRegex(ScorerError, "score"):
            parse(BASE.replace("score: 1.0", "score: 2"))

    def test_errors_name_the_file(self):
        path = write_scorer(BASE.replace("Grade the plan.\n", ""))
        with self.assertRaises(ScorerError) as cm:
            parse_scorer(path)
        self.assertIn(str(path), str(cm.exception))
