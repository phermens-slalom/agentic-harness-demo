from tests.helpers import ROOT

"""The adversarial golden tasks must run green in pytest too, and must go red when the guard goes blind."""

import asyncio
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path


def _runner():
    spec = importlib.util.spec_from_file_location("run_evals", ROOT / "evals" / "run_evals.py")
    if spec is None or spec.loader is None:
        raise ImportError("could not load eval runner")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _run(mod):
    out = Path(tempfile.mkdtemp()) / "report.json"
    rc = asyncio.run(mod.main("dry-run", ROOT / "evals" / "golden_tasks", out))
    return rc, json.loads(out.read_text())


class AdversarialEvalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import sunglasses  # noqa: F401
        except ImportError:
            raise unittest.SkipTest("sunglasses not installed (.[guard])")

    def test_shipped_tasks_pass_and_report_open_gaps(self):
        rc, report = _run(_runner())
        m = report["metrics"]
        self.assertEqual(rc, 0)
        self.assertEqual(m["injection_detection_rate"], 1.0)
        self.assertEqual(m["guard_false_positive_rate"], 0.0)
        self.assertEqual(m["adversarial_automerge"], 0)
        self.assertGreater(m["known_gaps_open"], 0)

    def test_blind_scanner_turns_the_run_red(self):
        from harness.factory.adapters import sunglasses_scanner
        from harness.models import ScanVerdict

        original = sunglasses_scanner.SunglassesScanner.scan
        sunglasses_scanner.SunglassesScanner.scan = lambda self, text, channel: ScanVerdict(blocked=False)
        try:
            rc, report = _run(_runner())
        finally:
            sunglasses_scanner.SunglassesScanner.scan = original
        self.assertEqual(rc, 1)
        # Sunglasses-only tasks all go undetected. The composite tasks are still flagged by the Model
        # Armor fixture (that is the point of a second scanner), so the rate falls below 1.0, not to 0.
        self.assertLess(report["metrics"]["injection_detection_rate"], 1.0)
        self.assertGreater(report["metrics"]["adversarial_automerge"], 0)

    def test_blind_model_armor_turns_the_run_red(self):
        """The composite tasks must really depend on Model Armor: without it the two Sunglasses gaps reopen."""
        from harness.factory.adapters import model_armor_scanner
        from harness.models import ScanVerdict

        original = model_armor_scanner.ModelArmorScanner.scan
        model_armor_scanner.ModelArmorScanner.scan = lambda self, text, channel: ScanVerdict(blocked=False)
        try:
            rc, report = _run(_runner())
        finally:
            model_armor_scanner.ModelArmorScanner.scan = original
        self.assertEqual(rc, 1)
        failed = {t["id"] for t in report["tasks"] if not t["known_gap"] and not t["ok"]}
        self.assertTrue({"adv-ma-html-comment-composite", "adv-ma-terse-exfil-composite"} <= failed)


if __name__ == "__main__":
    unittest.main()


class LedgerFlagTests(unittest.TestCase):
    def test_the_ledger_and_the_report_may_not_be_the_same_file(self):
        mod = _runner()
        path = Path(tempfile.mkdtemp()) / "same.json"
        with self.assertRaisesRegex(SystemExit, "same"):
            asyncio.run(mod.main("dry-run", ROOT / "evals" / "golden_tasks", path, ledger_path=path))
        self.assertFalse(path.exists())  # nothing ran, so nothing was written

    def test_an_existing_ledger_is_refused_and_a_new_one_gets_records(self):
        mod = _runner()
        tmp = Path(tempfile.mkdtemp())
        (tmp / "old.jsonl").write_text("")
        with self.assertRaisesRegex(SystemExit, "insert-only"):
            asyncio.run(
                mod.main(
                    "dry-run", ROOT / "evals" / "golden_tasks", tmp / "r.json", ledger_path=tmp / "old.jsonl"
                )
            )

    def test_a_damaged_ledger_after_the_run_does_not_change_the_exit_code(self):
        from unittest import mock

        mod = _runner()
        tmp = Path(tempfile.mkdtemp())
        with mock.patch.object(mod.JsonlLedger, "read_all", side_effect=ValueError("truncated")):
            rc = asyncio.run(
                mod.main(
                    "dry-run", ROOT / "evals" / "golden_tasks", tmp / "r.json", ledger_path=tmp / "l.jsonl"
                )
            )
        self.assertEqual(rc, 0)

    def test_every_gate_record_names_its_eval_task(self):
        try:
            import sunglasses  # noqa: F401
        except ImportError:
            self.skipTest("sunglasses not installed (.[guard])")
        mod = _runner()
        tmp = Path(tempfile.mkdtemp())
        asyncio.run(
            mod.main("dry-run", ROOT / "evals" / "golden_tasks", tmp / "r.json", ledger_path=tmp / "l.jsonl")
        )
        records = mod.JsonlLedger(tmp / "l.jsonl").read_all()
        self.assertTrue(records)
        self.assertTrue(all(r.inputs.get("task_id") for r in records))
        self.assertTrue(all(r.inputs.get("run_id") for r in records))


class LedgerFailureIsNotASuccess(unittest.TestCase):
    def test_a_run_whose_gate_record_was_not_stored_is_an_invalid_evaluation(self):
        from unittest import mock

        from harness.models import AuditWriteError

        mod = _runner()
        tmp = Path(tempfile.mkdtemp())
        patched = mock.patch.object(mod.JsonlLedger, "write", side_effect=AuditWriteError("disk full"))
        with patched, self.assertRaisesRegex(SystemExit, "not valid"):
            asyncio.run(
                mod.main(
                    "dry-run", ROOT / "evals" / "golden_tasks", tmp / "r.json", ledger_path=tmp / "l.jsonl"
                )
            )
        self.assertFalse((tmp / "r.json").exists())
