import unittest

from harness.control_plane.evidence.gate import GateRecorder, policy_hash, tamper_categories
from harness.models import BuildResult, Decision, GateResult, ReviewResult, TraceEvent

from tests.app.harness.control_plane.evidence.helpers import (
    BUILD,
    GATE,
    ISSUE,
    REVIEW,
    MemoryLedger,
    recorder,
)

TAMPER_DIFF = """\
diff --git a/tests/test_a.py b/tests/test_a.py
deleted file mode 100644
--- a/tests/test_a.py
+++ /dev/null
@@ -1,2 +0,0 @@
-def test_a():
-    assert 1
"""


class GateRecord(unittest.TestCase):
    def test_a_record_carries_what_the_item_lists(self):
        build = BuildResult(
            7, ["svc/quote.py"], 30, True, checks={"lint": True, "tests": False}, diff=TAMPER_DIFF
        )
        trace = [
            TraceEvent("input_guard", {"surface": "issue", "blocked": False, "shadow": True, "rules": ["r1"]})
        ]
        led = MemoryLedger()
        rec = recorder(led).record(
            ISSUE, build, ReviewResult(True, reviewer_id="rev-1"), GATE, trace=trace,
            role_models={"reviewer": "model-x"},
        )  # fmt: skip
        self.assertEqual(led.records, [rec])
        self.assertEqual((rec.stage.value, rec.verb.value), ("verify", "decide"))
        self.assertEqual(
            rec.subject.model_dump(),
            {"repository": ISSUE.repo, "issue_number": 42, "pr_number": 7, "commit_sha": None},
        )
        self.assertEqual(rec.inputs["tier"], 2)
        self.assertEqual(rec.inputs["checks"], {"lint": "pass", "tests": "fail"})
        self.assertEqual(rec.inputs["policy_hash"], policy_hash())
        self.assertEqual(rec.inputs["guard_findings"], {"blocked": 0, "shadow_hits": 1, "rule_ids": ["r1"]})
        self.assertEqual(rec.inputs["tamper_findings"], {"deleted_test_file": 1})
        self.assertEqual(rec.inputs["model_ids"], {"reviewer": "model-x"})
        self.assertEqual(rec.decision["outcome"], "human_approval")
        self.assertEqual(rec.decision["required_approvers"], ["app_team"])
        self.assertEqual(rec.actors, ["builder-agent", "rev-1"])
        self.assertIsNone(rec.policy_sha)  # nothing pins policy to a commit yet

    def test_the_commit_sha_is_recorded_when_one_is_given(self):
        rec = GateRecorder(MemoryLedger(), "a", policy_commit_sha="c" * 40).build(ISSUE, BUILD, REVIEW, GATE)
        self.assertEqual(rec.policy_sha, "c" * 40)

    def test_the_policy_hash_changes_when_a_policy_file_changes(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "a.yaml").write_text("x: 1\n")
            before = policy_hash(Path(tmp))
            (Path(tmp) / "a.yaml").write_text("x: 2\n")
            self.assertNotEqual(before, policy_hash(Path(tmp)))

    def test_a_clean_diff_has_no_tamper_categories(self):
        self.assertEqual(tamper_categories(""), {})

    def test_every_gate_outcome_is_recordable(self):
        for d in Decision:
            rec = GateRecorder(MemoryLedger(), "a").build(ISSUE, BUILD, REVIEW, GateResult(d, 1, "r"))
            self.assertEqual(rec.decision["outcome"], d.value)
