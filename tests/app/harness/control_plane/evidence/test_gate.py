import unittest

from harness.control_plane.evidence.gate import GateRecorder, guard_findings, policy_hash, tamper_categories
from harness.models import BuildResult, Decision, GateResult, Issue, ReviewResult, TraceEvent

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
        self.assertEqual(
            rec.inputs["checks"], [{"name": "lint", "state": "pass"}, {"name": "tests", "state": "fail"}]
        )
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

    def test_a_long_file_name_and_capability_identifiers_are_kept(self):
        path = "svc/migrations/0042_add_customer_quote_rounding_mode_column.py"
        build = BuildResult(
            7, [path], 30, True, checks={"quality_gate_0042_long_check_name": True}, diff="+" + path
        )
        gate = GateResult(
            Decision.HUMAN_APPROVAL, 2, f"r {path}", ["app_team"], [f"host api.vendor-example.com ({path})"]
        )
        rec = recorder(MemoryLedger()).build(ISSUE, build, REVIEW, gate)
        self.assertEqual(rec.inputs["changed_paths"], [path])
        self.assertEqual(
            rec.inputs["checks"], [{"name": "quality_gate_0042_long_check_name", "state": "pass"}]
        )
        self.assertEqual(rec.decision["new_capabilities"], [f"host api.vendor-example.com ({path})"])

    def test_the_policy_hash_is_taken_when_the_recorder_is_built(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "a.yaml").write_text("x: 1\n")
            rec = GateRecorder(MemoryLedger(), "a", policy_dir=Path(tmp))
            first = rec.build(ISSUE, BUILD, REVIEW, GATE).inputs["policy_hash"]
            (Path(tmp) / "a.yaml").write_text("x: 2\n")  # changed after the run began
            self.assertEqual(rec.build(ISSUE, BUILD, REVIEW, GATE).inputs["policy_hash"], first)
            self.assertEqual(
                GateRecorder(MemoryLedger(), "a", policy_hash_value="f" * 64)
                .build(ISSUE, BUILD, REVIEW, GATE)
                .inputs["policy_hash"],
                "f" * 64,
            )

    def test_previous_paths_and_the_run_id_are_recorded(self):
        build = BuildResult(
            7, ["src/refund.py"], 30, True, checks=dict(BUILD.checks), previous_paths=["payments/refund.py"]
        )
        rec = recorder(MemoryLedger()).build(ISSUE, build, REVIEW, GATE, run_id="r-1")
        self.assertEqual(rec.inputs["previous_paths"], ["payments/refund.py"])
        self.assertEqual(rec.inputs["run_id"], "r-1")

    def test_a_check_name_copied_from_the_issue_is_masked_and_a_capability_from_the_diff_is_kept(self):
        copied = "quote_total_rounds_down_for_melbourne_accounts"
        issue = Issue(ISSUE.repo, 42, "t", f"Please look at {copied} soon, it is urgent.", [])
        capability = "host api.vendor-example.com (svc/clients/vendor_example_client.py)"
        build = BuildResult(7, ["svc/a.py"], 3, True, checks={copied: True}, diff="+ " + capability)
        gate = GateResult(Decision.HUMAN_APPROVAL, 2, "r", ["app_team"], [capability])
        rec = recorder(MemoryLedger()).build(issue, build, REVIEW, gate)
        self.assertNotIn("melbourne", rec.model_dump_json())
        self.assertEqual(rec.decision["new_capabilities"], [capability])

    def test_a_task_id_label_is_recorded_when_given(self):
        rec = GateRecorder(MemoryLedger(), "a", task_id="quotes-150").build(ISSUE, BUILD, REVIEW, GATE)
        self.assertEqual(rec.inputs["task_id"], "quotes-150")
        self.assertNotIn("task_id", recorder(MemoryLedger()).build(ISSUE, BUILD, REVIEW, GATE).inputs)

    def test_checks_named_like_payload_keys_are_accepted_and_none_overwrites_another(self):
        names = ["auth", "session", "token", "secret", "cookie"]
        build = BuildResult(7, ["svc/a.py"], 3, True, checks={n: n != "auth" for n in names})
        led = MemoryLedger()
        import tempfile
        from pathlib import Path

        from harness.control_plane.evidence.jsonl import JsonlLedger

        with tempfile.TemporaryDirectory() as tmp:
            real = JsonlLedger(Path(tmp) / "l.jsonl")
            GateRecorder(real, "a").record(ISSUE, build, REVIEW, GATE)  # a healthy ledger must accept it
            (stored,) = real.read_all()
        self.assertEqual(sorted(c["name"] for c in stored.inputs["checks"]), sorted(names))
        self.assertEqual({c["name"]: c["state"] for c in stored.inputs["checks"]}["auth"], "fail")
        self.assertEqual(led.records, [])


class LongListsAreDigestedNotDropped(unittest.TestCase):
    def test_a_long_path_list_keeps_a_digest_and_says_it_was_cut(self):
        from harness.evidence import MAX_ITEMS

        paths = [f"svc/f{i}.py" for i in range(MAX_ITEMS + 5)]
        build = BuildResult(7, paths, 30, True, checks={f"check-{i}": True for i in range(MAX_ITEMS + 5)})
        rec = recorder(MemoryLedger()).build(ISSUE, build, ReviewResult(True), GATE)
        self.assertEqual(len(rec.inputs["changed_paths"]), MAX_ITEMS)
        self.assertTrue(rec.inputs["changed_paths_truncated"])
        self.assertEqual(len(rec.inputs["changed_paths_sha256"]), 64)
        self.assertEqual(rec.inputs["changed_path_count"], MAX_ITEMS + 5)
        self.assertTrue(rec.inputs["checks_truncated"])  # many checks no longer fail the record

    def test_a_short_list_carries_no_digest(self):
        rec = recorder(MemoryLedger()).build(ISSUE, BUILD, ReviewResult(True), GATE)
        self.assertNotIn("changed_paths_truncated", rec.inputs)


class RuleIdsAreNotDroppedSilently(unittest.TestCase):
    def test_more_rule_ids_than_the_bound_keep_a_digest(self):
        from harness.evidence import MAX_ITEMS

        hit = TraceEvent(
            "input_guard",
            {"blocked": False, "shadow": True, "rules": [f"r{i}" for i in range(MAX_ITEMS + 3)]},
        )
        found = guard_findings([hit])
        self.assertTrue(found["rule_ids_truncated"])
        self.assertEqual(len(str(found["rule_ids_sha256"])), 64)
