import unittest

from harness.control_plane.evidence.scores import record_scores, rubric_revision, score_record
from harness.control_plane.scorers import ScoreResult
from harness.models import AuditWriteError

from tests.app.harness.control_plane.evidence.helpers import MemoryLedger
from tests.app.harness.control_plane.scorers.helpers import BASE, finished_outcome, parse

BODY = "The customer in Melbourne reports that quotes round down for accounts opened before 2019."


def scored(rationale="fine", **kw):
    return ScoreResult("demo", "task-1", "planner", "scored", "good", 1.0, True, rationale, **kw)


class ScoreRecord(unittest.TestCase):
    def setUp(self):
        self.defn = parse(BASE)
        self.out = finished_outcome(body=BODY)

    def test_the_record_is_stage_verify_verb_record_with_the_listed_fields(self):
        rec = score_record(scored(), self.defn, self.out, agent_id="a")
        self.assertEqual((rec.stage.value, rec.verb.value), ("verify", "record"))
        self.assertEqual(
            {k: rec.inputs[k] for k in ("scorer", "rubric_revision", "label", "score")},
            {"scorer": "demo", "rubric_revision": rubric_revision(self.defn), "label": "good", "score": 1.0},
        )

    def test_the_rubric_revision_changes_with_the_rubric(self):
        other = parse(BASE.replace("Grade the plan.", "Grade the plan harder."))
        self.assertNotEqual(rubric_revision(self.defn), rubric_revision(other))

    def test_the_rationale_is_capped_and_redacted_and_holds_no_artefact_text(self):
        assignment = "tok" + "en=abcd1234efgh5678"  # built here so no scanner sees a whole assignment
        rationale = f"Looks wrong because {BODY} Also {assignment} " + "pad " * 300
        rec = score_record(scored(rationale), self.defn, self.out, agent_id="a")
        text = rec.model_dump_json()
        self.assertLessEqual(len(rec.inputs["rationale"]), 500)
        for needle in ("Melbourne", "2019", "abcd1234efgh5678", "ISSUE-BODY-MARKER"):
            self.assertNotIn(needle, text)

    def test_only_scored_results_are_recorded_and_a_failed_write_is_counted_not_raised(self):
        results = [
            scored(),
            ScoreResult("demo", "t", "planner", "error", error="X"),
            ScoreResult("demo", "t", "planner", "not_sampled"),
        ]
        led = MemoryLedger()
        self.assertEqual(record_scores(led, results, {"demo": self.defn}, self.out, agent_id="a"), 0)
        self.assertEqual(len(led.records), 1)
        down = MemoryLedger(fail=AuditWriteError("down"))
        self.assertEqual(record_scores(down, results, {"demo": self.defn}, self.out, agent_id="a"), 1)

    def test_plan_and_triage_text_the_scorer_saw_cannot_reach_the_record(self):
        rationale = "The plan step 'step one' and the criterion 'rounds half up' and the summary 'triage summary' are fine."
        rec = score_record(scored(rationale), self.defn, self.out, agent_id="a")
        for needle in ("step one", "rounds half up", "triage summary"):
            self.assertNotIn(needle, rec.inputs["rationale"])

    def test_the_task_id_is_kept_and_any_failure_to_store_a_score_is_counted_not_raised(self):
        rec = score_record(scored(), self.defn, self.out, agent_id="a")
        self.assertEqual(rec.inputs["task_id"], "task-1")
        for failure in (OSError("disk"), ValueError("bad row")):
            self.assertEqual(
                record_scores(
                    MemoryLedger(fail=failure), [scored()], {"demo": self.defn}, self.out, agent_id="a"
                ),
                1,
            )

    def test_a_score_record_carries_the_runs_id_and_an_unreadable_policy_is_counted(self):
        from unittest import mock

        self.out.run_id = "run-9"
        self.assertEqual(score_record(scored(), self.defn, self.out, agent_id="a").inputs["run_id"], "run-9")
        with mock.patch("harness.control_plane.evidence.scores.policy_hash", side_effect=OSError("gone")):
            self.assertEqual(
                record_scores(MemoryLedger(), [scored()], {"demo": self.defn}, self.out, agent_id="a"), 1
            )


class ScoresUseTheRunsPolicy(unittest.TestCase):
    def test_the_given_hash_and_commit_are_recorded(self):
        led = MemoryLedger()
        failed = record_scores(
            led, [scored()], {"demo": parse(BASE)}, finished_outcome(body=BODY),
            agent_id="a", policy_hash_value="h" * 64, policy_commit_sha="c" * 40,
        )  # fmt: skip
        self.assertEqual(failed, 0)
        self.assertEqual(led.records[0].inputs["policy_hash"], "h" * 64)
        self.assertEqual(led.records[0].policy_sha, "c" * 40)
